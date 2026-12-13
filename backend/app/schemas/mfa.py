from pydantic import BaseModel, Field


class MfaChallengeRequest(BaseModel):
    """A request that may carry an MFA challenge token."""

    challenge_token: str | None = Field(default=None, max_length=1000)
    # Only needed to replace a method that is already enabled.
    password: str | None = Field(default=None, max_length=200)


class MfaStartResponse(BaseModel):
    secret: str
    otpauth_uri: str


class MfaConfirmRequest(BaseModel):
    code: str = Field(min_length=6, max_length=20)
    challenge_token: str | None = Field(default=None, max_length=1000)


class MfaConfirmResponse(BaseModel):
    status: str
    recovery_codes: list[str]


class MfaVerifyRequest(BaseModel):
    challenge_token: str = Field(min_length=10, max_length=1000)
    code: str = Field(min_length=6, max_length=20)


class MfaStatusResponse(BaseModel):
    enabled: bool


class MfaDisableRequest(BaseModel):
    password: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=6, max_length=40)
