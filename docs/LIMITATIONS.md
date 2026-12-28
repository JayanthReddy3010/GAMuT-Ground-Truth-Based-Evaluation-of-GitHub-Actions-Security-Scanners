# GAMuT Known Limitations

**Purpose:** Transparent summary of GAMuT's scientific, scanner, AI, deployment, and environmental verification limitations.

---

## 1. Scientific & Methodological Limitations
- **Single-Author Ground-Truth Review:** Part A v2 ground-truth validation was conducted by a single reviewer with AI advisory checks; independent two-reviewer inter-rater reliability (Cohen's kappa) remains pending (`docs/phase5_single_author_review_report.md`).
- **Part B Lacks Exhaustive Ground Truth:** Real-world corpus workflows (`Experiment #21`, `650` workflows) do not have exhaustive manual vulnerability labels; therefore Part B reports native signal counts, pairwise Jaccard agreement, and execution reliability—not recall, precision, or F1.
- **Historical `DEF-05` `T1` Span Sensitivity:** Preserved in `results/` and `docs/phase5_v2_matching_and_sensitivity_report.md`.

## 2. Scanner & Architecture Limitations
- **Capability Scoping:** Not all 8 scanners target all 5 weakness classes; recall is computed strictly within `truth/capability.yaml`.
- **Part B Zero-Finding Observation:** In `Experiment #21` (`650` workflows), `octoscan` (`0.1.7`) and `gitleaks` (`8.30.1`) each recorded `650/650` `completed_zero_findings` executions (`0` raw and normalized findings) under their documented offline configurations; this reflects that experiment population rather than a universal claim about those tools.
- **`x86_64` / `amd64` Only:** Pinned scanner Docker images require `linux/amd64`; `ARM64` hosts are unsupported.
- **Local Single-Host Deployment:** No multi-tenant user authentication or TLS termination is bundled in FastAPI (`127.0.0.1:8000`).

## 3. AI Advisory Limitations
- AI explanations, clustering, and rule-mapping drafts are strictly advisory and never establish ground truth.
- Structural/numerical validation checks grounded numbers against Evidence API outputs but does not guarantee semantic perfection of free-form LLM prose.
- Live external AI provider calls (`gemini`, `openai_compatible`, `ollama`) were not executed in unconfigured clean-clone verification.

## 4. Clean-Environment Verification Boundaries (R5)
- Clean-clone bootstrap, blank-database seed restoration, idempotency, and live runtime operation were verified on both Ubuntu/WSL2 and native Windows where host prerequisites (Python, `uv`, Node.js, Docker) were already installed.
- Pristine-OS installation (host lacking Docker, Python, `uv`, and Node.js) and cold scanner image builds from an empty Docker daemon were not executed.
- The 8-scanner real Docker test suite, 90-test regression suite, frontend build, and Playwright E2E were executed on Ubuntu; native Windows verified `setup`, `start`, `status`, `stop`, blank-DB seed restoration, Semgrep rule download, and live `zizmor` execution.
