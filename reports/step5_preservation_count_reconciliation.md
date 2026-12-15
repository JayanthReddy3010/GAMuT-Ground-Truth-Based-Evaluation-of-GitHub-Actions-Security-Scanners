# GAMuT — Step 5 Preservation Count Reconciliation Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Investigation Type:** Strictly Read-Only SQL & Preservation Reconciliation
**Verdict:** **STEP 5 PRESERVATION PASSED (`0` Step 5 modifications to executions, findings, matches, human labels, or historical experiments)**

---

## 1. Reported Count Differences

| Table | Step 4 End (`17:52 IST`) | GAP-02/03 Check (`18:00 IST`) | Pre-Step 5 (`18:34 IST`) | Post-Step 5 (`18:40 IST`) | Step 5 Delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| `execution` | 15,768 | 15,979 | 16,047 | **16,047** | **0** |
| `finding` | 25,120 | 25,375 | 25,429 | **25,429** | **0** |
| `match` | 9,284 | 9,284 | 9,284 | **9,284** | **0** |
| `case` | 312 | 312 | 312 | **312** | **0** |
| `finding_label` | 0 | 0 | 0 | **0** | **0** |

The `+68` executions (`15,979 -> 16,047`) and `+54` findings (`25,375 -> 25,429`) occurred **between `18:00 IST` and `18:15 IST`** — **before** the Gemini provider task (`18:15 IST`) and **before** Step 5 (`18:25`–`18:41 IST`).

---

## 2. Exact Source of the `+68` Executions and `+54` Findings

Read-only SQL queries against `gamut` (`execution`, `finding`, `experiment`) establish that all `279` executions inserted after Step 4 (`15,768 -> 16,047`) belong to the previously queued **interactive Lab experiments (`#5, #6, #8–#14, #17–#20`, `source = 'interactive'`)**, drained in two bursts when the automatic Lab `WorkerManager` (`api-worker-JayanthReddy-*`) was active:

1. **First burst (`12:25:23`–`12:28:11 UTC` / `17:55:23`–`17:58:11 IST`, `execution.id` `15769..15979`):**
   - Processed **`211`** queued interactive jobs across Experiments `#5, #6, #8, #9, #10, #11, #12, #13, #14, #17` and the start of `#18` (`+211` executions: `15,768 -> 15,979`; `+255` findings: `25,120 -> 25,375`).
   - Stopped at `12:28:11 UTC` on `execution.id = 15979` (`Experiment #18`, `worker_id = 'api-worker-JayanthReddy-13365'`, `status = 'incomplete'`).
2. **Second burst (`12:40:07`–`12:41:03 UTC` / `18:10:07`–`18:11:03 IST`, `execution.id` `15980..16047`):**
   - Resumed and completed the remaining **`68`** queued interactive Lab jobs:
     - `Experiment #18`: `21` executions (`id = 15980..16000`, superseding/completing `#18`)
     - `Experiment #19`: `23` executions (`id = 16001..16023`)
     - `Experiment #20`: `24` executions (`id = 16024..16047`)
   - Total: `21 + 23 + 24 =` **`+68` executions** (`15,979 -> 16,047`) and **`+54` findings** (`25,375 -> 25,429`), completing at `12:41:03 UTC` (`18:11:03 IST`).

These `+68` executions and `+54` findings were **not** part of Step 4 (`Experiment #21`) and **not** caused by Step 5; they were the automatic Lab background worker draining the pre-existing queued interactive Lab experiments (`#18–#20`).

---

## 3. Historical Benchmark & Step 5 Preservation Verification

- **Historical Part A & Part B Benchmark Experiments (`gamut` DB):**
  - `Experiment #3` (Part A): `7,200` canonical executions, `7,877` findings — **UNCHANGED**
  - `Experiment #7` (Part B): `624` canonical executions (`702` total), `876` findings — **UNCHANGED**
  - `Experiment #15` (Part B): `240` canonical executions, `703` findings — **UNCHANGED**
  - `Experiment #16` (Part B): `2,400` canonical executions, `5,466` findings — **UNCHANGED**
  - `Experiment #21` (Step 4): `5,200` canonical executions, `10,158` findings — **UNCHANGED**
- **Protected SHA-256 Hashes (`audit_preservation.py`):** `5/5` **MATCH** (`scanners.lock`, `truth/capability.yaml`, `part_a_manifest.json`, `part_a_v2_manifest.json`, `part_a_v2_metrics_e2.json`).
- **Sanitized Publication Repo (`/home/gjaya/gamut_github_publication`):** `git status --short` clean (untouched).

---

## 4. Conclusion

- **Zero unexplained discrepancies remain.**
- **Step 5 Preservation Result:** **PASS** — Step 5 changed `0` `execution`, `finding`, `match`, `case`, `finding_label`, or historical benchmark `experiment` rows.
