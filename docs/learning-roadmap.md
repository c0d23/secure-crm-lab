# Learn by doing — next milestones

## Phase 1: Authentication and authorization
- Run the API, log in as each role and explain why records differ.
- Add one test asserting that a manager cannot advance a lead belonging to another tenant. Watch it fail if a control regresses, then restore the secure behavior and run the suite.
- Write an English explanation of the difference between role and ownership. Record your own commands/results.

## Phase 2: Threat modeling and PostgreSQL
- Run the Compose configuration on your own computer; verify the database is not exposed on the host and validate the same authorization matrix on PostgreSQL.
- Produce a data-flow diagram, assets, trust boundaries and a threat-to-control register (STRIDE as a framework).
- Add database-level tenant controls and positive/negative integration tests. Compare behavior before and after. Do not touch a client's database.

## Phase 3: Vulnerability management and secure software delivery
- Use a dependency audit tool locally, review actual findings and applicability, fix a genuine issue or document the reason it is not applicable.
- Add CI for the test suite. Keep a dated report with initial vs final test outputs, dependency audit results and changes. Never invent findings.

## Phase 4: Detection and response
- Create synthetic audit events, detection rules and a local alert.
- Record a tabletop incident timeline, diagnosis and remediation, and verify that a revoked session cannot perform new actions.

## Portfolio
Before presenting this as independent work in a portfolio or interview, personally reproduce the tests and make an original contribution. Present the work as a learning lab, not a security audit of a live client system.
