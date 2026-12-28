# GAMuT Documentation Index

This index organizes the canonical user, architecture, scientific, and operational documentation in `docs/`, along with preserved phase-level scientific specifications and audit records.

---

## 1. Installation, Configuration & Operations
- [Setup Guide](SETUP_GUIDE.md) — Native Windows PowerShell (`.\gamut.ps1`) and Ubuntu Bash (`./gamut.sh`) installation, startup, status, and reset.
- [Environment Variables](ENVIRONMENT_VARIABLES.md) — Complete configuration reference for PostgreSQL, backend, worker, uploads, and optional AI providers.
- [Database Setup](DATABASE_SETUP.md) — PostgreSQL 16 + pgvector setup, Alembic migrations (`b8c9d0e1f2a3`), canonical seed restoration, and `gamut_test` isolation.
- [Scanner Setup](SCANNER_SETUP.md) — Pinned versions, Dockerfiles, offline `--network=none` execution, Semgrep vendored rules, and `verify-scanners`.
- [Troubleshooting](TROUBLESHOOTING.md) — Safe diagnostics and resolution procedures for setup, ports, Docker, PostgreSQL, scanners, and AI.

## 2. Architecture, Features & APIs
- [Architecture Guide](ARCHITECTURE.md) — Component boundaries, worker/scanner/evidence/matching/Lab/AI lifecycles, and Mermaid diagrams.
- [API Guide](API_GUIDE.md) — FastAPI `/api/v1` router groups, OpenAPI (`/docs`), error semantics, and verified examples.
- [Interactive Lab Guide](INTERACTIVE_LAB.md) — Operator Mutation Lab, Custom Free Edit, Upload Workflow YAML sandbox, and benchmark isolation.
- [AI Guide](AI_GUIDE.md) — Advisory capabilities, deterministic Evidence API, validators, privacy boundaries, and unconfigured fallback.
- [Security Guide](SECURITY.md) — Local threat model, container isolation, upload validation, secret redaction, and destructive-reset warnings.

## 3. Scientific Methodology & Reproducibility
- [Research Methodology](RESEARCH_METHODOLOGY.md) — Part A mutation benchmark, Part B corpus observation, matching tolerances, metric formulas, and validity threats.
- [Reproducibility Guide](REPRODUCIBILITY.md) — Lockfiles, canonical restored-seed checkpoint, `data/` & `results/` inventory, raw evidence hashing, and R5 boundaries.
- [Limitations](LIMITATIONS.md) — Scientific, scanner, AI, deployment, and environmental verification limitations.
- [GAMuT Implemented System Research Documentation](GAMUT_IMPLEMENTED_SYSTEM_RESEARCH_DOCUMENTATION.md) — Detailed technical reference grounded in verified implementation and DB evidence.
- [Reviewer Guide](reviewer_guide.md) — Guide for external/academic reviewers inspecting GAMuT artifacts.
- [Demo Guide](DEMO_GUIDE.md) — Walkthrough for demonstrating GAMuT dashboards and Interactive Lab features.

## 4. Development & Contribution
- [Development Workflow](DEVELOPMENT_WORKFLOW.md) — Backend/frontend commands, safe vs. Docker pytest suites, linting, and Playwright E2E.
- [Contributing Guide](CONTRIBUTING.md) — Code, migration, lockfile, and scientific-evidence preservation rules.

## 5. Preserved Scientific Specifications & Phase Records
- **Part A & Ground Truth:**
  - [Phase 2 Mutation Engine](phase2_mutation_engine.md)
  - [Part A Ground-Truth Readiness Audit](part_a_ground_truth_readiness_audit.md)
  - [Phase 5 Human Review Handoff](phase5_human_review_handoff.md)
  - [Phase 5 Single-Author Review Report](phase5_single_author_review_report.md)
  - [Phase 5 v2 Human Review Cases 6–60](phase5_v2_human_review_cases_6_to_60.md)
  - [Phase 5 v2 Validation Summary](phase5_v2_validation_summary.md)
  - [Phase 5 v2 Remediation Spec](gamut_phase5_v2_remediation_spec.md)
- **Execution, Matching & Metrics:**
  - [Phase 3 Execution Engine](phase3_execution_engine.md)
  - [Probe Report](probe_report.md)
  - [Phase 4 Matching & Metrics](phase4_matching_and_metrics.md)
  - [Phase 5 Metrics & Experiment Isolation](phase5_metrics_and_experiment_isolation.md)
  - [Phase 5 v2 Matching & Sensitivity Report](phase5_v2_matching_and_sensitivity_report.md)
  - [Phase 5 v2 Metrics Report](phase5_v2_metrics_report.md)
- **Part B Corpus & AI Advisory Review:**
  - [Part B Methodology](part_b_methodology.md)
  - [Part B Results & Limitations](part_b_results_and_limitations.md)
  - [Phase 5 Protocol Addendum v1](phase5_protocol_addendum_v1.md)
  - [Phase 5 Licensing & Provenance](phase5_licensing_and_provenance.md)
  - [Phase 5 Part B Corpus Ingestion](phase5_part_b_corpus_ingestion.md)
  - [Phase 5 Part B Batch Scanning](phase5_part_b_batch_scanning.md)
  - [Phase 5 Part B Dashboard](phase5_part_b_dashboard.md)
  - [Phase 5 Part B Finding Label Sampling](phase5_part_b_finding_label_sampling.md)
  - [Phase 5 Part B Metrics & Reliability](phase5_part_b_metrics_and_reliability.md)
  - [Part B AI-Assisted Finding Review Methodology Amendment](part_b_ai_assisted_finding_review_methodology_amendment.md)
  - [Part B AI Review Owner Decisions](part_b_ai_review_owner_decisions.md)
  - [Phase 5 v2 AI Review Protocol](phase5_v2_ai_review_protocol.md)
  - [Phase 5 v2 AI Review Reconciliation](phase5_v2_ai_review_reconciliation.md)
  - [Open Items](open_items.md)
