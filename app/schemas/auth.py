from pydantic import BaseModel, EmailStr

class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    legal_name: str
    is_company: bool = False
    ein: str | None = None

class Token(BaseModel):
    access_token: str
    token_type: str
