import os
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    deepseek_api_key: str
    deepseek_base_url: str = "https://api.deepseek.com"
    database_url: str = "sqlite:///./app.db"
    chroma_persist_dir: str = "./chroma_data"
    upload_dir: str = "./storage"

    embedding_model: str = "BAAI/bge-small-zh-v1.5"
    embedding_dim: int = 512

    chunk_size: int = 500
    chunk_overlap: int = 50

    top_k: int = 5

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
