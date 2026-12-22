# DataInsight+ — Database administrator maintenance

The database administrator is **not a login**. It is a set of backup, restore
and cleanup scripts for the SQLite metadata database (`instance/datainsight.db`)
and the uploaded/table files under `instance/uploads` and `instance/data`.

## 1. Backup

```bash
# Stop or quiesce the app, then copy the SQLite file
cp instance/datainsight.db /backups/datainsight-$(date +%F).db

# Or a consistent SQL dump
sqlite3 instance/datainsight.db .dump > /backups/datainsight-$(date +%F).sql
```

SQLite backs up safely as a single file while no write transaction is active.

## 2. Restore

```bash
cp /backups/datainsight-YYYY-MM-DD.db instance/datainsight.db
# Restart the app; uploaded file paths stored in the DB must still exist
```

## 3. Cleanup

Remove orphaned uploads (files on disk with no DB row) and old table versions
beyond a retention window:

```python
# cleanup.py  (run as a scheduled job, emergencies only)
import os
from datainsight import create_app, db
from datainsight.models import Upload, TableVersion

app = create_app()
with app.app_context():
    # orphaned upload files
    for u in Upload.query.all():
        if not os.path.exists(u.stored_path):
            print(f"orphaned upload file: {u.stored_path}")
    # keep only the latest N table versions per upload
    ...
```

Never delete version 0 (raw) of an upload — cleaning runs create new versions
for undo, and raw data is never overwritten.

## 4. Schedule

- Daily: backup `instance/datainsight.db` and `instance/uploads`.
- Weekly: cleanup orphaned files; rotate backups (keep 30 days).
- On demand: restore from the most recent backup before the incident.
