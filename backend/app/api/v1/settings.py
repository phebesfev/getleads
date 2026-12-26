from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.crypto import encrypt_secret
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.settings import UserSettings
from app.models.user import User
from app.schemas.settings import UserSettingsRead, UserSettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


def _to_read(row: UserSettings) -> UserSettingsRead:
    return UserSettingsRead(
        interface_language=row.interface_language,
        follow_up_days=row.follow_up_days,
        max_follow_ups=row.max_follow_ups,
        sender_name=row.sender_name,
        sender_email=row.sender_email,
        smtp_host=row.smtp_host,
        smtp_port=row.smtp_port,
        smtp_username=row.smtp_username,
        has_smtp_password=bool(row.smtp_password_encrypted),
        smtp_use_tls=row.smtp_use_tls,
    )


@router.get("", response_model=UserSettingsRead)
def get_settings_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserSettingsRead:
    row = db.get(UserSettings, current_user.id)
    if row is None:
        row = UserSettings(user_id=current_user.id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return _to_read(row)


@router.put("", response_model=UserSettingsRead)
def update_settings_endpoint(
    body: UserSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserSettingsRead:
    row = db.get(UserSettings, current_user.id)
    if row is None:
        row = UserSettings(user_id=current_user.id)
        db.add(row)

    updates = body.model_dump(exclude_unset=True)
    password = updates.pop("smtp_password", None)
    for field, value in updates.items():
        setattr(row, field, value)
    if password is not None:
        row.smtp_password_encrypted = encrypt_secret(password)

    db.commit()
    db.refresh(row)
    return _to_read(row)