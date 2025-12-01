from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Groq
    groq_api_key: str
    
    # Meetgate API
    meetgate_api_base_url: str
    meetgate_bearer_token: str
    
    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    
    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()