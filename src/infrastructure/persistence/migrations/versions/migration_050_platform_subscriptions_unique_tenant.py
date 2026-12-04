from sqlite3 import Connection


version = "050"


def upgrade(connection: Connection) -> None:
    """Un tenant possede au plus un abonnement plateforme.

    Avant cette migration, plusieurs lignes pouvaient coexister pour un meme
    tenant : le repository contournait avec ORDER BY created_at DESC LIMIT 1.
    """
    table_names = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    if "platform_subscriptions" not in table_names:
        return

    connection.execute(
        """
        DELETE FROM platform_subscriptions
        WHERE id NOT IN (
            SELECT id FROM (
                SELECT id, ROW_NUMBER() OVER (
                    PARTITION BY tenant_id ORDER BY created_at DESC, id DESC
                ) AS rn
                FROM platform_subscriptions
            )
            WHERE rn = 1
        )
        """
    )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_platform_subs_tenant "
        "ON platform_subscriptions(tenant_id)"
    )
