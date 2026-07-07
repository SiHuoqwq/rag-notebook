import httpx
from app.config import settings


class DeepSeekEmbedder:
    def __init__(self):
        self.api_key = settings.deepseek_api_key
        self.base_url = settings.deepseek_base_url
        self.model = settings.embedding_model
        self.dim = settings.embedding_dim
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=60.0,
            )
        return self._client

    async def embed_query(self, text: str) -> list[float]:
        client = await self._get_client()
        resp = await client.post(
            "/v1/embeddings",
            json={"model": self.model, "input": text},
        )
        resp.raise_for_status()
        data = resp.json()
        return data["data"][0]["embedding"]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        client = await self._get_client()
        resp = await client.post(
            "/v1/embeddings",
            json={"model": self.model, "input": texts},
        )
        resp.raise_for_status()
        data = resp.json()
        return [item["embedding"] for item in data["data"]]

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None
