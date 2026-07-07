from sentence_transformers import SentenceTransformer
from app.config import settings


class DeepSeekEmbedder:
    _model: SentenceTransformer | None = None

    def __init__(self):
        if DeepSeekEmbedder._model is None:
            DeepSeekEmbedder._model = SentenceTransformer(settings.embedding_model)

    async def embed_query(self, text: str) -> list[float]:
        return self._model.encode(text).tolist()

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts).tolist()

    async def close(self):
        pass
