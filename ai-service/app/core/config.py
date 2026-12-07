from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)
    ollama_url: str = 'http://host.docker.internal:11434'
    ollama_model: str = 'gemma4:e2b'
    ollama_model_digest: str = 'b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2'
    ai_model_timeout_seconds: float = Field(default=90, gt=0, le=90)
    ollama_serial_path:str=''


class Settings(ModelSettings):
    neo4j_uri:str='bolt://neo4j:7687'
    neo4j_password:str=''
    rag_ollama_url: str = 'http://host.docker.internal:11434'
    ai_db_url: str
    ai_service_jwt_key: str = Field(pattern=r'^[0-9a-fA-F]{64}$')
    checkpoint_redis_password: str = ''
