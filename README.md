# Innovatech Employee Management Portal

Status: **Stage 2 complete** (backend, PostgreSQL, dev auth, mock AD). Real AD execution is disabled.

## Run and test Stage 2

### A. Automated tests (no database or Docker needed)

Requires Python 3.12+. Tests use an in-memory SQLite database.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -v
```

Expected: all tests pass. Covers authentication and roles, input validation (injection-style
payloads are rejected), onboarding/offboarding, simulated failed and partial AD operations,
audit logging, password never stored or returned by read endpoints, and a check that the
Alembic migration matches the models.

### B. Run the full stack with PostgreSQL

```bash
cp .env.example .env
# edit .env: set POSTGRES_PASSWORD (and the same value inside DATABASE_URL),
# JWT_SECRET (>= 32 chars), DEV_HR_PASSWORD and DEV_IT_PASSWORD (>= 12 chars)
docker compose up --build
```

The backend applies migrations (`alembic upgrade head`) on start and listens on
http://127.0.0.1:8000. Interactive API docs: http://127.0.0.1:8000/docs

### C. Try the lifecycle with curl

```bash
BASE=http://127.0.0.1:8000
TOKEN=$(curl -s $BASE/api/auth/dev-login -H 'Content-Type: application/json' \
  -d '{"username":"hr.admin","password":"<DEV_HR_PASSWORD>"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $TOKEN"

# Onboard (response contains the one-time temporary password)
curl -s $BASE/api/employees -H "$AUTH" -H 'Content-Type: application/json' -d '{
  "first_name":"Anna","last_name":"de Vries","department":"Finance",
  "job_title":"Financial Analyst","start_date":"2026-12-01","manager":"Peter Jansen"}'

curl -s "$BASE/api/employees?q=anna" -H "$AUTH"
curl -s $BASE/api/departments -H "$AUTH"
curl -s $BASE/api/stats -H "$AUTH"
curl -s $BASE/api/audit-logs -H "$AUTH"
curl -s -X POST $BASE/api/employees/<id>/offboard -H "$AUTH"
```

Demonstrate failure handling with the mock: a last name starting with `Fail` makes
account creation fail, `Partial` makes group assignment fail (status `provisioning_failed`,
operation `partial`, listed under `needs_attention` in `/api/stats`).

## Authentication design

Routes only see a `Principal` (username + roles). Token checking sits behind a `TokenVerifier`:
`AUTH_MODE=dev` uses locally issued tokens; `AUTH_MODE=oidc` validates Keycloak RS256 tokens via
JWKS and reads roles from `realm_access.roles`. Switching means changing configuration only.
Dev mode refuses to start with `ENVIRONMENT=production`.

| Role | Permissions |
|---|---|
| `hr_admin` | read everything, onboard, offboard |
| `it_admin` | same, plus per-step AD operation details |

## Password handling

1. The temporary password is generated on the AD side of the `ADProvisioner` boundary, never typed in a form.
2. It has no database column and is never written to the audit log (keys matching pass/secret/token are dropped).
3. It is held as a `SecretStr`, is masked in `repr`, and a logging filter redacts secret-looking values.
4. It is returned once, in the response to the successful onboarding request only, with `Cache-Control: no-store`.
   Set `REVEAL_TEMP_PASSWORD=false` to never return it.
5. Stage 6 will deliver it to the AD script over the JEA channel and set "user must change password at next logon".

## Not done yet

Frontend (Stage 3), integration (Stage 4), real AD via JEA (Stage 6), Compose/CI polish (Stage 7).
