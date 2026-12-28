# GAMuT Documentation Index

This index organizes all documentation in `docs/` into twelve functional categories without altering or relocating existing historical records.

---

## 1. Project Architecture & Design
- [Phase 5 Part B Dashboard](phase5_part_b_dashboard.md) — Part B dashboard design and endpoint integration notes.

## 2. Installation & Setup
- [Setup Guide](SETUP_GUIDE.md) — End-to-end local environment setup for WSL2/Linux, Python, Node.js, and Docker.
- [Environment Variables](ENVIRONMENT_VARIABLES.md) — Complete reference for `POSTGRES_*`, `GAMUT_APP_*`, `GAMUT_AUTO_WORKER`, and `GAMUT_AI_*`.
- [Development Workflow](DEVELOPMENT_WORKFLOW.md) — Day-to-day commands for running backend, frontend, linters, and tests.
- [Reproducibility Guide](REPRODUCIBILITY.md) — Steps to reproduce pinned environments and benchmark artifacts.
- [Demo Guide](DEMO_GUIDE.md) — Walkthrough for demonstrating GAMuT dashboards and features.

## 3. Database & Migrations
- [Database Setup](DATABASE_SETUP.md) — PostgreSQL 16 Docker setup, `gamut_test` isolation, and Alembic migration instructions.
- [Phase 5 Metrics & Experiment Isolation](phase5_metrics_and_experiment_isolation.md) — Experiment-level isolation and metric query separation (`Part A` vs `Part B`).

## 4. Benchmark Methodology
- [Part B Methodology](part_b_methodology.md) — Real-world corpus selection, scanning protocol, and analytical boundaries.
- [Part B Results & Limitations](part_b_results_and_limitations.md) — Summary of Part B corpus findings and methodological limitations.
- [Phase 5 Protocol Addendum v1](phase5_protocol_addendum_v1.md) — Formal protocol addendum for Phase 5 execution and validation.
- [Phase 5 Licensing & Provenance](phase5_licensing_and_provenance.md) — Upstream workflow licensing verification and provenance tracking.
- [Phase 5 Part B Corpus Ingestion](phase5_part_b_corpus_ingestion.md) — Ingestion pipeline and deduplication rules for Part B workflows.

## 5. Ground Truth & Mutation Documentation
- [Phase 2 Mutation Engine](phase2_mutation_engine.md) — Deterministic hardening and 14 vulnerability mutation operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`).
- [Part A Ground-Truth Readiness Audit](part_a_ground_truth_readiness_audit.md) — Audit of Part A base workflows, cases, and ground-truth schemas.
- [Phase 5 Human Review Handoff](phase5_human_review_handoff.md) — Handoff package for Part A ground-truth review.
- [Phase 5 Single-Author Review Report](phase5_single_author_review_report.md) — Single-author ground-truth audit results and disclosures.
- [Phase 5 v2 Human Review Cases 6–60](phase5_v2_human_review_cases_6_to_60.md) — Detailed human review log for Part A v2 cases 6–60.
- [Phase 5 v2 Validation Summary](phase5_v2_validation_summary.md) — Safe-YAML, schema, and predicate validation summary for v2 cases.

## 6. Scanner Configuration & Integration
- [Scanner Setup](SCANNER_SETUP.md) — Pinned versions, Dockerfiles, offline invocations, and digest verification for all 8 scanners.
- [Phase 3 Execution Engine](phase3_execution_engine.md) — Worker job queue (`SKIP LOCKED`), container execution, and finding normalization.
- [Probe Report](probe_report.md) — Synthetic probe verification of offline scanner containers.
- [Phase 5 Part B Batch Scanning](phase5_part_b_batch_scanning.md) — Directory-batched and repo-shaped scanning execution for Part B.

## 7. Metrics & Evaluation
- [Phase 4 Matching & Metrics](phase4_matching_and_metrics.md) — Differential matching, location tolerances, Wilson CIs, and cluster bootstrap.
- [Phase 5 v2 Matching & Sensitivity Report](phase5_v2_matching_and_sensitivity_report.md) — Tolerance sensitivity (`overlap`, `lines_2`, `lines_5`, `whole_step`) analysis.
- [Phase 5 v2 Metrics Report](phase5_v2_metrics_report.md) — Part A v2 benchmark metric outputs.
- [Phase 5 Part B Metrics & Reliability](phase5_part_b_metrics_and_reliability.md) — Part B coverage, density, Jaccard agreement, and runtime metrics.

## 8. AI Advisory Analysis
- [Part B AI-Assisted Finding Review Methodology Amendment](part_b_ai_assisted_finding_review_methodology_amendment.md) — Approved methodological amendment introducing AI-assisted advisory review.
- [Part B AI Review Owner Decisions](part_b_ai_review_owner_decisions.md) — Project owner decisions on sampling, provider, and advisory framing.
- [Phase 5 v2 AI Review Protocol](phase5_v2_ai_review_protocol.md) — Prompting, schema, and advisory storage protocol for Part A/B AI checks.
- [Phase 5 v2 AI Review Reconciliation](phase5_v2_ai_review_reconciliation.md) — Reconciliation of AI advisory outputs against human checks.

## 9. Research Documentation
- [GAMuT Implemented System Research Documentation](GAMUT_IMPLEMENTED_SYSTEM_RESEARCH_DOCUMENTATION.md) — Comprehensive IEEE/conference paper technical reference grounded in verified implementation and DB evidence.
- [Reviewer Guide](reviewer_guide.md) — Guide for external/academic reviewers inspecting GAMuT artifacts.

## 10. Audit & Verification Reports
- [Open Items](open_items.md) — Tracked open items and deferred follow-ups.

## 11. Historical Implementation Reports
  - [Phase 5 v2 Remediation Spec](gamut_phase5_v2_remediation_spec.md)

## 12. Deployment & Operations
- [Setup Guide](SETUP_GUIDE.md) — Local/WSL2 runtime setup and service startup sequence.
- [Database Setup](DATABASE_SETUP.md) — PostgreSQL container operations, role separation, and backup/migration notes.
- [Scanner Setup](SCANNER_SETUP.md) — Offline Docker image build, digest pinning, and `sync-scanners` operations.
- [Environment Variables](ENVIRONMENT_VARIABLES.md) — Runtime configuration and secret-handling requirements.
