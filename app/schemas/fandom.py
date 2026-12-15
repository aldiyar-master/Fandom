from pydantic import BaseModel, ConfigDict, Field


class FandomCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="Other", min_length=1, max_length=100)
    members: int = Field(default=0, ge=0, le=2147483647)


class FandomUpdate(FandomCreate):
    category: str = Field(min_length=1, max_length=100)
    members: int = Field(ge=0, le=2147483647)


class FandomRead(FandomCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
