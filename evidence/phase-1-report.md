# Phase 1 evidence — 2026-12-22

Initial assistant-assisted implementation tested in an isolated local Python 3.12 environment with temporary SQLite databases.

- **20/20 HTTP integration tests passed** (17.589 seconds in the observed run).
- Local loopback smoke test: GET /docs returned 200; POST /login returned 200; GET /leads returned only record 1 for the seller Alice.
- Boundary defect observed during implementation: a record ID beyond SQLite's integer range raised OverflowError rather than returning a safe validation response. A regression test reproduced the error. The API path parameter now restricts IDs to the positive PostgreSQL INTEGER-compatible range; the same test and full suite pass.
- New self-contained HTML dashboard returns HTTP 200; no persistent token storage or external assets in the dashboard itself. Interactive UI click-through not verified.
- PostgreSQL adapter, Compose configuration and database isolation are documented but not executed in this environment. The tests do not prove PostgreSQL equivalence, production hardening, or a security certification.
- Private client systems were not involved. No public deployment.

## Make this your own
Reproduce the test suite, run the dashboard and explain why each role receives a different result. Add a new negative case and record your own observed red/green evidence before describing the project in interviews.
