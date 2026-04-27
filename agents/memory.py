"""
When we successfully fix an error during reflection, we save the error trace and the working fix as a vector in FAISS. Next time we
see a similar error, we can look up what worked before and feed that as context to the model.
"""
import os
import json
import numpy as np

import config


class MemoryStore:

    def __init__(self, store_dir: str | None = None):
        self._store_dir = store_dir or config.MEMORY_STORE_DIR
        self._index = None
        self._metadata = []   # list of {error_trace, fix_code, problem_id, error_type}
        self._embedder = None
        self._dimension = None
        self._initialized = False

    def _ensure_initialized(self):
        if self._initialized:
            return

        import faiss
        from sentence_transformers import SentenceTransformer

        self._embedder = SentenceTransformer(config.EMBEDDING_MODEL)
        self._dimension = self._embedder.get_sentence_embedding_dimension()

        # loading an existing index
        index_path = os.path.join(self._store_dir, "faiss_index.bin")
        meta_path = os.path.join(self._store_dir, "memory_metadata.json")

        if os.path.exists(index_path) and os.path.exists(meta_path):
            self._index = faiss.read_index(index_path)
            with open(meta_path, "r") as f:
                self._metadata = json.load(f)
            print(f"Loaded FAISS memory: {self._index.ntotal} entries")
        else:
            self._index = faiss.IndexFlatIP(self._dimension)
            self._metadata = []
            print("Created new FAISS memory index")

        self._initialized = True

    # turn text into a normalized embedding vector
    def _embed(self, text: str) -> np.ndarray:
        self._ensure_initialized()
        embedding = self._embedder.encode([text], normalize_embeddings=True)
        return embedding.astype("float32")

    # save a successful error, fix pair to the index
    def store(
        self,
        error_trace: str,
        fix_code: str,
        problem_id: str = "",
        error_type: str = "",
    ):
        self._ensure_initialized()

        embedding = self._embed(error_trace)
        self._index.add(embedding)
        self._metadata.append({
            "error_trace": error_trace,
            "fix_code": fix_code,
            "problem_id": problem_id,
            "error_type": error_type,
        })

    # find the most similar past errors and return their fixes
    def query(
        self,
        error_trace: str,
        top_k: int | None = None,
        threshold: float | None = None,
    ) -> list[dict]:
       
        self._ensure_initialized()

        if self._index.ntotal == 0:
            return []

        top_k = top_k or config.FAISS_TOP_K
        threshold = threshold or config.FAISS_SIMILARITY_THRESHOLD

        actual_k = min(top_k, self._index.ntotal)
        embedding = self._embed(error_trace)
        scores, indices = self._index.search(embedding, actual_k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._metadata):
                continue
            if score < threshold:
                continue
            entry = self._metadata[idx].copy()
            entry["similarity_score"] = float(score)
            results.append(entry)

        results.sort(key=lambda x: x["similarity_score"], reverse=True)
        return results

    def save(self):
        self._ensure_initialized()

        os.makedirs(self._store_dir, exist_ok=True)
        import faiss
        index_path = os.path.join(self._store_dir, "faiss_index.bin")
        meta_path = os.path.join(self._store_dir, "memory_metadata.json")

        faiss.write_index(self._index, index_path)
        with open(meta_path, "w") as f:
            json.dump(self._metadata, f, indent=2)
        print(f"Saved FAISS memory: {self._index.ntotal} entries -> {self._store_dir}")

    def clear(self):
        self._ensure_initialized()
        import faiss
        self._index = faiss.IndexFlatIP(self._dimension)
        self._metadata = []
        print("Cleared FAISS memory")

    @property
    def size(self) -> int:
        if not self._initialized:
            return 0
        return self._index.ntotal
