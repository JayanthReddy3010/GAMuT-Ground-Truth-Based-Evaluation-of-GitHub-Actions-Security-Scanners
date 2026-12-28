# GAMuT System Architecture

**Purpose:** Technical reference for GAMuT's implemented components, execution pipelines, data flows, runtime lifecycle, and security/trust boundaries.

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
    UI["React 18 + TypeScript Dashboard (:5173)"] -->|"HTTP /api/v1/* (Vite dev proxy)"| API["FastAPI Backend (:8000)\nsrc/gamut/api/app.py"]
    API -->|"SQLAlchemy 2 + psycopg 3\n(gamut_app role)"| PG[("PostgreSQL 16 + pgvector\n(:5433, gamut-postgres)")]
    API -->|"Lifespan thread\n(GAMUT_AUTO_WORKER=1)"| WK["WorkerManager / Job Runner\nsrc/gamut/worker/"]
    WK -->|"SELECT ... FOR UPDATE SKIP LOCKED"| PG
    WK -->|"docker run --network=none\n--read-only, caps dropped"| SC["8 Pinned Scanner Containers\n(zizmor, poutine, actionlint,\nsemgrep, scharf, gitleaks,\nscorecard, octoscan)"]
    WK -->|"SHA-256 content-addressed\nredacted outputs"| RUNS[("data/runs/<sha256>/")]
    API -->|"Optional advisory calls\n(Ollama / Gemini / OpenAI-compatible)"| AI["Advisory AI Layer\nsrc/gamut/ai/"]
```

### Component Responsibilities
- **Frontend (`frontend/src/`):** React 18 SPA served by Vite (`127.0.0.1:5173` in dev) with 10 navigation views (`Overview`, `Controlled Benchmark`, `Scanner Comparison`, `Dataset & Quality`, `Real-World Corpus`, `Operator Mutation Lab`, `Custom Free Edit`, `Upload Workflow YAML`, `AI Workbench`, `About this Project`) plus a global split-screen AI assistant panel.
- **Backend API (`src/gamut/api/`):** FastAPI application (`gamut.api.app:app`) exposing routers for `part_a`, `corpus`, `experiments`, `evaluation`, `lab`, `mutations`, `uploads`, `audit`, `ai`, and `ai_uploads`.
- **Database (`src/gamut/db/`, `alembic/`):** PostgreSQL 16 (`pgvector/pgvector:pg16`) separating admin migrations/seeding (`POSTGRES_USER`) from restricted runtime queries (`GAMUT_APP_USER`).
- **Embedded Worker (`src/gamut/worker/manager.py`, `runner.py`):** Supervised background thread inside FastAPI lifespan (`GAMUT_AUTO_WORKER=1`, default) polling PostgreSQL `job` rows via `SKIP LOCKED` (`src/gamut/jobs/queue.py`). Can also run standalone via `gamut worker`.
- **Scanner Execution & Evidence (`src/gamut/scanners/`, `src/gamut/runs/evidence.py`):** Verifies image digests against `scanners.lock`, invokes containers with `--network=none`, normalizes findings, redacts secret patterns, and persists raw outputs by SHA-256.
- **Matching & Metrics (`src/gamut/match/`, `src/gamut/metrics/`):** Deterministic 3-way `(hardened, mutant, twin)` matching across 4 location tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`), Wilson 95% CIs, and cluster-bootstrap 95% CIs.
- **Advisory AI (`src/gamut/ai/`):** Evidence-bounded conversational and analytical layer with closed Evidence API tools, hybrid FTS/pgvector retrieval, claim/number validators, and isolated upload sessions.

---

## 2. Application Startup & Shutdown Lifecycle

```mermaid
sequenceDiagram
    participant U as User (gamut.sh / gamut.ps1)
    participant CLI as scripts/gamut_dev.py
    participant SVC as scripts/setup_lib/services.py
    participant API as FastAPI (:8000)
    participant FE as Vite (:5173)

    U->>CLI: start
    CLI->>SVC: get_backend_runtime_info()
    alt Foreign process on :8000 or :5173
        SVC-->>U: Abort safely (never kill foreign PID)
    else Stale GAMuT backend (commit/fingerprint/worker mismatch)
        SVC->>SVC: Stop stale repo-owned PID cleanly
    end
    SVC->>API: Spawn uvicorn gamut.api.app:app
    API->>API: Start WorkerManager thread (if GAMUT_AUTO_WORKER=1)
    SVC->>API: Poll GET /api/v1/health & /api/v1/worker/status
    SVC->>FE: Spawn npm run dev (:5173)
    U->>CLI: stop [--with-db]
    CLI->>SVC: Verify PID ownership (Win32_Process / POSIX pgid) & terminate
```

- **Runtime Identity & Source Fingerprint (`src/gamut/api/mutations.py`, `scripts/setup_lib/services.py`):** `GET /api/v1/health` returns `repo_root`, `pid`, `source_fingerprint` (SHA-256 prefix over `src/gamut/**/*.py` and `scanners.lock`), and `worker` liveness (`enabled`, `alive`, `running`, `processed_jobs`, `consecutive_errors`). Startup compares this fingerprint against the current repository to detect and replace stale backend processes.

---

## 3. Worker Job Lifecycle

