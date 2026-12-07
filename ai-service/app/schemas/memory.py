from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.tutor import MemoryQuote, RagQuote, GraphQuote


class MemoryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    workerId: UUID
    generation: int = Field(ge=1)
    attempt: int = Field(ge=1)
    fence: int = Field(ge=1)
    question: str | None = Field(default=None, max_length=2000)
    answer: str | None = Field(default=None, max_length=8000)
    memories:list[MemoryQuote]=Field(default_factory=list,max_length=3)
    rag:list[RagQuote]=Field(default_factory=list,max_length=5)
    graph:list[GraphQuote]=Field(default_factory=list,max_length=5)
    memoryEpoch:int=Field(default=0,ge=0)
