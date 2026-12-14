# GAMuT — Phase 5 Protocol Addendum v1: Single-Author & Advisory-AI Review Deviation

**Status:** Active Versioned Addendum (Subordinate to `GAMuT_Final_Implementation_Plan_improved.md`, which remains unmodified).  
**Effective Scope:** Phase 5 (`part_a_v2`, `60`-case audit sample, `sampling_seed = 42`).

---

## 1. Original Authoritative Requirement (§6.10 & §27.1)

`GAMuT_Final_Implementation_Plan_improved.md` (§6.10 and §27.1) specifies:
- Two independent human reviewers (`R1` and `R2`), neither reviewing operators they authored when avoidable.
- A third human adjudicator (`R3`) resolving disagreements.
- Cohen's kappa computed per question (`realistic`, `weakness_present`, `twin_clean`) and stored in the `audit` table.

---

## 2. Documented Deviation & Unavailability of Independent Human Reviewers

Because independent human reviewers were unavailable and the project owner authored all 14 mutation operators, the original two-independent-human-reviewer protocol could not be executed. This addendum records the approved alternative process without altering the authoritative plan.

---

## 3. Single-Author Human Examination & 60-Case AI Advisory Review

1. **Blinded AI Advisory Review (Checkpoint F):**
   - Two isolated AI sessions (`Gemini 4 Hydrogen (Medium)` and `OpenAI GPT-6`, `2026-12-13`) independently examined the blinded 60-case bundle (`/tmp/gamut_v2_ai_review_bundle.zip`, `a8b6f717...`).
   - Agreement: `60/60` `plausible` (`realistic`), `60/60` `clean` (`twin_clean`), `53/60` (`weakness_present`), with `7` disagreements (`035`, `037`, `128`, `186`, `242`, `251`, `256`) and `1` shared `uncertain` (`246`).
   - Recorded in `docs/phase5_v2_ai_review_reconciliation.md` and `results/phase5_v2_ai_review_summary.json` (`c34c140e...`).
2. **Single-Author Human Examination (Checkpoint G):**
   - The project owner manually examined all `60` sampled cases and supplied final decisions (`60/60` `Yes` / `Yes` / `Yes` → `60` `plausible`, `60` `present`, `60` `clean`).
   - Recorded in `results/phase5_single_author_review_decisions.json` (`e3227c10...`) and `docs/phase5_single_author_review_report.md` (`ecebdbe7...`).
   - Individual per-case narrative observations and timestamps were not separately supplied beyond the 60-case decision table (`null` in JSON).

---

## 4. Mandatory Non-Equivalence & Validity Disclosures

> Phase 5 used an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers were unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol. Human inter-reviewer agreement and Cohen's kappa were not established. AI reviews were advisory and were not treated as independent human ground-truth labels.

- **AI Reviewers Are Not Human Reviewers:** AI outputs were strictly diagnostic/advisory and were never inserted into `R1`/`R2`/`R3` slots or the PostgreSQL `audit` table (`audit = 0`).
- **No Cohen's Kappa:** No human inter-reviewer agreement or Cohen's kappa was computed or claimed.
- **Research Validity Implications:** Ground-truth labels for the 60-case sample reflect single-author examination rather than independent multi-reviewer consensus; operator-author confirmation bias remains a documented threat to validity (§22).
- **No Fabricated Records:** No fictional `R1`/`R2`/`R3` identities, synthetic labels, or agreement statistics were created.
