from sqlite3 import Connection

version = "060"


def upgrade(connection: Connection) -> None:
    connection.execute("ALTER TABLE academic_deliberations ADD COLUMN grading_scale REAL NOT NULL DEFAULT 20")
    connection.execute("ALTER TABLE academic_deliberations ADD COLUMN policy_profile_id TEXT")
    connection.execute("ALTER TABLE academic_deliberations ADD COLUMN policy_version INTEGER")
    connection.execute("ALTER TABLE academic_deliberations ADD COLUMN policy_snapshot_json TEXT CHECK (policy_snapshot_json IS NULL OR json_valid(policy_snapshot_json))")
    connection.execute("""
        CREATE TRIGGER trg_deliberation_policy_reference_insert
        BEFORE INSERT ON academic_deliberations
        WHEN NEW.policy_profile_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM academic_policy_profiles policy
            WHERE policy.tenant_id = NEW.tenant_id
              AND policy.id = NEW.policy_profile_id
              AND policy.version = NEW.policy_version
        )
        BEGIN SELECT RAISE(ABORT, 'deliberation policy must belong to the same tenant and version'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_deliberation_policy_snapshot_immutable
        BEFORE UPDATE OF grading_scale, policy_profile_id, policy_version, policy_snapshot_json
        ON academic_deliberations
        WHEN OLD.grading_scale IS NOT NEW.grading_scale
          OR OLD.policy_profile_id IS NOT NEW.policy_profile_id
          OR OLD.policy_version IS NOT NEW.policy_version
          OR OLD.policy_snapshot_json IS NOT NEW.policy_snapshot_json
        BEGIN SELECT RAISE(ABORT, 'deliberation policy snapshot is immutable'); END
    """)
