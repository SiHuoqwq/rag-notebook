from rank_bm25 import BM25Okapi
import jieba


class BM25Retriever:
    def __init__(self):
        self._corpus: list[str] = []
        self._chunk_ids: list[str] = []
        self._metadatas: list[dict] = []
        self._bm25: BM25Okapi | None = None

    def _tokenize(self, text: str) -> list[str]:
        return list(jieba.cut(text))

    def index(self, chunks: list[str], chunk_ids: list[str], metadatas: list[dict]):
        self._corpus.extend(chunks)
        self._chunk_ids.extend(chunk_ids)
        self._metadatas.extend(metadatas)
        tokenized = [self._tokenize(doc) for doc in self._corpus]
        self._bm25 = BM25Okapi(tokenized)

    def search(self, query: str, k: int = 5) -> list[dict]:
        if self._bm25 is None:
            return []
        tokenized = self._tokenize(query)
        scores = self._bm25.get_scores(tokenized)
        indexed = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)[:k]
        return [
            {
                "id": self._chunk_ids[i],
                "content": self._corpus[i],
                "document_name": self._metadatas[i].get("source", ""),
                "score": round(float(score), 4),
            }
            for i, score in indexed
        ]
