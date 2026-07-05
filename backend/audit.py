from sqlalchemy.ext.asyncio import AsyncSession
from backend.models import AuditLog

async def log_audit(
    db: AsyncSession,
    action: str,
    entity_type: str,
    entity_id: int,
    user_id: int,
    old_value: str = None,
    new_value: str = None
) -> None:
    """
    Asynchronously write an audit log entry for changes to entities.
    Does not commit the session directly so that it can be atomic with the main operation.
    """
    audit = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        user_id=user_id,
        old_value=old_value,
        new_value=new_value
    )
    db.add(audit)
    await db.flush() # Ensure entity id is saved to database session without committing transaction yet
