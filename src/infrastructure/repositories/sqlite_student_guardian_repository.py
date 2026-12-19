import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.identity.application.interfaces.student_guardian_repository import StudentGuardianRepository
from src.identity.domain.entities.student_guardian import GuardianRelationshipType, StudentGuardian
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteStudentGuardianRepository(StudentGuardianRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def list_by_student(self, tenant_id: UUID, student_id: UUID) -> tuple[StudentGuardian, ...]:
        with self._database.connect() as connection:
            student = connection.execute(
                "SELECT 1 FROM students WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(student_id)),
            ).fetchone()
            if student is None:
                raise LookupError("Élève introuvable dans cet établissement.")
            rows = connection.execute("""
                SELECT rel.id AS relationship_id, guardian.id AS guardian_id, rel.student_id,
                       guardian.full_name, guardian.phone, guardian.email, rel.relationship_type,
                       rel.is_emergency_contact, rel.can_pick_up, rel.effective_from,
                       rel.effective_until, rel.status
                FROM student_guardian_relationships rel
                JOIN student_guardians guardian ON guardian.id = rel.guardian_id
                WHERE rel.tenant_id = ? AND rel.student_id = ?
                ORDER BY CASE WHEN rel.status = 'ACTIVE' THEN 0 ELSE 1 END,
                         rel.is_emergency_contact DESC, guardian.full_name COLLATE NOCASE
            """, (str(tenant_id), str(student_id))).fetchall()
        return tuple(self._map(row) for row in rows)

    def create_link(
        self, tenant_id: UUID, student_id: UUID, full_name: str, phone: str | None,
        email: str | None, relationship_type: str, is_emergency_contact: bool,
        can_pick_up: bool, actor_id: UUID, guardian_id: UUID | None = None,
    ) -> StudentGuardian:
        clean_name = " ".join((full_name or "").split())
        clean_phone = phone.strip() if phone and phone.strip() else None
        clean_email = email.strip().lower() if email and email.strip() else None
        if guardian_id is None and len(clean_name) < 2:
            raise ValueError("Le nom du responsable doit contenir au moins 2 caractères.")
        if guardian_id is None and not clean_phone and not clean_email:
            raise ValueError("Un numéro de téléphone ou une adresse e-mail est obligatoire.")
        try:
            relation = GuardianRelationshipType(relationship_type.strip().upper())
        except ValueError as exc:
            raise ValueError("Type de relation invalide.") from exc

        now = datetime.now(timezone.utc).isoformat()
        reuse_existing = guardian_id is not None
        guardian_id = guardian_id or uuid4()
        relationship_id = uuid4()
        with self._database.connect() as connection:
            student = connection.execute(
                "SELECT 1 FROM students WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(student_id)),
            ).fetchone()
            if student is None:
                raise LookupError("Élève introuvable dans cet établissement.")
            if guardian_id is None:
                raise LookupError("Responsable introuvable dans cet établissement.")
            existing = connection.execute(
                "SELECT full_name, phone, email FROM student_guardians WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(guardian_id)),
            ).fetchone()
            if existing is None:
                if reuse_existing:
                    raise LookupError("Responsable introuvable dans cet établissement.")
                connection.execute("""
                    INSERT INTO student_guardians
                        (id, tenant_id, full_name, phone, email, created_by, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (str(guardian_id), str(tenant_id), clean_name, clean_phone, clean_email,
                      str(actor_id), now, now))
            else:
                clean_name, clean_phone, clean_email = (
                    existing["full_name"], existing["phone"], existing["email"]
                )
            connection.execute("""
                INSERT INTO student_guardian_relationships
                    (id, tenant_id, student_id, guardian_id, relationship_type,
                     is_emergency_contact, can_pick_up, effective_from, status, created_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
            """, (str(relationship_id), str(tenant_id), str(student_id), str(guardian_id),
                  relation.value, int(is_emergency_contact), int(can_pick_up), now, str(actor_id), now))
            self._audit(connection, tenant_id, student_id, guardian_id, relationship_id,
                         actor_id, "LINK_CREATED", None,
                         {"full_name": clean_name, "phone": clean_phone, "email": clean_email,
                          "relationship_type": relation.value, "is_emergency_contact": is_emergency_contact,
                          "can_pick_up": can_pick_up}, now)
        return StudentGuardian(relationship_id, guardian_id, student_id, clean_name, clean_phone,
                               clean_email, relation, is_emergency_contact, can_pick_up,
                               datetime.fromisoformat(now), None, "ACTIVE")

    def update_contact(
        self, tenant_id: UUID, student_id: UUID, relationship_id: UUID,
        full_name: str, phone: str | None, email: str | None, actor_id: UUID,
    ) -> StudentGuardian:
        clean_name = " ".join(full_name.split())
        clean_phone = phone.strip() if phone and phone.strip() else None
        clean_email = email.strip().lower() if email and email.strip() else None
        if len(clean_name) < 2:
            raise ValueError("Le nom du responsable doit contenir au moins 2 caractères.")
        if not clean_phone and not clean_email:
            raise ValueError("Un numéro de téléphone ou une adresse e-mail est obligatoire.")
        now = datetime.now(timezone.utc).isoformat()
        with self._database.connect() as connection:
            row = connection.execute("""
                SELECT rel.guardian_id, guardian.full_name, guardian.phone, guardian.email
                FROM student_guardian_relationships rel
                JOIN student_guardians guardian ON guardian.id = rel.guardian_id
                WHERE rel.tenant_id = ? AND rel.student_id = ? AND rel.id = ? AND rel.status = 'ACTIVE'
            """, (str(tenant_id), str(student_id), str(relationship_id))).fetchone()
            if row is None:
                raise LookupError("Responsable introuvable ou relation clôturée.")
            before = {"full_name": row["full_name"], "phone": row["phone"], "email": row["email"]}
            connection.execute("""
                UPDATE student_guardians SET full_name = ?, phone = ?, email = ?, updated_at = ?
                WHERE id = ? AND tenant_id = ?
            """, (clean_name, clean_phone, clean_email, now, row["guardian_id"], str(tenant_id)))
            after = {"full_name": clean_name, "phone": clean_phone, "email": clean_email}
            affected_links = connection.execute("""
                SELECT student_id, id FROM student_guardian_relationships
                WHERE tenant_id = ? AND guardian_id = ?
            """, (str(tenant_id), row["guardian_id"])).fetchall()
            for affected in affected_links:
                self._audit(
                    connection, tenant_id, UUID(affected["student_id"]), UUID(row["guardian_id"]),
                    UUID(affected["id"]), actor_id, "CONTACT_UPDATED", before, after, now,
                )
        item = next((x for x in self.list_by_student(tenant_id, student_id)
                     if x.relationship_id == relationship_id), None)
        if item is None:
            raise LookupError("Responsable introuvable.")
        return item

    def end_link(self, tenant_id: UUID, student_id: UUID, relationship_id: UUID, actor_id: UUID) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._database.connect() as connection:
            row = connection.execute("""
                SELECT guardian_id, relationship_type, status FROM student_guardian_relationships
                WHERE tenant_id = ? AND student_id = ? AND id = ?
            """, (str(tenant_id), str(student_id), str(relationship_id))).fetchone()
            if row is None:
                raise LookupError("Responsable introuvable.")
            if row["status"] == "ENDED":
                raise ValueError("Cette relation est déjà clôturée.")
            connection.execute("""
                UPDATE student_guardian_relationships
                SET status = 'ENDED', effective_until = ?, ended_by = ?, ended_at = ?
                WHERE id = ? AND tenant_id = ?
            """, (now, str(actor_id), now, str(relationship_id), str(tenant_id)))
            connection.execute(
                """
                UPDATE guardian_account_invitations
                SET status = 'REVOKED', revoked_at = ?
                WHERE tenant_id = ? AND relationship_id = ? AND status = 'PENDING'
                """,
                (now, str(tenant_id), str(relationship_id)),
            )
            connection.execute(
                """
                UPDATE parent_student_links
                SET status = 'REVOKED'
                WHERE tenant_id = ? AND student_id = ?
                  AND guardian_relationship_id = ? AND status = 'ACTIVE'
                """,
                (str(tenant_id), str(student_id), str(relationship_id)),
            )
            self._audit(connection, tenant_id, student_id, UUID(row["guardian_id"]),
                         relationship_id, actor_id, "LINK_ENDED",
                         {"status": "ACTIVE", "relationship_type": row["relationship_type"]},
                         {"status": "ENDED", "parent_portal_links_revoked": True}, now)

    @staticmethod
    def _audit(connection, tenant_id, student_id, guardian_id, relationship_id,
               actor_id, action, before, after, now):
        connection.execute("""
            INSERT INTO student_guardian_audit
                (id, tenant_id, student_id, guardian_id, relationship_id, actor_user_id,
                 action, before_state, after_state, occurred_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (str(uuid4()), str(tenant_id), str(student_id), str(guardian_id),
              str(relationship_id), str(actor_id), action,
              json.dumps(before, ensure_ascii=False) if before is not None else None,
              json.dumps(after, ensure_ascii=False), now))

    @staticmethod
    def _map(row) -> StudentGuardian:
        return StudentGuardian(
            relationship_id=UUID(row["relationship_id"]), guardian_id=UUID(row["guardian_id"]),
            student_id=UUID(row["student_id"]), full_name=row["full_name"], phone=row["phone"],
            email=row["email"], relationship_type=GuardianRelationshipType(row["relationship_type"]),
            is_emergency_contact=bool(row["is_emergency_contact"]), can_pick_up=bool(row["can_pick_up"]),
            effective_from=datetime.fromisoformat(row["effective_from"]),
            effective_until=datetime.fromisoformat(row["effective_until"]) if row["effective_until"] else None,
            status=row["status"],
        )
