from typing import Literal
from uuid import UUID
import phonenumbers
from email_validator import validate_email, EmailNotValidError
from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator


def normalize(raw):
    value = raw.strip()
    try:
        if "@" in value:
            return "email", validate_email(value, check_deliverability=False).normalized.casefold()
        if value.startswith("+"):
            number = phonenumbers.parse(value, None)
            if phonenumbers.is_valid_number(number) and not number.extension:
                return "phone", phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)
    except (EmailNotValidError, phonenumbers.NumberParseException):
        pass
    raise HTTPException(422, "Enter a valid email or international phone number with country code.")


def password_pair(password, confirmation):
    if not password or len(password) < 12 or len(password) > 128 or len(set(password)) < 5:
        raise HTTPException(422, "Use a password of 12 to 128 characters with at least five distinct characters.")
    if password != confirmation:
        raise HTTPException(422, "Password confirmation does not match.")


class Name(BaseModel):
    name: str = Field(min_length=1,max_length=120)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value):
        if not value.strip():
            raise ValueError("Enter your full name.")
        return value.strip()


class Identity(BaseModel):
    identity: str = Field(min_length=1,max_length=320)


class Login(Identity):
    password: str = Field(min_length=1,max_length=128)
    remember: bool = False


class Register(Login, Name):
    confirmation: str = Field(max_length=128)


class Challenge(BaseModel):
    challenge: UUID


class Verify(Challenge):
    code: str = Field(pattern=r"^[0-9]{6}$")
    password: str | None = Field(None,max_length=128)
    confirmation: str | None = Field(None,max_length=128)


class ChangePassword(BaseModel):
    current: str = Field(min_length=1,max_length=128)
    password: str = Field(max_length=128)
    confirmation: str = Field(max_length=128)


class UpdateIdentity(Identity):
    current: str = Field(default="",max_length=128)


class Delete(Identity):
    confirmation: Literal["DELETE"]


class Google(BaseModel):
    credential: str = Field(min_length=1,max_length=8192)
    remember: bool = False
