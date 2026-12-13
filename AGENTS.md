# Repository instructions

## Project

This repository contains a Hungarian-language study planning and progress assistant.

The application supports multiple student accounts. Each student manages courses, assignments, exams, reading tasks, availability, estimates, study sessions, and plan versions.

The core planner must work without an external AI service. AI may suggest a task-duration estimate; it must never control calendar scheduling.

## Architecture

- Use Python, Django, Django REST Framework, and PostgreSQL.
- Keep the application as a modular Django monolith.
- Use Django templates with focused JavaScript enhancements; do not introduce a separate frontend application without an explicit requirement.
- Keep domain logic, HTTP/API handling, persistence, and external AI integration in separate modules.
- Document the OpenAPI schema and keep it consistent with the implemented API.
- Use timezone-aware datetimes. Store timestamps consistently and display them in Europe/Budapest.
- Add and commit Django migrations for every database schema change.
- Do not use SQLite as a substitute for PostgreSQL in integration tests.

## Domain invariants

- Every student-owned record must be scoped to its authenticated owner in the backend. Hiding another user’s records only in the UI is insufficient.
- A user has at most one active plan covering all their active courses and tasks.
- Plan previews must not change the active plan. Approval must activate a new version atomically.
- Keep approved plan versions immutable. Restoring an old version creates a new version and must revalidate current hard constraints.
- Mark a plan stale when scheduling inputs change; keep the previous active plan until a replacement is approved.
- Never schedule outside the student’s availability or above the daily study maximum.
- Treat the weekly study target as a soft target. Availability and the daily maximum are hard limits.
- A study block is 25–120 minutes in 5-minute increments. A shorter final block is allowed. Leave a 10-minute break between blocks; count breaks as calendar time, not study time.
- The planner must be deterministic for the same accepted estimates, availability, tasks, and settings.
- A missed session contributes zero actual study time. A partially completed session requires actual minutes. Completed sessions may include actual minutes; if omitted, planned minutes may reduce remaining work but must not be recorded as measured personal study pace.
- Completing all planned sessions must not automatically mark the task complete; ask the student to confirm completion.
- If work cannot fit before a deadline, produce a partial plan that respects every hard constraint and reports the time deficit and risk.

## AI integration

- Keep AI behind a replaceable adapter. Include a deterministic mock for tests.
- The application must continue with its rule-based estimate if the AI adapter is disabled, times out, returns invalid output, or fails.
- Use a 10-second timeout and no automatic retry.
- The AI may receive only structured task type, difficulty, quantity, and aggregated prior actual study times.
- Never send account IDs, email addresses, course names, task titles/descriptions, notes, credentials, session tokens, or other identifying information to the AI provider.
- Reject an AI estimate that is invalid or differs by more than ±25% from the applicable rule-based estimate. Do not silently clamp invalid output.
- Never put a real AI API key or other real secret in source code, fixtures, logs, documentation, prompts, or .env.example.

## Security and privacy

- Use Django’s password hashing and security mechanisms; do not implement password storage yourself.
- Protect state-changing session-authenticated API requests against CSRF.
- Keep .env, private keys, local backups, and generated credentials out of Git. .env.example must contain placeholders only.
- Store deploy-time Kubernetes secrets as encrypted Sealed Secrets. Keep the decryption key outside the repository and document its backup and recovery.
- Use fictional test data only.
- Logs may contain a request ID, operation, status, error code, and internal non-direct identifier. Never log passwords, email addresses, cookies, session tokens, task titles, learning content, or full request/response bodies.
- Do not weaken authentication, authorization, security checks, or tests to make a build pass.

## Testing and quality

- Add tests for every material behavior change.
- Cover planner rules with unit tests, API behavior and ownership with integration tests, and key user flows with Playwright.
- Keep tests meaningful. Do not skip, delete, or weaken a failing test without documenting the underlying reason and adding an equivalent check.
- Run the relevant tests and checks after changes. Report only results that were actually observed.
- Keep test fixtures deterministic and free of real personal data or credentials.
- Keep SLO targets and measurements distinct: do not claim a target is met without a reproducible measurement.

## Deployment and operations

- Use Docker Compose for local development and k3d for the local Kubernetes demonstration.
- Use Helm for application configuration and Argo CD for Git-based desired state.
- Keep dev, staging, and prod configuration separate. Promote the same image digest across environments; do not rebuild an image for each environment.
- Roll back by restoring the previous image digest in Git and allowing Argo CD to reconcile.
- Create a PostgreSQL backup before a release. Store it outside the cluster and outside Git; retain the latest three backups.
- Keep database migrations backward-compatible with the previous application version where practical.
- Provide and maintain tested backup/restore and rollback runbooks.
- Keep the local observability stack resource-conscious. Avoid high-cardinality or personally identifying metric labels.

## Documentation and working approach

- Keep the README, architecture, requirements, decisions, API documentation, runbooks, and AI-use record aligned with the implementation.
- Document assumptions that affect estimates, scheduling, security, or operations; make adjustable values configurable where practical.
- Prefer the smallest implementation that satisfies the stated requirements. Do not add services or features without a clear project need.
- Inspect existing code and instructions before editing. Preserve working changes and report assumptions or blockers clearly.
- For implementation requests, make the requested repository changes and verify them; do not stop after describing a plan.