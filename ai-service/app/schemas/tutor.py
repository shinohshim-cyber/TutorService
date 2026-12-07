from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Context(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: Literal['USER', 'ASSISTANT']
    content: str = Field(min_length=1, max_length=8000)


class MemoryQuote(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:UUID
    type:Literal['GOAL','PREFERENCE','WEAKNESS','PROGRESS']
    value:str=Field(min_length=1,max_length=360)
    revision:int=Field(ge=1)


class RagQuote(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:UUID
    documentId:UUID
    revision:int=Field(ge=1)
    ordinal:int=Field(ge=1)
    page:int=Field(ge=1,le=20)
    title:str=Field(max_length=100)
    body:str=Field(min_length=1,max_length=500)


class GraphQuote(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:Literal['fraction','numerator','denominator','common-denominator','fraction-addition','simplification','multiplication','division','equation','function','probability','graph']
    label:str=Field(min_length=1,max_length=30)
    depth:int=Field(ge=0,le=2)
    selfReportedDifficulty:bool
    confidence:float=Field(ge=0,le=1,allow_inf_nan=False)


class TutorInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    sessionId: UUID
    threadId: UUID
    turnId: UUID
    fence: int = Field(ge=1)
    history: list[Context] = Field(max_length=10)
    summary: str = Field(default='',max_length=2048)
    memories:list[MemoryQuote]=Field(default_factory=list,max_length=3)
    rag:list[RagQuote]=Field(default_factory=list,max_length=5)
    graph:list[GraphQuote]=Field(default_factory=list,max_length=5)
    question: str = Field(min_length=1, max_length=2000)

    @field_validator('question')
    @classmethod
    def bounded_question(cls, value):
        if not value.strip() or len(value.encode()) > 2000:
            raise ValueError('Invalid question')
        return value

    @field_validator('history')
    @classmethod
    def paired_history(cls, rows):
        if len(rows) % 2 or sum(len(r.content.encode()) for r in rows) > 14000:
            raise ValueError('Invalid history')
        if any(r.role != ('USER' if i % 2 == 0 else 'ASSISTANT') for i, r in enumerate(rows)):
            raise ValueError('Invalid history')
        return rows
