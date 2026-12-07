"""JSON transfer shapes; routes disable response filtering to retain existing protocols."""
from typing import TypedDict


class StatusResponse(TypedDict):
    status: str


class ModelResponse(StatusResponse):
    model: str
    digest: str
    numCtx: int
    numPredict: int
    concurrency: int


class TutorResponse(TypedDict):
    turnId: str
    fence: int
    answer: str
    usage: dict
    elapsedMs: int


class ParseResponse(TypedDict):
    chunks: list[dict]


class EmbedResponse(TypedDict):
    profile: str
    digest: str
    vectors: list[list[float]]


class MemoryLoadResponse(TypedDict):
    history: list[dict]
    summary: str
    memories: list[dict]
    rag: list[dict]
    graph: list[dict]
    estimatedTokens: int
    estimator: str


class MemorySaveResponse(TypedDict):
    checkpointId: str


class GraphStatusResponse(TypedDict, total=False):
    ready: bool
    reason: str
    version: int
    checksum: str
    storeId: str


class GraphProjectionResponse(TypedDict, total=False):
    accepted: bool
    version: int
    token: str
    reason: str


class GraphLookupResponse(GraphStatusResponse, total=False):
    scopes: list[dict]
    paths: list[dict]
    items: list[dict]
    observations: list[dict]


class GraphAuditResponse(TypedDict):
    items: list[dict]
