from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

CATALOG='foundation-math-v1'
IDS={'fraction','numerator','denominator','common-denominator','fraction-addition','simplification','multiplication','division','equation','function','probability','graph'}


class Strict(BaseModel):model_config=ConfigDict(extra='forbid')
class Concept(Strict):
    id:str
    label:str=Field(min_length=1,max_length=60)
    aliases:list[str]=Field(max_length=12)
class Edge(Strict):
    before:str
    after:str
class Chunk(Strict):
    id:UUID
    revision:int=Field(ge=1)
    concepts:list[str]=Field(max_length=3)
class Observation(Strict):
    id:UUID
    memoryId:UUID
    conceptId:str
    sourceRevision:int=Field(ge=1)
    confidence:float=Field(ge=0,le=1,allow_inf_nan=False)
    expiresAt:float=Field(gt=0,allow_inf_nan=False)
class Snapshot(Strict):
    kind:Literal['CATALOG','DOCUMENT','STUDENT']
    entityId:UUID|None=None
    version:int=Field(ge=1)
    token:UUID
    active:bool
    concepts:list[Concept]=Field(default_factory=list,max_length=32)
    edges:list[Edge]=Field(default_factory=list,max_length=64)
    chunks:list[Chunk]=Field(default_factory=list,max_length=100)
    observations:list[Observation]=Field(default_factory=list,max_length=50)
    @model_validator(mode='after')
    def validate_scope(self):
        if self.kind=='CATALOG':
            if self.entityId is not None or not self.active or self.chunks or self.observations or {c.id for c in self.concepts}!=IDS or len(self.concepts)!=len(IDS):raise ValueError('Catalog')
            validate_dag(self.edges)
        elif self.entityId is None or self.concepts or self.edges:raise ValueError('Scope')
        if self.kind=='DOCUMENT' and self.observations or self.kind=='STUDENT' and self.chunks:raise ValueError('Shape')
        if any(i not in IDS for c in self.chunks for i in c.concepts) or any(o.conceptId not in IDS for o in self.observations):raise ValueError('Concept')
        if not self.active and (self.chunks or self.observations):raise ValueError('Tombstone')
        if len({str(c.id) for c in self.chunks})!=len(self.chunks) or len({str(o.id) for o in self.observations})!=len(self.observations):raise ValueError('Duplicate')
        return self
    @property
    def key(self):return self.kind+':'+(str(self.entityId) if self.entityId else CATALOG)
class Lookup(Strict):
    studentId:UUID
    seeds:list[str]=Field(max_length=3)
    documentIds:list[UUID]=Field(max_length=200)
    observationIds:list[UUID]=Field(max_length=50)
    now:float=Field(gt=0,allow_inf_nan=False)
    @model_validator(mode='after')
    def allowed(self):
        if any(s not in IDS for s in self.seeds):raise ValueError('Seed')
        return self
class Audit(Strict):keys:list[str]=Field(max_length=20)
class Schema(Strict):version:Literal[1]=1


def validate_dag(edges):
    adjacency={id:[] for id in IDS};seen=set()
    for e in edges:
        if e.before not in IDS or e.after not in IDS or e.before==e.after or (e.before,e.after) in seen:raise ValueError('Edge')
        seen.add((e.before,e.after));adjacency[e.before].append(e.after)
    active,done=set(),set()
    def visit(id):
        if id in active:raise ValueError('Cycle')
        if id in done:return
        active.add(id)
        for nxt in adjacency[id]:visit(nxt)
        active.remove(id);done.add(id)
    for id in IDS:visit(id)
