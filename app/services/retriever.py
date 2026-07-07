from app.services.embedder import DeepSeekEmbedder
from app.db.vector_store import VectorStore
from app.config import settings


class Retriever:
    def __init__(self):
        self.embedder = DeepSeekEmbedder()
        self.vector_store = VectorStore()
        self.top_k = settings.top_k

    async def retrieve(self, query: str, k: int | None = None) -> list[dict]:
        k = k or self.top_k
        query_embedding = await self.embedder.embed_query(query)
        result = self.vector_store.similarity_search(query_embedding, k=k)
        sources = []
        ids = result.get("ids", [[]])[0]
        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        for i in range(len(docs)):
            sources.append({
                "id": ids[i] if i < len(ids) else "",
                "document_name": metas[i].get("source", "") if i < len(metas) else "",
                "content": docs[i],
                "score": round(1 - distances[i], 4) if i < len(distances) else 0,
            })
        return sources


retriever = Retriever()
