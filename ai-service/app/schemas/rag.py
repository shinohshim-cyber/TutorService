from pydantic import BaseModel, ConfigDict, Field


class ParseInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    contentBase64:str=Field(max_length=174764)
    mediaType:str


class EmbedInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    texts:list[str]=Field(min_length=1,max_length=4)
