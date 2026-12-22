import json
import os
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import get_current_user

router = APIRouter(prefix="/platform-control", tags=["Platform Control Center"])


def require_platform_owner(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    configured = os.getenv("EDUNOVA_PLATFORM_ADMIN_USER_IDS", "")
    allowed: set[UUID] = set()
    for raw in configured.split(","):
        value = raw.strip()
        if not value:
            continue
        try:
            allowed.add(UUID(value))
        except ValueError as exc:
            raise HTTPException(status_code=503, detail="Configuration des administrateurs plateforme invalide.") from exc
    if not allowed:
        raise HTTPException(status_code=503, detail="Console plateforme non configurée.")
    if not user.two_factor_enabled:
        raise HTTPException(status_code=403, detail="Authentification multifacteur obligatoire pour la console plateforme.")
    if user.id not in allowed:
        raise HTTPException(status_code=403, detail="Accès réservé aux administrateurs de la plateforme.")
    return user


class PlanCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=500)
    amount_minor: int = Field(ge=0, le=10**12)
    currency: str = Field(pattern=r"^(USD|CDF|EUR)$")
    billing_interval: str = Field(pattern=r"^(MONTHLY|YEARLY|LIFETIME)$")
    trial_days: int = Field(default=0, ge=0, le=365)


class SubscriptionAssign(BaseModel):
    tenant_id: UUID
    plan_id: UUID
    status: str = Field(default="TRIAL", pattern=r"^(TRIAL|ACTIVE)$")
    starts_at: datetime
    current_period_ends_at: datetime | None = None
    trial_ends_at: datetime | None = None


class IncidentCreate(BaseModel):
    tenant_id: UUID | None = None
    source: str = Field(pattern=r"^(API|FRONTEND|WORKER|MANUAL)$")
    severity: str = Field(pattern=r"^(LOW|MEDIUM|HIGH|CRITICAL)$")
    title: str = Field(min_length=3, max_length=200)
    fingerprint: str = Field(min_length=8, max_length=128)


class SubscriptionStatusChange(BaseModel):
    status: str = Field(pattern=r"^(TRIAL|ACTIVE|PAST_DUE|SUSPENDED|CANCELLED)$")
    reason: str = Field(min_length=3, max_length=500)

class MaintenanceCreate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(default="", max_length=1000)
    starts_at: datetime
    ends_at: datetime


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _audit(connection, actor_id: UUID, action: str, resource_type: str, resource_id: str, details: dict | None = None) -> None:
    connection.execute(
        "INSERT INTO platform_audit_log(id,actor_user_id,action,resource_type,resource_id,details_json,created_at) VALUES(?,?,?,?,?,?,?)",
        (str(uuid4()), str(actor_id), action, resource_type, resource_id,
         json.dumps(details or {}, sort_keys=True, separators=(",", ":")), _now()),
    )


