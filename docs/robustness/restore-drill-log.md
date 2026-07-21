# MongoDB Restore Drill Log

## Purpose
Track DR drills that verify mongodump → mongorestore → collection count integrity.

## Checklist

- [ ] Run `scripts/backup_mongo.sh` → produces archive.gz + sha256
- [ ] Run `scripts/restore_scratch_drill.sh <backup_dir>` → restores into `onetouch_audit_scratch` (NOT production)
- [ ] Verify collection count matches expected (at least 10+ collections)
- [ ] Confirm production DB `onetouch_audit` remains untouched
- [ ] Document any issues or verification steps below

---

## Drill History

### Loop 29 — Initial scratch restore drill setup
**Date:** 2026-07-21  
**Status:** Script created, ready for manual drill  
**Notes:** 
- Created `scripts/backup_mongo_cron.sh` (scheduled backups, 7-day retention)
- Created `scripts/restore_scratch_drill.sh` (scratch DB restore drill)
- Uses `--nsFrom`/`--nsTo` to restore into `onetouch_audit_scratch` (safe for production)

---

## Future drill protocol

Run monthly (or before major releases):
```bash
# 1. Create scheduled backup
./scripts/backup_mongo_cron.sh

# 2. Drill restore from latest
LATEST=$(ls -1t backups/scheduled/mongodump-* | head -n 1)
./scripts/restore_scratch_drill.sh "$LATEST"

# 3. Verify collections
mongosh onetouch_audit_scratch --eval "db.getCollectionNames()"

# 4. Check this log item
```
