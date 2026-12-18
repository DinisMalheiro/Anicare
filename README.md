# Anicare

Every Life Deserves a Chance. Anicare is a community-driven animal rescue
platform designed to help abandoned and vulnerable animals find safety, care,
and a new home. It connects citizens, volunteers, and animal welfare
communities through geolocated sightings, shared information, and direct
communication.

## Installation (Windows)

1. Install Python 3.11 or newer and PostgreSQL with PostGIS.
2. In PowerShell, from the project folder, create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install the pinned Python dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set `DATABASE_URL` and `SECRET_KEY`.
5. Create the database and run `docs/schema.sql` in pgAdmin.
6. Start the app:

   ```powershell
   $env:PYTHONPATH = "src"
   python -m anicare.main
   ```

   The development server listens on the network so other devices on the same
   trusted Wi-Fi can open `http://<computer-ip>:5000`. Allow inbound TCP port
   5000 through Windows Firewall for the local subnet if needed. Do not use this
   development server on an untrusted network or expose it to the internet.

## Development workflow

Read [AGENTS.md](AGENTS.md) for the coding and test workflow, and edit
[PROJECT_FOCUS.md](PROJECT_FOCUS.md) to set the active product goal and
prioritize ideas.

From the repository root in PowerShell, run the fast database-independent
checks while iterating:

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q tests/test_publicacao_domain.py tests/test_publicacao_service.py
```

Before delivery, run the full suite with `python -m pytest -q`. It includes
database integration tests and needs a configured `.env`, PostgreSQL with
PostGIS, and the schema from `docs/schema.sql`. GitHub Actions provisions an
isolated PostGIS database and runs this full suite on pushes and pull requests.
For UI changes, also manually check the affected flow in a browser.


## Upcoming versions

The Alpha 2.0 ideas are intentionally unprioritized. Edit
[PROJECT_FOCUS.md](PROJECT_FOCUS.md) to choose the next milestone and maintain
the product backlog.

## Version history

### Alpha 1.4.0
- ui menu overhaul

### Alpha 1.3.1
- Hotfix, updated readme & ui texts

### Alpha 1.3
- Links between pins for the same animal.
- Community confirmations and disputes for links.
- Map lines between linked pins.
- Unified related-pins list without duplicates.
- Public confirmations that an animal was already adopted or rescued, with a
  photo and description.
- Community confirmations and disputes for adoption or rescue claims.
- Derived states: pending, adopted and rescued.
- A confirmed state propagates across linked pins for the same animal.
- Development data with 15 accounts and multiple scenarios.

### Alpha 1.2
- Notifications for unread messages.
- Relative dates, such as “2 days ago”.
- Map filters by start and end date.
- Public UUID URLs for posts and messages.
- An editable public name separate from the technical username.
- Case-insensitive unique public names.
- Removed image placeholders from comments.

### Alpha 1.1
- Social features, profiles and public names.
- Comments, replies, votes and private messages.
- Editable profiles and public identity across content.

### Alpha 1.0
- Creation of sighting pins.
- Animals, species, locations and photos.
- Map with pins and basic search.
- Initial animal status.

### Before the Alpha versions
- Login and account registration.
- First web application and pin tests.
- Core domain classes.
- Initial project structure.
- Initial commit.

## Database helpers
### Create the database schema
1. Create an empty PostgreSQL database in pgAdmin, for example `anicare_bd`.
2. Make sure the PostgreSQL installation has the PostGIS extension available.
3. Open `docs/schema.sql` in the pgAdmin Query Tool.
4. Select the target database and execute the complete file.

The script creates the extensions, enum types, tables, indexes, seed roles and
species required by the application.

Run this to reset the database and create test users:

**Warning:** this truncates application data in the database selected by
`DATABASE_URL`. Only use it with a disposable development database.

- python scripts/reset_dev_database.py --password "DevAnicare2026!"


To promote a user to the “Admin” role:
```sql
UPDATE utilizadores
SET role_id = (SELECT id FROM roles WHERE nome = 'administrador')
WHERE username = 'your_username';
```
