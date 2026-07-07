import httpx
from app.config import settings


class Reranker:
    def __init__(self):
        self.api_key = settings.deepseek_api_key
        self.base_url = settings.deepseek_base_url
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=60.0,
            )
        return self._client

    async def rerank(self, query: str, documents: list[dict], top_k: int = 5) -> list[dict]:
        if not documents:
            return []

        docs_text = "\n\n---\n\n".join(
            f"[{i}] {doc['content'][:500]}" for i, doc in enumerate(documents)
        )
        prompt = f"""请根据用户问题对以下文档片段进行相关性排序。

用户问题: {query}

文档片段:
{docs_text}

请输出最相关的 {min(top_k, len(documents))} 个文档编号，按相关性从高到低排列。
只输出编号列表，一行一个，例如:
3
0
5

相关性排序:"""

        client = await self._get_client()
        resp = await client.post(
            "/v1/chat/completions",
            json={
                "model": "deepseek-chat",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
                "stream": False,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        output = data["choices"][0]["message"]["content"]

        ranked = []
        for line in output.strip().split("\n"):
            try:
                idx = int(line.strip())
                if 0 <= idx < len(documents):
                    ranked.append(documents[idx])
            except ValueError:
                continue

        return ranked[:top_k] if ranked else documents[:top_k]
