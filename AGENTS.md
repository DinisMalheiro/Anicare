# Anicare coding guide

Read [PROJECT_FOCUS.md](PROJECT_FOCUS.md) before choosing work. It is the
editable source of truth for product direction and uncommitted ideas. The
user's current request takes priority; do not implement backlog ideas without
being asked.

## Project map

- `src/anicare/domain/`: business entities and validation; no Flask or SQL.
- `src/anicare/repositories/`: database queries.
- `src/anicare/services/`: business workflows using domain and repositories.
- `src/anicare/web/`: Flask routes and request/response handling.
- `src/anicare/templates/`, `static/`: UI.
- `docs/schema.sql`, `docs/migrations/`: database schema and migrations.
- `tests/`: domain/service tests and PostgreSQL/PostGIS integration tests.

Keep changes narrow and follow the existing Portuguese naming and UI language.
For schema changes, update the schema and provide the matching migration.
Do not add dependencies unless the task needs them.

## Test pipeline

Use Python 3.11 or newer, the repository virtual environment, and install
`requirements.txt` once. From the repository root in PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q tests/test_publicacao_domain.py tests/test_publicacao_service.py
```

These focused tests need Python dependencies but no database. Before delivery,
run the full suite with `python -m pytest -q`; it also requires a local
PostgreSQL database with PostGIS, the schema from `docs/schema.sql`, and
`DATABASE_URL`/`SECRET_KEY` from `.env`. GitHub Actions provisions this
database and runs the same full suite for pushes and pull requests.

For UI changes, also run the app locally and manually check the affected page
and its relevant mobile/desktop state. Keep `.env` and real user data private.

**Destructive:** `scripts/reset_dev_database.py` truncates application data in
the database named by `DATABASE_URL`. Never run it unless the user explicitly
asks and the target is confirmed to be disposable.

## Working loop

1. Read the relevant code and current project focus.
2. Make the smallest change that meets the request.
3. Run focused tests, then the full suite when the environment allows.
4. Report what changed, checks run, and anything that still needs attention.
