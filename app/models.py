"""
Pydantic request/response models for the Ankr backend scaffold.
"""

from pydantic import BaseModel


class LoginRequest(BaseModel):
    rollno: str
    password: str


class LoginResponse(BaseModel):
    success: bool
    message: str
    token: str = ""
    rollno: str = ""


class ProfileData(BaseModel):
    name: str = ""
    rollno: str = ""
    programme: str = ""
    batch: str = ""
    semester: str = ""
    email: str = ""
    mobile: str = ""
    blood_group: str = ""
    photo_url: str = ""
    extra: dict = {}