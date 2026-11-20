# Anicare

Every Life Deserves a Chance. Anicare is a community-driven animal rescue
platform designed to help abandoned and vulnerable animals find safety, care,
and a new home. It connects citizens, volunteers, and animal welfare
communities through geolocated sightings, shared information, and direct
communication.




## Upcoming versions

### Alpha 2.0: — Future
- application reorganization ui.
- User settings and dark mode.
- Global chat for different countries.?
- Security analisis needed!
- Report coment/post/message/pins...
- env variables for confirmation limits for pin relation and adoptions
- Lost Animals creation pin
- "bouble filter on side of map as diferent mode? lost, seen on street, pending votes, saved"
- Adopt from other owner pin " bouble adopt animal.
- change to add pin for lost or rescued dogs to adopt.
- maeby change rescue or adopt to both?

- About us
- How does this work tutorial
- Patreon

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

```powershell
python scripts/reset_dev_database.py --password "DevAnicare2026!"
```

To promote a user to the “Admin” role:

```sql
UPDATE utilizadores
SET role_id = (SELECT id FROM roles WHERE nome = 'administrador')
WHERE username = 'your_username';
```
