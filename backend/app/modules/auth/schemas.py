import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints

from app.modules.workspaces.schemas import WorkspaceOut

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class RegisterIn(BaseModel):
    name: Name
    email: EmailStr
    password: NewPassword


class LoginIn(BaseModel):
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    has_password: bool = True
    needs_terms: bool = False  # termos/política mudaram desde o último aceite
    notify_email: bool = True  # lembretes por e-mail


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserOut


class MeOut(BaseModel):
    user: UserOut
    workspaces: list[WorkspaceOut]


class ChangePasswordIn(BaseModel):
    # Opcional só para quem entrou com o Google e ainda não tem senha.
    current_password: Annotated[str, StringConstraints(max_length=128)] | None = None
    new_password: NewPassword


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: Annotated[str, StringConstraints(min_length=20, max_length=200)]
    new_password: NewPassword


class ProvidersOut(BaseModel):
    google: bool
    password_reset_email: bool
    app_url: str  # endereço que o servidor usa nos links de e-mail e no retorno do Google


class ProfileIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None
    notify_email: bool | None = None


class DeleteAccountIn(BaseModel):
    password: str | None = None  # quem tem senha confirma com ela
    confirm_email: str | None = None  # quem só usa o Google digita o e-mail


class SessionOut(BaseModel):
    id: uuid.UUID
    started_at: datetime
    last_used_at: datetime
    expires_at: datetime
    user_agent: str | None
    current: bool