@router.get("/overview")
def overview(_owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    with container._database.connect() as connection:
        tenants = connection.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
        active_tenants = connection.execute("SELECT COUNT(*) FROM tenants WHERE active=1").fetchone()[0]
        subscriptions = connection.execute("SELECT status,COUNT(*) AS total FROM platform_subscriptions GROUP BY status").fetchall()
        incidents = connection.execute("SELECT severity,COUNT(*) AS total FROM platform_incidents WHERE status IN ('OPEN','ACKNOWLEDGED') GROUP BY severity").fetchall()
        upcoming = connection.execute("SELECT COUNT(*) FROM platform_maintenance_windows WHERE status='SCHEDULED' AND starts_at>=?", (_now(),)).fetchone()[0]
    return {"tenants_total": tenants, "tenants_active": active_tenants,
            "subscriptions": {row["status"]: row["total"] for row in subscriptions},
            "open_incidents": {row["severity"]: row["total"] for row in incidents},
            "upcoming_maintenance": upcoming}


@router.get("/tenants")
def list_tenants(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
                 _owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    with container._database.connect() as connection:
        rows = connection.execute("""SELECT t.id AS tenant_uid,t.name,t.slug,t.active,
            s.id AS subscription_id,s.status AS subscription_status,p.code AS plan_code,
            s.current_period_ends_at FROM tenants t
            LEFT JOIN platform_subscriptions s ON s.tenant_id=t.id
            LEFT JOIN platform_subscription_plans p ON p.id=s.plan_id
            ORDER BY t.name LIMIT ? OFFSET ?""", (limit, offset)).fetchall()
    return {"items": [dict(row) for row in rows], "limit": limit, "offset": offset}


@router.get("/plans")
def list_plans(_owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    with container._database.connect() as connection:
        rows = connection.execute("SELECT * FROM platform_subscription_plans ORDER BY amount_minor,name").fetchall()
    return {"items": [dict(row) for row in rows]}


@router.post("/plans", status_code=status.HTTP_201_CREATED)
def create_plan(data: PlanCreate, owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    plan_id, now = uuid4(), _now()
    try:
        with container._database.connect() as connection:
            connection.execute("""INSERT INTO platform_subscription_plans
                (id,code,name,description,amount_minor,currency,billing_interval,trial_days,active,created_at)
                VALUES(?,?,?,?,?,?,?,?,1,?)""",
                (str(plan_id), data.code, data.name, data.description, data.amount_minor,
                 data.currency, data.billing_interval, data.trial_days, now))
            _audit(connection, owner.id, "PLAN_CREATED", "SUBSCRIPTION_PLAN", str(plan_id), {"code": data.code})
    except Exception as exc:
        if "UNIQUE" in str(exc):
            raise HTTPException(status_code=409, detail="Code de formule déjà utilisé.") from exc
        raise
    return {"id": str(plan_id), **data.model_dump(), "active": True, "created_at": now}


@router.post("/subscriptions", status_code=status.HTTP_201_CREATED)
def assign_subscription(data: SubscriptionAssign, owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    subscription_id, now = uuid4(), _now()
    with container._database.connect() as connection:
        if connection.execute("SELECT 1 FROM tenants WHERE id=?", (str(data.tenant_id),)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Établissement introuvable.")
        plan = connection.execute("SELECT 1 FROM platform_subscription_plans WHERE id=? AND active=1", (str(data.plan_id),)).fetchone()
        if plan is None:
            raise HTTPException(status_code=404, detail="Formule active introuvable.")
        try:
            connection.execute("""INSERT INTO platform_subscriptions
                (id,tenant_id,plan_id,status,starts_at,current_period_ends_at,trial_ends_at,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (str(subscription_id), str(data.tenant_id), str(data.plan_id), data.status,
                 data.starts_at.isoformat(), data.current_period_ends_at.isoformat() if data.current_period_ends_at else None,
                 data.trial_ends_at.isoformat() if data.trial_ends_at else None, now, now))
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise HTTPException(status_code=409, detail="Cet établissement possède déjà un abonnement.") from exc
            raise
        _audit(connection, owner.id, "SUBSCRIPTION_ASSIGNED", "SUBSCRIPTION", str(subscription_id),
               {"tenant_uid": str(data.tenant_id), "plan_id": str(data.plan_id)})
    return {"id": str(subscription_id), "tenant_id": str(data.tenant_id), "plan_id": str(data.plan_id), "status": data.status}



@router.post("/subscriptions/{subscription_id}/status")
def change_subscription_status(subscription_id: UUID, data: SubscriptionStatusChange,
                               owner: AuthenticatedUser = Depends(require_platform_owner),
                               container=Depends(get_container)):
    target = data.status
    reason = data.reason.strip()
    if len(reason) < 3 or len(reason) > 500:
        raise HTTPException(status_code=422, detail="Statut ou motif invalide.")
    transitions = {
        "TRIAL": {"ACTIVE", "CANCELLED"},
        "ACTIVE": {"PAST_DUE", "SUSPENDED", "CANCELLED"},
        "PAST_DUE": {"ACTIVE", "SUSPENDED", "CANCELLED"},
        "SUSPENDED": {"ACTIVE", "CANCELLED"},
        "CANCELLED": set(),
    }
    with container._database.connect() as connection:
        row = connection.execute("SELECT status FROM platform_subscriptions WHERE id=?", (str(subscription_id),)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Abonnement introuvable.")
        current = row["status"]
        if current not in transitions or target not in transitions[current]:
            raise HTTPException(status_code=409, detail="Transition d'abonnement interdite.")
        now = _now()
        connection.execute("UPDATE platform_subscriptions SET status=?,updated_at=? WHERE id=?", (target, now, str(subscription_id)))
        _audit(connection, owner.id, "SUBSCRIPTION_STATUS_CHANGED", "SUBSCRIPTION", str(subscription_id),
               {"from": current, "to": target, "reason": reason})
    return {"id": str(subscription_id), "status": target}

@router.get("/incidents")
def list_incidents(status_filter: str | None = Query(None, alias="status", pattern=r"^(OPEN|ACKNOWLEDGED|RESOLVED|IGNORED)$"),
                   limit: int = Query(100, ge=1, le=500), _owner: AuthenticatedUser = Depends(require_platform_owner),
                   container=Depends(get_container)):
    with container._database.connect() as connection:
        if status_filter:
            rows = connection.execute("SELECT * FROM platform_incidents WHERE status=? ORDER BY last_seen_at DESC LIMIT ?", (status_filter, limit)).fetchall()
        else:
            rows = connection.execute("SELECT * FROM platform_incidents ORDER BY last_seen_at DESC LIMIT ?", (limit,)).fetchall()
    return {"items": [dict(row) for row in rows]}


@router.post("/incidents", status_code=status.HTTP_201_CREATED)
def create_incident(data: IncidentCreate, owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    now, incident_id = _now(), uuid4()
    with container._database.connect() as connection:
        if data.tenant_id and connection.execute("SELECT 1 FROM tenants WHERE id=?", (str(data.tenant_id),)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Établissement introuvable.")
        existing = connection.execute("SELECT id FROM platform_incidents WHERE tenant_id IS ? AND fingerprint=? AND status IN ('OPEN','ACKNOWLEDGED')", (str(data.tenant_id) if data.tenant_id else None, data.fingerprint)).fetchone()
        if existing:
            connection.execute("UPDATE platform_incidents SET occurrence_count=occurrence_count+1,last_seen_at=? WHERE id=?", (now, existing["id"]))
            incident_id = UUID(existing["id"])
            _audit(connection, owner.id, "INCIDENT_RECORDED", "INCIDENT", str(incident_id), {"deduplicated": True})
            return {"id": str(incident_id), "deduplicated": True}
        connection.execute("""INSERT INTO platform_incidents
            (id,tenant_id,source,severity,title,fingerprint,status,occurrence_count,first_seen_at,last_seen_at)
            VALUES(?,?,?,?,?,?,'OPEN',1,?,?)""",
            (str(incident_id), str(data.tenant_id) if data.tenant_id else None, data.source,
             data.severity, data.title, data.fingerprint, now, now))
        _audit(connection, owner.id, "INCIDENT_CREATED", "INCIDENT", str(incident_id), {"severity": data.severity})
    return {"id": str(incident_id), "deduplicated": False}


@router.post("/incidents/{incident_id}/resolve")
def resolve_incident(incident_id: UUID, owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    now = _now()
    with container._database.connect() as connection:
        cursor = connection.execute("UPDATE platform_incidents SET status='RESOLVED',resolved_at=? WHERE id=? AND status IN ('OPEN','ACKNOWLEDGED')", (now, str(incident_id)))
        if cursor.rowcount != 1:
            raise HTTPException(status_code=404, detail="Incident actif introuvable.")
        _audit(connection, owner.id, "INCIDENT_RESOLVED", "INCIDENT", str(incident_id))
    return {"id": str(incident_id), "status": "RESOLVED"}


@router.get("/maintenance")
def list_maintenance(_owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    with container._database.connect() as connection:
        rows = connection.execute("SELECT * FROM platform_maintenance_windows ORDER BY starts_at DESC LIMIT 100").fetchall()
    return {"items": [dict(row) for row in rows]}


@router.post("/maintenance", status_code=status.HTTP_201_CREATED)
def create_maintenance(data: MaintenanceCreate, owner: AuthenticatedUser = Depends(require_platform_owner), container=Depends(get_container)):
    if data.starts_at.tzinfo is None or data.ends_at.tzinfo is None:
        raise HTTPException(status_code=422, detail="Les dates doivent inclure un fuseau horaire.")
    if data.ends_at <= data.starts_at:
        raise HTTPException(status_code=422, detail="La fin doit être postérieure au début.")
    item_id, now = uuid4(), _now()
    with container._database.connect() as connection:
        connection.execute("""INSERT INTO platform_maintenance_windows
            (id,title,description,starts_at,ends_at,status,created_by,created_at)
            VALUES(?,?,?,?,?,'SCHEDULED',?,?)""",
            (str(item_id), data.title, data.description, data.starts_at.isoformat(), data.ends_at.isoformat(), str(owner.id), now))
        _audit(connection, owner.id, "MAINTENANCE_SCHEDULED", "MAINTENANCE", str(item_id))
    return {"id": str(item_id), "status": "SCHEDULED"}







class IntegrationEventReplayInput(BaseModel):
    reason: str = Field(min_length=8, max_length=500)


@router.get("/integration-events/overview")
def integration_event_overview(
    _owner: AuthenticatedUser = Depends(require_platform_owner),
    container=Depends(get_container),
):
    with container._database.connect() as connection:
        counts = connection.execute(
            "SELECT status, COUNT(*) AS total FROM integration_outbox GROUP BY status"
        ).fetchall()
        oldest_pending = connection.execute(
            "SELECT MIN(created_at) FROM integration_outbox WHERE status IN ('PENDING','RETRY')"
        ).fetchone()[0]
        oldest_unconsumed = connection.execute(
            """SELECT MIN(created_at) FROM integration_outbox
               WHERE status IN ('NO_CONSUMER','UNKNOWN_TYPE')"""
        ).fetchone()[0]
        oldest_dead = connection.execute(
            "SELECT MIN(created_at) FROM integration_outbox WHERE status='DEAD'"
        ).fetchone()[0]
        attempts = connection.execute(
            "SELECT COALESCE(SUM(attempt_count), 0) FROM integration_outbox"
        ).fetchone()[0]
    return {
        "counts": {row["status"]: row["total"] for row in counts},
        "oldest_pending_at": oldest_pending,
        "oldest_unconsumed_at": oldest_unconsumed,
        "oldest_dead_at": oldest_dead,
        "total_attempts": attempts,
    }


@router.get("/integration-events")
def list_integration_events(
    status_filter: str | None = Query(
        None, alias="status",
        pattern=r"^(PENDING|PROCESSING|RETRY|NO_CONSUMER|UNKNOWN_TYPE|DELIVERED|DEAD)$",
    ),
    tenant_uid: UUID | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _owner: AuthenticatedUser = Depends(require_platform_owner),
    container=Depends(get_container),
):
    conditions: list[str] = []
    parameters: list[object] = []
    if status_filter is not None:
        conditions.append("status = ?")
        parameters.append(status_filter)
    if tenant_uid is not None:
        conditions.append("tenant_id = ?")
        parameters.append(str(tenant_uid))
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    parameters.extend((limit, offset))
    with container._database.connect() as connection:
        rows = connection.execute(
            f"""
            SELECT event_id, tenant_id AS tenant_uid, event_type,
                   schema_version, aggregate_type, aggregate_id, status,
                   correlation_id, causation_id, actor_id,
                   attempt_count, available_at, delivered_at, last_error,
                   created_at
            FROM integration_outbox
            {where}
            ORDER BY created_at DESC, event_id DESC
            LIMIT ? OFFSET ?
            """,
            parameters,
        ).fetchall()
        total = connection.execute(
            f"SELECT COUNT(*) FROM integration_outbox {where}",
            parameters[:-2],
        ).fetchone()[0]
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/integration-events/{event_id}/retry")
def retry_dead_integration_event(
    event_id: UUID,
    data: IntegrationEventReplayInput,
    owner: AuthenticatedUser = Depends(require_platform_owner),
    container=Depends(get_container),
):
    reason = data.reason.strip()
    if len(reason) < 8:
        raise HTTPException(status_code=422, detail="Le motif de reprise doit contenir au moins 8 caractères.")
    now = _now()
    with container._database.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            """
            SELECT tenant_id, event_type, attempt_count, status
            FROM integration_outbox
            WHERE event_id = ?
            """,
            (str(event_id),),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Événement d'interopérabilité introuvable.")
        if row["status"] != "DEAD":
            raise HTTPException(
                status_code=409,
                detail="Seuls les événements en DEAD LETTER peuvent être relancés.",
            )
        previous_attempts = int(row["attempt_count"])
        updated = connection.execute(
            """
            UPDATE integration_outbox
            SET status='PENDING', attempt_count=0, available_at=?,
                delivered_at=NULL, last_error=NULL
            WHERE event_id=? AND status='DEAD'
            """,
            (now, str(event_id)),
        )
        if updated.rowcount != 1:
            raise HTTPException(status_code=409, detail="L'événement a changé d'état. Rechargez la liste.")
        _audit(
            connection,
            owner.id,
            "INTEGRATION_EVENT_REPLAY_REQUESTED",
            "INTEGRATION_EVENT",
            str(event_id),
            {
                "tenant_uid": str(row["tenant_id"]),
                "event_type": row["event_type"],
                "previous_attempts": previous_attempts,
                "reason": reason,
            },
        )
    return {
        "event_id": str(event_id),
        "tenant_uid": row["tenant_id"],
        "status": "PENDING",
        "previous_attempts": previous_attempts,
        "reason": reason,
    }
