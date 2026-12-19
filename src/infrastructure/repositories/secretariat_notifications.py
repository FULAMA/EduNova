from uuid import uuid4


def enqueue_secretariat_notification(
    connection, tenant_id, recipient_user_id, request_id,
    event_key: str, title: str, body: str, created_at: str,
) -> None:
    connection.execute(
        """INSERT OR IGNORE INTO secretariat_notifications
           (id,tenant_id,recipient_user_id,request_id,event_key,title,body,created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (str(uuid4()), str(tenant_id), str(recipient_user_id), str(request_id),
         event_key, title, body, created_at),
    )
