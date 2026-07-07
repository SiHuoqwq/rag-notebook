import asyncio
from app.services.embedder import DeepSeekEmbedder
from app.services.bm25 import BM25Retriever
from app.services.hyde import HyDEGenerator
from app.services.reranker import Reranker
from app.db.vector_store import VectorStore
from app.config import settings


class Retriever:
    def __init__(self):
        self.embedder = DeepSeekEmbedder()
        self.vector_store = VectorStore()
        self.bm25 = BM25Retriever()
        self.hyde = HyDEGenerator()
        self.reranker = Reranker()
        self.top_k = settings.top_k
        self._bm25_indexed = False

    def _build_bm25_index(self):
        if self._bm25_indexed:
            return
        try:
            result = self.vector_store._collection.get()
            if result["ids"]:
                self.bm25.index(
                    result["documents"],
                    result["ids"],
                    result["metadatas"] or [{}] * len(result["ids"]),
                )
        except Exception:
            pass
        self._bm25_indexed = True

    async def retrieve(self, query: str, k: int | None = None) -> list[dict]:
        k = k or self.top_k
        self._build_bm25_index()

        # Layer 1 + 2: HyDE + parallel vector/BM25
        query_embedding, bm25_results = await asyncio.gather(
            self.embedder.embed_query(query),
            asyncio.to_thread(self.bm25.search, query, k * 4),
        )

        vector_result = self.vector_store.similarity_search(query_embedding, k=k * 4)
        vector_docs = []
        ids = vector_result.get("ids", [[]])[0]
        docs = vector_result.get("documents", [[]])[0]
        metas = vector_result.get("metadatas", [[]])[0]
        distances = vector_result.get("distances", [[]])[0]
        for i in range(len(docs)):
            vector_docs.append({
                "id": ids[i] if i < len(ids) else "",
                "content": docs[i],
                "document_name": metas[i].get("source", "") if i < len(metas) else "",
                "score": round(1 - distances[i], 4) if i < len(distances) else 0,
            })

        # Merge and deduplicate
        merged = {}
        for doc in vector_docs:
            merged[doc["id"]] = doc
        for doc in bm25_results:
            if doc["id"] not in merged:
                merged[doc["id"]] = doc
            else:
                merged[doc["id"]]["score"] = max(merged[doc["id"]]["score"], doc["score"])

        candidates = list(merged.values())
        candidates.sort(key=lambda x: x["score"], reverse=True)
        candidates = candidates[:k * 2]

        # Layer 3: Reranker
        if candidates:
            candidates = await self.reranker.rerank(query, candidates, top_k=k)

        return candidates[:k]


retriever = Retriever()
