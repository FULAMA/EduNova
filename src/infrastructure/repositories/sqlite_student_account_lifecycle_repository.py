from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.identity.application.interfaces.student_account_lifecycle_repository import StudentAccountLifecycleRepository
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteStudentAccountLifecycleRepository(StudentAccountLifecycleRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def issue(self, tenant_id: UUID, student_id: UUID, admin_id: UUID, token_hash: str, expires_at: datetime) -> None:
        with self._database.connect() as conn:
            student = conn.execute("SELECT 1 FROM students WHERE tenant_id=? AND id=? AND active=1", (str(tenant_id), str(student_id))).fetchone()
            if student is None:
                raise LookupError("Élève introuvable ou inactif.")
            linked = conn.execute("SELECT 1 FROM student_user_links WHERE tenant_id=? AND student_id=?", (str(tenant_id), str(student_id))).fetchone()
            if linked is not None:
                raise ValueError("Un compte élève est déjà activé.")
            membership = conn.execute("SELECT role, active FROM memberships WHERE tenant_id=? AND user_id=?", (str(tenant_id), str(admin_id))).fetchone()
            if membership is None or not membership["active"] or membership["role"] != "ADMIN":
                raise PermissionError("Seul un ADMIN actif peut inviter un élève.")
            now = datetime.now(timezone.utc).isoformat()
            conn.execute("UPDATE student_account_invitations SET revoked_at=? WHERE tenant_id=? AND student_id=? AND claimed_at IS NULL AND revoked_at IS NULL", (now, str(tenant_id), str(student_id)))
            conn.execute("INSERT INTO student_account_invitations(id,tenant_id,student_id,token_hash,expires_at,created_at,created_by) VALUES(?,?,?,?,?,?,?)", (str(uuid4()), str(tenant_id), str(student_id), token_hash, expires_at.isoformat(), now, str(admin_id)))

    def status(self, tenant_id: UUID, student_id: UUID) -> dict | None:
        with self._database.connect() as conn:
            row = conn.execute("""SELECT i.expires_at, i.revoked_at, i.claimed_at, i.login_identifier,
                l.user_id FROM student_user_links l LEFT JOIN student_account_invitations i
                ON i.tenant_id=l.tenant_id AND i.student_id=l.student_id AND i.claimed_at IS NOT NULL
                WHERE l.tenant_id=? AND l.student_id=?""", (str(tenant_id), str(student_id))).fetchone()
            if row and row["user_id"]:
                user = conn.execute("SELECT login_identifier FROM users WHERE id=?", (row["user_id"],)).fetchone()
                return {"status": "ACTIVE", "login_identifier": user["login_identifier"] if user else None, "expires_at": None}
            row = conn.execute("SELECT expires_at, revoked_at, claimed_at FROM student_account_invitations WHERE tenant_id=? AND student_id=? ORDER BY created_at DESC LIMIT 1", (str(tenant_id), str(student_id))).fetchone()
            if row is None:
                return {"status": "NONE", "login_identifier": None, "expires_at": None}
            expired = datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc)
            state = "REVOKED" if row["revoked_at"] else "EXPIRED" if expired else "PENDING"
            return {"status": state, "login_identifier": None, "expires_at": row["expires_at"]}

    def revoke(self, tenant_id: UUID, student_id: UUID, revoked_at: datetime) -> bool:
        with self._database.connect() as conn:
            cur = conn.execute("UPDATE student_account_invitations SET revoked_at=? WHERE tenant_id=? AND student_id=? AND claimed_at IS NULL AND revoked_at IS NULL", (revoked_at.isoformat(), str(tenant_id), str(student_id)))
            return cur.rowcount > 0

    def ensure_valid(self, token_hash: str, now: datetime) -> None:
        with self._database.connect() as conn:
            invite = conn.execute("SELECT expires_at, revoked_at, claimed_at FROM student_account_invitations WHERE token_hash=?", (token_hash,)).fetchone()
            if invite is None or invite["revoked_at"] or invite["claimed_at"] or invite["expires_at"] <= now.isoformat():
                raise ValueError("Invitation invalide ou expirée.")

    def activate(self, token_hash: str, password_hash: str, now: datetime) -> str:
        conn = self._database.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            invite = conn.execute("SELECT * FROM student_account_invitations WHERE token_hash=?", (token_hash,)).fetchone()
            if invite is None or invite["revoked_at"] or invite["claimed_at"] or invite["expires_at"] <= now.isoformat():
                raise ValueError("Invitation invalide ou expirée.")
            student_id = UUID(invite["student_id"])
            tenant_id = UUID(invite["tenant_id"])
            user_id = uuid4()
            identifier = f"EN-{uuid4().hex[:16].upper()}"
            alias = f"student-{user_id.hex}@accounts.edunova.invalid"
            conn.execute("INSERT INTO users(id,email,password_hash,role,is_active,two_factor_enabled,two_factor_secret,login_identifier) VALUES(?,?,?,'STUDENT',1,0,NULL,?)", (str(user_id), alias, password_hash, identifier))
            conn.execute("INSERT INTO memberships(id,user_id,tenant_id,role,active) VALUES(?,?,?,'STUDENT',1)", (str(uuid4()), str(user_id), str(tenant_id)))
            conn.execute("INSERT INTO student_user_links(tenant_id,user_id,student_id,created_by,created_at) VALUES(?,?,?,?,?)", (str(tenant_id), str(user_id), str(student_id), invite["created_by"], now.isoformat()))
            conn.execute("UPDATE student_account_invitations SET claimed_at=?,login_identifier=? WHERE id=?", (now.isoformat(), identifier, invite["id"]))
            conn.commit()
            return identifier
        except Exception:
            conn.rollback()
            raise
        finally:
            if self._database._database_path != ":memory:":
                conn.close()
