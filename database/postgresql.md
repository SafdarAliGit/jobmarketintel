# Optional PostgreSQL

SQLite is the default. To use PostgreSQL:

1. Create a database and user (`CREATE DATABASE jmi; CREATE USER jmi WITH PASSWORD '...'; GRANT ALL ON DATABASE jmi TO jmi;`
   and `ALTER DATABASE jmi OWNER TO jmi;`).
2. Install the `postgres` extra in the app's virtual environment (included in the full offline installer wheelhouse).
3. Control Board → Settings → Database: choose PostgreSQL, enter host/port/name/user/password, press **Test & Apply**.
   The password is stored encrypted in `config.toml`. Migrations run automatically.
4. To move existing data: Control Board → Backup → "Export data (JSON)", switch engine, then "Import data (JSON)".

Backups for PostgreSQL use `pg_dump` (must be on PATH). A LAN PostgreSQL host is added to the
NetGuard allow-list automatically; nothing else is permitted while offline.
