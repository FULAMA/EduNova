import sqlite3
from uuid import UUID

from src.identity.application.interfaces.user_repository import (
    UserRepository,
)
from src.identity.domain.entities.user import User
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteUserRepository(UserRepository):

    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _ensure_login_identifier_column(connection: sqlite3.Connection) -> None:
        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(users)")
        }
        if "login_identifier" not in columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN login_identifier TEXT"
            )

    def save(
        self,
        user: User,
        connection: sqlite3.Connection | None = None,
    ) -> None:
        def _execute(conn: sqlite3.Connection) -> None:
            self._ensure_login_identifier_column(conn)
            existing = conn.execute(
                """
                SELECT id
                FROM users
                WHERE id = ?
                """,
                (str(user.id),),
            ).fetchone()

            if existing is None:
                conn.execute(
                    """
                    INSERT INTO users (
                        id,
                        email,
                        password_hash,
                        role,
                        is_active,
                        two_factor_enabled,
                        two_factor_secret,
                        login_identifier
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(user.id),
                        user.email,
                        user.password_hash,
                        user.role,
                        int(user.is_active),
                        int(user.two_factor_enabled),
                        user.two_factor_secret,
                        user.login_identifier,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE users
                    SET
                        email = ?,
                        password_hash = ?,
                        role = ?,
                        is_active = ?,
                        two_factor_enabled = ?,
                        two_factor_secret = ?,
                        login_identifier = ?
                    WHERE id = ?
                    """,
                    (
                        user.email,
                        user.password_hash,
                        user.role,
                        int(user.is_active),
                        int(user.two_factor_enabled),
                        user.two_factor_secret,
                        user.login_identifier,
                        str(user.id),
                    ),
                )

        if connection is not None:
            _execute(connection)
            return

        with self._database.connect() as conn:
            _execute(conn)

    def find_by_id(
        self,
        user_id: UUID,
        connection: sqlite3.Connection | None = None,
    ) -> User | None:
        if connection is not None:
            self._ensure_login_identifier_column(connection)
            row = connection.execute(
                """
                SELECT
                    id,
                    email,
                    password_hash,
                    role,
                    is_active,
                    two_factor_enabled,
                    two_factor_secret,
                    login_identifier
                FROM users
                WHERE id = ?
                """,
                (str(user_id),),
            ).fetchone()
        else:
            with self._database.connect() as conn:
                self._ensure_login_identifier_column(conn)
                row = conn.execute(
                    """
                    SELECT
                        id,
                        email,
                        password_hash,
                        role,
                        is_active,
                        two_factor_enabled,
                        two_factor_secret,
                        login_identifier
                    FROM users
                    WHERE id = ?
                    """,
                    (str(user_id),),
                ).fetchone()

        if row is None:
            return None

        return self._to_domain(row)

    def find_by_email(
        self,
        email: str,
        connection: sqlite3.Connection | None = None,
    ) -> User | None:
        if connection is not None:
            self._ensure_login_identifier_column(connection)
            row = connection.execute(
                """
                SELECT
                    id,
                    email,
                    password_hash,
                    role,
                    is_active,
                    two_factor_enabled,
                    two_factor_secret,
                    login_identifier
                FROM users
                WHERE email = ? AND email NOT LIKE '%@accounts.edunova.invalid'
                """,
                (email,),
            ).fetchone()
        else:
            with self._database.connect() as conn:
                self._ensure_login_identifier_column(conn)
                row = conn.execute(
                    """
                    SELECT
                        id,
                        email,
                        password_hash,
                        role,
                        is_active,
                        two_factor_enabled,
                        two_factor_secret,
                        login_identifier
                    FROM users
                    WHERE email = ? AND email NOT LIKE '%@accounts.edunova.invalid'
                    """,
                    (email,),
                ).fetchone()

        if row is None:
            return None

        return self._to_domain(row)

    def find_by_login_identifier(self, identifier: str, connection=None) -> User | None:
        if connection is None:
            with self._database.connect() as conn:
                self._ensure_login_identifier_column(conn)
                row = conn.execute(
                    """SELECT id, email, password_hash, role, is_active,
                              two_factor_enabled, two_factor_secret, login_identifier
                       FROM users WHERE login_identifier = ? COLLATE NOCASE""",
                    (identifier.strip(),),
                ).fetchone()
        else:
            self._ensure_login_identifier_column(connection)
            row = connection.execute(
                """SELECT id, email, password_hash, role, is_active,
                          two_factor_enabled, two_factor_secret, login_identifier
                   FROM users WHERE login_identifier = ? COLLATE NOCASE""",
                (identifier.strip(),),
            ).fetchone()
        return self._to_domain(row) if row is not None else None

    @staticmethod
    def _to_domain(row) -> User:
        return User(
            id=UUID(row["id"]),
            email=row["email"],
            password_hash=row["password_hash"],
            role=row["role"],
            is_active=bool(row["is_active"]),
            two_factor_enabled=bool(
                row["two_factor_enabled"]
            ),
            two_factor_secret=row["two_factor_secret"],
            login_identifier=row["login_identifier"] if "login_identifier" in row.keys() else None,
        )
