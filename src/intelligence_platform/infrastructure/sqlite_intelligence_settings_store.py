from datetime import datetime, timezone
from uuid import uuid4

from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteIntelligenceSettingsStore:
    """Tenant-scoped consent for external AI processing."""

    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def external_ai_consent(self, tenant_uid: str) -> bool:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT external_ai_consent FROM intelligence_tenant_settings WHERE tenant_uid = ?",
                (tenant_uid,),
            ).fetchone()
        return bool(row["external_ai_consent"]) if row else False

    def set_external_ai_consent(
        self, *, tenant_uid: str, actor_id: str, enabled: bool, correlation_id: str
    ) -> dict[str, object]:
        now = datetime.now(timezone.utc).isoformat()
        with self._database.connect() as connection:
            connection.execute(
                """INSERT INTO intelligence_tenant_settings
                   (tenant_uid, external_ai_consent, consent_updated_by, consent_updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(tenant_uid) DO UPDATE SET
                     external_ai_consent=excluded.external_ai_consent,
                     consent_updated_by=excluded.consent_updated_by,
                     consent_updated_at=excluded.consent_updated_at""",
                (tenant_uid, int(enabled), actor_id, now),
            )
            connection.execute(
                """INSERT INTO intelligence_audit_events
                   (id, tenant_uid, actor_id, action, resource_id, correlation_id, outcome, occurred_at)
                   VALUES (?, ?, ?, 'external_ai.consent.update', 'tenant-setting', ?, ?, ?)""",
                (str(uuid4()), tenant_uid, actor_id, correlation_id,
                 "ENABLED" if enabled else "DISABLED", now),
            )
        return {
            "tenant_uid": tenant_uid,
            "external_ai_consent": enabled,
            "updated_by": actor_id,
            "updated_at": now,
        }
