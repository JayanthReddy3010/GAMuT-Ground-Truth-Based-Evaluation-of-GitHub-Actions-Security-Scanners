# GAMuT Documentation Index

This index lists the canonical user, architecture, methodology, operations, and deployment documentation for GAMuT.

## Getting Started & Operations
- [Setup & Operations Guide](SETUP_GUIDE.md) — Prerequisites, cross-platform bootstrap (`gamut.sh` / `gamut.ps1`), lifecycle commands, and clean-environment verification.
- [Demo Guide & Live UI Rehearsal](DEMO_GUIDE.md) — Walkthrough of the dashboards, Interactive Lab, and AI Assistant.
- [Database Setup & Canonical Seed](DATABASE_SETUP.md) — PostgreSQL 16 + `pgvector`, Alembic migrations, role isolation (`gamut_app`), and `gamut_seed.sql.gz` restoration.
- [Scanner Setup & Provisioning](SCANNER_SETUP.md) — Building and digest-verifying the 8 pinned offline scanner containers from `scanners.lock`.
- [Environment Variables & Configuration](ENVIRONMENT_VARIABLES.md) — Complete `.env` and `.env.prod.example` variable reference.
- [Troubleshooting Guide](TROUBLESHOOTING.md) — Diagnostics for database authentication, Docker, scanners, and runtime health.

## Architecture, APIs & Security
- [System Architecture](ARCHITECTURE.md) — Component boundaries, PostgreSQL job queue, worker supervision, and trust boundaries.
- [REST API Guide](API_GUIDE.md) — Endpoints, schemas, and error formats across Part A, Part B, Interactive Lab, and AI Assistant.
- [Interactive Lab & Upload Sandbox](INTERACTIVE_LAB.md) — Operator Mutation Lab, Custom Free Edit, and isolated workflow YAML uploads.
- [AI Advisory & Assistant Guide](AI_GUIDE.md) — Optional grounded AI workbench and side-panel assistant (`ollama`, `openai_compatible`, `gemini`).
- [Security Boundaries & Safe Operations](SECURITY.md) — Sandbox limits, `--network=none` scanner isolation, API token auth, and redaction rules.
- [Production Deployment & Hardening Guide](PRODUCTION_DEPLOYMENT.md) — `docker-compose.prod.yml` architecture, `db-init`, worker isolation, firewall, TLS, and backup/rollback.

## Research Methodology, Reproducibility & Governance
- [Research Methodology](RESEARCH_METHODOLOGY.md) — Controlled workflow mutation design (Part A), 14 operators, 3-way matching, and real-world corpus design (Part B).
- [Reproducibility Guide](REPRODUCIBILITY.md) — Reproducing metrics and validating stored raw evidence (`data/runs/`, `results/`).
- [Part A v2 Dataset Validation Summary](phase5_v2_validation_summary.md) — Automated v2 dataset validation output (`src/gamut/part_a/v2_validate.py`).
- [Source Dataset Licensing & Provenance Audit](phase5_licensing_and_provenance.md) — Upstream dataset and corpus SPDX licensing and provenance records.
- [Known Limitations](LIMITATIONS.md) — Methodological, single-author Phase 5 audit, and operational scope limitations.

## Development
- [Development Workflow](DEVELOPMENT_WORKFLOW.md) — Local development, linting, and testing workflow.
- [Contributing](CONTRIBUTING.md) — Test-database isolation (`gamut_test`), lockfile governance, and contribution guidelines.
