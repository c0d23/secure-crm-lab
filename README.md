# Secure CRM Lab
A hands-on local AppSec learning project inspired by ordinary sales workflows. Entirely fictional data. An independent learning lab, not a security assessment of any real customer system.

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![FastAPI](https://img.shields.io/badge/FastAPI-API-009688) ![SQLite](https://img.shields.io/badge/SQLite-verified-003B57) ![Scope](https://img.shields.io/badge/scope-local%20lab-orange)

## What this demonstrates

A miniature multi-tenant CRM in which sales representatives move leads through a pipeline. The API must enforce both role permissions and record ownership, even when a user bypasses the browser interface.

```mermaid
flowchart LR
    U[Local dashboard / API client] --> A[FastAPI]
    A --> B[Authentication / session]
    B --> C[Role + tenant + ownership]
    C --> D[(SQLite / PostgreSQL)]
    C --> E[Audit trail]
    E --> D
```

| Security control | Implementation |
| --- | --- |
| Authentication | Salted PBKDF2-HMAC-SHA256 password hashes |
| Sessions | Opaque bearer tokens, SHA-256 digest, expiry and revocation |
| Authorization | Server-side tenant and owner filtering on read and write |
| Input validation | Typed payloads, bounded IDs and valid stage transitions |
| Data access | Parameterized SQL and conditional updates |
| Accountability | Tenant-scoped audit events |

**Evidence:** 20 integration tests passed against SQLite; a boundary-ID error was reproduced, fixed and regression-tested. See the [test output](evidence/sqlite-test-output.txt) and [test report](evidence/phase-1-report.md). PostgreSQL and Docker are provided but still require validation.

## Quick start (Mac, Windows, Linux)
Use Python 3.12. Create an isolated virtual environment and install dependencies.
```sh
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```
Choose your own throwaway password, at least 12 characters. Do not use a real password. For macOS/Linux:
```sh
read -s LAB_DEMO_PASSWORD; export LAB_DEMO_PASSWORD
python -m app.main
```
For Windows PowerShell, assign a throwaway password to `$env:LAB_DEMO_PASSWORD` in the current terminal before running `python -m app.main`. The first startup seeds users with the chosen password; later restarts reuse the stored hashes until you deliberately reset your local test DB.
Open **http://127.0.0.1:8000/** for the self-contained dashboard. You can also open /docs (Swagger UI may need external assets). Stop with Ctrl+C. Do not expose this app publicly or use real customer data.

## Try it yourself
1. In /docs call POST /login with username alice and your local password.
2. Copy access_token into the Authorize dialog (Bearer). GET /me shows the authenticated role.
3. GET /leads returns lead 1 only. You cannot read lead 2 (another seller) or lead 3 (another organization).
4. PATCH /leads/1 with {"stage":"qualified"} succeeds. Try a skipped stage on a new fixture; validation rejects invalid transitions.
5. Log out, sign in as maria, then GET /leads includes leads 1 and 2. As admin-a you can view org-a audit events. As bruno you can see only lead 3.
6. POST /logout revokes a token; another call with the same token returns 401.

## Tests
```sh
python -m unittest discover -s tests -v
```
Uses HTTPX ASGI transport and fresh temporary SQLite databases, not a network or customer account.
See [role matrix](docs/role-matrix.md) and [learning roadmap](docs/learning-roadmap.md).

## Optional PostgreSQL (not yet validated)
Docker Compose configuration is provided for a local database; Docker/PG were unavailable in the initial environment, so successful SQLite integration tests do not establish PostgreSQL equivalence. Set LAB_DEMO_PASSWORD and separate LAB_PG_PASSWORD (throwaway values in your terminal, never committed) then:
```sh
docker compose up --build
```
Only API port 8000 is mapped, on 127.0.0.1; DB is not published. Use docker compose down when finished (preserves the synthetic volume). The image and PostgreSQL driver require downloads during setup. This app is a deliberate learning scope, not production-ready.

## Design references
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [FastAPI async testing](https://fastapi.tiangolo.com/advanced/async-tests/)