```mermaid
stateDiagram-v2
    [*] --> queued: Experiment enqueued (POST /api/v1/experiments)
    queued --> running: Claimed via FOR UPDATE SKIP LOCKED (lease_expires_at set)
    running --> completed: Execution persisted & finding rows committed
    running --> failed: Unhandled container/adapter error recorded
    running --> queued: Lease expired & recovered by recover_stale_jobs()
    completed --> [*]
    failed --> [*]
```

- `src/gamut/jobs/queue.py` guarantees safe concurrent claiming with `SELECT ... FOR UPDATE SKIP LOCKED` and recovers expired leases (`recover_stale_jobs`) on worker startup and polling cycles.

---

## 4. Scanner Execution Pipeline

```mermaid
flowchart TD
    J["Job Claimed\n(scanner_id, variant_id, experiment_id)"] --> V["Verify Image Identity\n(scanners.lock digest / build hash)"]
    V --> W["Stage Isolated Temp Workspace\n(file or repo shape per scanner)"]
    W --> D["docker run --network=none\n--read-only, --cap-drop=ALL,\n--security-opt=no-new-privileges"]
    D --> A["Scanner Adapter & Normalizer\nsrc/gamut/scanners/adapters.py & normalise.py"]
    A --> E["Persist Raw Evidence\nsrc/gamut/runs/evidence.py"]
    A --> DB["Insert execution & finding rows\n(PostgreSQL)"]
```

---

## 5. Raw Evidence Persistence & Hashing

```mermaid
flowchart LR
    OUT["AdapterResult\n(stdout, stderr, machine_output)"] --> RED["redact_secrets()\n(GitHub/AWS/Slack token patterns)"]
    RED --> CAN{"machine_output\npresent?"}
    CAN -->|"Yes"| H1["raw_output_hash =\nSHA-256(result.json bytes)"]
    CAN -->|"No"| H2["raw_output_hash =\nSHA-256(stdout + ---STDERR--- + stderr)"]
    H1 --> DIR["data/runs/<raw_output_hash>/\nstdout.txt, stderr.txt,\nresult.json, metadata.json"]
    H2 --> DIR
    DIR --> EXEC["execution.raw_output_hash\n(PostgreSQL)"]
```

- `verify_evidence_hash(run_dir, expected_hash)` in `src/gamut/runs/evidence.py` recomputes the exact digest from disk to verify integrity.

---

## 6. Ground-Truth Matching Pipeline (Part A)

```mermaid
flowchart TD
    TRIP["Case Triplet Executions\n(hardened, mutant, twin)"] --> CHK{"Mutant / Hardened /\nTwin Status?"}
    CHK -->|"unsupported"| U["outcome = unsupported"]
    CHK -->|"failed / timed_out"| F["outcome = failed_or_timed_out"]
    CHK -->|"completed"| TWIN{"Twin has matching\nfinding in target region?"}
    TWIN -->|"Yes"| SP["outcome = spurious_on_twin"]
    TWIN -->|"No"| MUT{"Mutant finding matches\nweakness_class & tolerance?"}
    MUT -->|"Exact file + tolerance"| CD["outcome = correct_detection"]
    MUT -->|"Same class + file, outside tol"| WL["outcome = wrong_location"]
    MUT -->|"Same class, other file"| RN["outcome = related_non_matching"]
    MUT -->|"None"| MS["outcome = missed"]
```

- Matching runs across all four tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`) and persists deterministic rows in `public.match` (`src/gamut/match/matcher.py`, `persistence.py`).

---

## 7. Interactive Lab Workflow

```mermaid
flowchart LR
    USER["User in Dashboard\n(Operator Mutation / Free Edit / Upload YAML)"] --> VAL["Safe-YAML & GitHub Actions\nJSON Schema Validation"]
    VAL -->|"Invalid"| ERR["HTTP 400 / 422\n(No DB / Worker impact)"]
    VAL -->|"Valid"| ISO["Isolated Experiment\n(source='interactive' or 'upload',\nno Part A/B benchmark impact)"]
    ISO --> ENQ["Enqueue Jobs -> Worker"]
    ENQ --> RES["Poll /progress & View /results\n(Native findings + raw output)"]
```

---

## 8. AI Advisory Trust Boundary

```mermaid
flowchart TD
    Q["User Question / Analysis Request"] --> CONS{"Provider Configured &\nUpload Consent Boundary OK?"}
    CONS -->|"Unconfigured"| DET["Deterministic Fallback / Status\n(No external network call)"]
    CONS -->|"Configured"| ORCH["Bounded Single-Agent Orchestrator\n(max 6 steps, max 4 closed Evidence API calls)"]
    ORCH --> EV["Read-Only Evidence API & Hybrid Retrieval\n(PostgreSQL FTS + pgvector)"]
    ORCH --> LLM["LLM Provider\n(Ollama / Gemini / OpenAI-compatible)"]
    LLM --> VAL["Number, Claim & Attribution Validators\n(src/gamut/ai/number_check.py, claim_validator.py)"]
    VAL --> RESP["Advisory Response\n(Never modifies ground truth or metrics)"]
```

- **Strict Boundaries:** AI components cannot execute arbitrary SQL, mutate `match` or `case` ground-truth tables, or inject user upload data into Part A/B benchmark metrics.
