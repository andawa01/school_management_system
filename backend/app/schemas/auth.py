import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=200)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    is_active: bool
    roles: list[str]
    permissions: list[str]


class LoginResponse(BaseModel):
    """The result of the login step.

    With "mfa_required" or "mfa_enrollment_required" there are no auth
    cookies yet. The client continues with the challenge token.
    """

    status: Literal[
        "authenticated",
        "mfa_required",
        "mfa_enrollment_required",
    ]
    user: UserResponse | None = None
    challenge_token: str | None = None


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=1, max_length=200)


class SessionResponse(BaseModel):
    id: uuid.UUID
    created_at: datetime
    last_activity_at: datetime
    expires_at: datetime
    ip_address: str | None
    user_agent: str | None
    current: bool


class UserCreateRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=200)
    role: str = Field(min_length=1, max_length=50)


class MessageResponse(BaseModel):
    status: str
