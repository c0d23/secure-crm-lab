# Phase 1 — access control matrix
All organizations/users/leads are fictional. Authentication establishes identity; authorization restricts actions using authenticated role, organization and ownership.
| Action | Seller | Manager | Admin |
| --- | --- | --- | --- |
| List leads | Own only | Own org | Own org |
| Read lead | Own only | Own org | Own org |
| Advance lead stage | Own only | Own org | Own org |
| Read audit | Denied | Denied | Own org only |
| Access another organization | Denied | Denied | Denied |
| Submit arbitrary role or owner | Rejected | Rejected | Rejected |

Controls: opaque 32-byte random bearer tokens (only SHA-256 digest stored); 15-minute expiration; logout revocation; salted PBKDF2-HMAC-SHA256 (600,000 iterations); parameterized SQL; server-side scope on both SELECT and UPDATE; input schema disallows extra fields; conditional UPDATE rejects stale transitions. Audit only records actor, tenant, event, record identifier and timestamp. Login failures for unknown users use a dummy hash and generic error. This is a small educational app, not an audited production service. No TLS, rate limiting, MFA, database RLS, SIEM, or automated vulnerability scanner is implemented in this phase.
