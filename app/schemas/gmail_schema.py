from pydantic import BaseModel, EmailStr


class GmailAccountResponse(BaseModel):
    id: int
    email_address: EmailStr

    model_config = {"from_attributes": True}
