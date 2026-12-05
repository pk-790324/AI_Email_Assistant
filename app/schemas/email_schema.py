
from pydantic import BaseModel, Field


class EmailDraftCreate(BaseModel):
    recipient: str = Field(..., min_length=3)
    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)
    tone: str = "professional"


class EmailInstruction(BaseModel):
    instruction: str = Field(..., min_length=2)
    conversation_id: str | None = None
    draft_id: int | None = Field(default=None, gt=0)

class EmailDraftResponse(BaseModel):
    id: int
    recipient: str
    subject: str
    body: str
    tone: str
    status: str

    model_config = {"from_attributes": True}



from pydantic import BaseModel


class GeneratedEmail(BaseModel):
    recipient: str | None = None
    subject: str = ""
    body: str = ""
    tone: str = "professional"
    missing_information: list[str] = Field(default_factory=list)


class EmailGenerationResponse(BaseModel):
    status: str
    message: str
    conversation_id: str | None = None
    draft: EmailDraftResponse | None = None
    missing_information: list[str] = Field(default_factory=list)