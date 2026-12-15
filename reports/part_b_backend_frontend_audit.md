# GAMuT — Part B Backend API & Frontend Corpus Dashboard Audit

**Audit Mode:** Strictly Read-Only
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (`§§8.3, 15, 23, 25.4, 27.2`)

---

## 1. Backend API Audit (`http://127.0.0.1:8000`)

### A. Live Endpoint Verification
| Endpoint | Expected (`§23.2`) | Observed HTTP | Status & Notes |
|---|---|---|---|
| `GET /api/v1/health` | `200` | `200` | `{"status": "ok", "database": "ok"}` |
| `GET /api/v1/workflows?part=B&limit=5&offset=0` | `200` paginated | `200` | Returns `{items, total, limit, offset}` |
| `GET /api/v1/experiments` & `/7` & `/7/progress` & `/7/results` | `200` | `200` | Exp #7 (`source='benchmark'`, `254` completed jobs) |
| `GET /api/v1/scanners` | `200` | `200` | Returns `{items, total, limit, offset}` |
| `GET /api/v1/capability` | `200` | **`404`** | Implemented as `GET /api/v1/corpus/capabilities` (`200`) |
| `GET /api/v1/metrics/corpus/coverage` | `200` | **`404`** | Consolidated under `GET /api/v1/corpus/overview` (`200`) / `/corpus/metrics` |
| `GET /api/v1/metrics/corpus/agreement` | `200` | **`404`** | Consolidated under `GET /api/v1/corpus/overview` (`200`) |
| `GET /api/v1/metrics/corpus/runtime` | `200` | **`404`** | Consolidated under `GET /api/v1/corpus/overview` (`200`) |
| `GET /api/v1/metrics/corpus/reliability` | `200` | **`404`** | Consolidated under `GET /api/v1/corpus/overview` (`200`) |
| `GET /api/v1/corpus/workflows?limit=5&offset=0` | `200` paginated | `200` | Uses `page` / `page_size` instead of `limit` / `offset` |
| `GET /api/v1/finding-labels/queue` | `200` paginated | `200` | **Unbounded list:** no `limit`/`offset` pagination (returns all `180` rows); `latest_label` is not filtered by requesting reviewer |
| `GET /api/v1/finding-labels/summary` | `200` | `200` | Returns `human_labels_present: false`, `total_sampled_items: 180` |

### B. Backend Compliance Findings
- **Positive:** No `GET` endpoint executes scanners; `POST /api/v1/corpus/scans` returns `202` and enqueues jobs; `GET /api/v1/corpus/exports/json` and `/csv` enforce `§26` aggregate-only policy without named repository finding lists.
- **Defects:**
  1. `§23.2` route contract mismatch (`/api/v1/metrics/corpus/*` and `/api/v1/capability` return `404`).
  2. `GET /api/v1/finding-labels/queue` violates `§23.1` pagination (`limit`/`offset`).
  3. Missing `finding_label` inter-reviewer agreement / Cohen's kappa, R3 adjudication endpoint, per-class precision breakdown, and two-reviewer completion lock (`§27.2`).

---

## 2. Live Frontend Corpus Dashboard Audit (`http://127.0.0.1:5173/`)

Verified via live browser inspection (`a5522ba3-...`, `0` console errors, `0` HTTP 4xx/5xx across `38` requests) and source inspection of `frontend/src/components/CorpusPartBTab.tsx`:

1. **Mandatory Caption & Separation:**
   - `"Native scanner findings. No ground truth. Not a measure of accuracy."` is visibly displayed.
   - Strictly separated from Part A recall/rankings; no Part A data appears in Corpus charts/tables.
2. **Corpus Overview (`81` / `78` / `0` / `3` / `30` / `30`):**
   - Renders all 6 KPIs and 8 scanner rows (`78/78`, `100.0%`, `876` total findings).
   - **Gap:** Omits explicit per-status columns (`failed`, `timed_out`, `unsupported`, `skipped`) and `p95` runtime (only `Median Runtime (ms)` is shown).
3. **Workflow Explorer:**
   - Server-side pagination (`Page 1` -> `Page 2` -> `Page 1`), filters (`Status = invalid` -> `3` rows; `Licence = MIT` -> `44` rows), and context warnings (`Incomplete context (unresolved local refs)`, `Complete context`, `Invalid YAML (not scanned); unresolved local refs`) all work.
4. **Workflow Detail (`#75` `Azure/Azure-Sentinel`):**
   - Displays context warning banner with unresolved local dependency paths, scanner filter, `Native Findings` table, and `Original YAML`.
   - **Gap:** No links from findings or executions to raw stored evidence (`data/runs/part_b/exp_7/...`).
5. **Scanner Comparison:**
   - Displays all `28` pairwise Jaccard rows (workflow + class) and the `8 × 5` frozen capability matrix.
   - **Gap:** Table-only (no Apache ECharts heatmap or runtime box plot as described in `§12`/`§15`).
6. **Finding-Label Sample:**
   - Displays `"Sampled Items: 180 | Human Labels Present: false"` and withholds precision estimates (`"Precision estimates are withheld until genuine human finding labels are submitted."`).
   - **Gap:** Read-only table of all `180` rows with **no pagination** and **no UI form/buttons to submit `true_positive` / `false_alarm` / `unclear` labels** (`POST /api/v1/finding-labels`).
