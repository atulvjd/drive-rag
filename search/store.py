import json
from pathlib import Path
from threading import Lock

import faiss
import numpy as np

from embedding import ollama
from processing.text import chunks, extract


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = Lock()
        self.docs = json.loads(self.path.read_text()) if self.path.exists() else {}

    def sync(self, items, download, source):
        with self.lock:
            updated = {}
            changed = 0
            for item in items:
                key = item["id"]
                doc = self.docs.get(key)
                if not doc or doc["version"] != item["version"] or doc["model"] != ollama.MODEL:
                    text = extract(download(item), item["mimeType"])
                    parts = list(chunks(text))
                    vectors = []
                    for start in range(0, len(parts), 16):
                        vectors.extend(ollama.embed(parts[start:start+16]))
                    if len(parts) != len(vectors):
                        raise ValueError("Incomplete embedding batch.")
                    doc = dict(version=item["version"], model=ollama.MODEL,
                               chunks=parts, embeddings=vectors)
                    changed += 1
                updated[key] = dict(doc, doc_id=key, file_name=item["name"], source=source)

            # Replace only after all downloads and embeddings succeed.
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(updated))
            temp.replace(self.path)
            self.docs = updated
            return {"documents": len(updated), "updated": changed,
                    "chunks": sum(len(d["chunks"]) for d in updated.values()),
                    "empty": [d["file_name"] for d in updated.values() if not d["chunks"]]}

    def search(self, query, file_name=None):
        rows, vectors = [], []
        for doc in self.docs.values():
            if file_name and doc["file_name"] != file_name:
                continue
            for text, vector in zip(doc["chunks"], doc["embeddings"]):
                rows.append(dict(chunk_text=text, doc_id=doc["doc_id"],
                                 file_name=doc["file_name"], source=doc["source"]))
                vectors.append(vector)
        if not rows:
            return []
        matrix = np.array(vectors, dtype="float32")
        question = np.array(ollama.embed(["Represent this sentence for searching relevant passages: " + query]),
                            dtype="float32")
        faiss.normalize_L2(matrix)
        faiss.normalize_L2(question)
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)
        _, indices = index.search(question, min(4, len(rows)))
        return [rows[i] for i in indices[0]]
