"""SQLite FTS5 index over job title/description (PostgreSQL uses icontains/SearchVector at query time)."""
from django.db import migrations

FORWARD = [
    "CREATE VIRTUAL TABLE IF NOT EXISTS job_fts USING fts5(title, description, content='jobs_job', "
    "content_rowid='id', tokenize='unicode61 remove_diacritics 2 tokenchars ''+#.''')",
    "CREATE TRIGGER IF NOT EXISTS job_fts_ai AFTER INSERT ON jobs_job BEGIN "
    "INSERT INTO job_fts(rowid, title, description) VALUES (new.id, new.title, new.description); END",
    "CREATE TRIGGER IF NOT EXISTS job_fts_ad AFTER DELETE ON jobs_job BEGIN "
    "INSERT INTO job_fts(job_fts, rowid, title, description) VALUES('delete', old.id, old.title, old.description); END",
    "CREATE TRIGGER IF NOT EXISTS job_fts_au AFTER UPDATE OF title, description ON jobs_job BEGIN "
    "INSERT INTO job_fts(job_fts, rowid, title, description) VALUES('delete', old.id, old.title, old.description); "
    "INSERT INTO job_fts(rowid, title, description) VALUES (new.id, new.title, new.description); END",
    "INSERT INTO job_fts(job_fts) VALUES('rebuild')",
]
BACKWARD = ["DROP TRIGGER IF EXISTS job_fts_ai", "DROP TRIGGER IF EXISTS job_fts_ad",
            "DROP TRIGGER IF EXISTS job_fts_au", "DROP TABLE IF EXISTS job_fts"]


def forward(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    with schema_editor.connection.cursor() as c:
        for sql in FORWARD:
            c.execute(sql)


def backward(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    with schema_editor.connection.cursor() as c:
        for sql in BACKWARD:
            c.execute(sql)


class Migration(migrations.Migration):
    dependencies = [("jobs", "0002_initial")]
    operations = [migrations.RunPython(forward, backward)]
