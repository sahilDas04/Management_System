from pydantic import BaseModel, EmailStr, Field

from ...core.schemas import Input, Password


class LoginIn(BaseModel):
    username: str = Field(max_length=150)
    password: str = Field(max_length=200)


class ChangePasswordIn(BaseModel):
    current_password: Password
    new_password: Password


class ForgotIn(Input):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(max_length=200)
    new_password: Password
