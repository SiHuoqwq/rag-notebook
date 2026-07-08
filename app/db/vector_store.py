import uuid
import chromadb
from chromadb.config import Settings as ChromaSettings
from app.config import settings


class VectorStore:
    def __init__(self):
        self._client = chromadb.PersistentClient(
            path=settings.chroma_persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name="documents",
            metadata={"hnsw:space": "cosine"},
        )

    def add_documents(
        self,
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict],
        ids: list[str] | None = None,
    ) -> list[str]:
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in documents]
        self._collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        return ids

    def similarity_search(
        self,
        query_embedding: list[float],
        k: int = 5,
        filter_metadata: dict | None = None,
    ) -> dict:
        kwargs = {"query_embeddings": [query_embedding], "n_results": k}
        if filter_metadata:
            kwargs["where"] = filter_metadata
        return self._collection.query(**kwargs)

    def delete_by_ids(self, ids: list[str]) -> None:
        self._collection.delete(ids=ids)

    def count_chunks_by_doc_id(self, doc_id: str) -> int:
        result = self._collection.get(where={"doc_id": doc_id})
        return len(result["ids"])

    def count(self) -> int:
        return self._collection.count()
