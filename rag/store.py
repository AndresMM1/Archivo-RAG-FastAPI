import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from threading import Lock

import numpy as np
from fastembed import TextEmbedding

from .documents import read_chunks

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class VectorStore:
    def __init__(self, path: Path, cache: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.cache = cache
        self.model = None
        self.model_lock = Lock()
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY, filename TEXT NOT NULL, digest TEXT NOT NULL UNIQUE
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id),
                    page INTEGER, position INTEGER NOT NULL, text TEXT NOT NULL, vector BLOB NOT NULL
                );
            """)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def embed(self, texts: list[str]) -> np.ndarray:
        with self.model_lock:
            if self.model is None:
                self.model = TextEmbedding(EMBEDDING_MODEL, cache_dir=str(self.cache), threads=4)
            vectors = np.asarray(list(self.model.embed(texts)), dtype="<f4")
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    def documents(self):
        with closing(self.connect()) as db:
            return [
                dict(row)
                for row in db.execute("""
                    SELECT d.id, d.filename, COUNT(c.id) AS chunks
                    FROM documents d JOIN chunks c ON c.document_id = d.id
                    GROUP BY d.id ORDER BY d.id
                """)
            ]

    def index(self, filename: str, content: bytes) -> dict:
        digest = hashlib.sha256(content).hexdigest()
        with closing(self.connect()) as db:
            found = db.execute("SELECT filename FROM documents WHERE digest = ?", (digest,)).fetchone()
        if found:
            return {"filename": found["filename"], "status": "duplicate"}

        chunks = read_chunks(filename, content)
        vectors = self.embed([chunk.text for chunk in chunks])
        with closing(self.connect()) as db, db:
            cursor = db.execute(
                "INSERT INTO documents (filename, digest) VALUES (?, ?) ON CONFLICT(digest) DO NOTHING",
                (filename, digest),
            )
            if not cursor.rowcount:
                found = db.execute("SELECT filename FROM documents WHERE digest = ?", (digest,)).fetchone()
                return {"filename": found["filename"], "status": "duplicate"}
            db.executemany(
                "INSERT INTO chunks (document_id, page, position, text, vector) VALUES (?, ?, ?, ?, ?)",
                [
                    (cursor.lastrowid, chunk.page, chunk.position, chunk.text, vector.tobytes())
                    for chunk, vector in zip(chunks, vectors, strict=True)
                ],
            )
        return {"filename": filename, "status": "indexed", "chunks": len(chunks)}

    def search(self, question: str, limit: int = 4, minimum: float = 0.28) -> list[dict]:
        with closing(self.connect()) as db:
            rows = db.execute("""
                SELECT c.id, d.filename, c.page, c.position, c.text, c.vector
                FROM chunks c JOIN documents d ON d.id = c.document_id ORDER BY c.id
            """).fetchall()
        if not rows:
            return []
        query = self.embed([question])[0]
        matrix = np.stack([np.frombuffer(row["vector"], dtype="<f4") for row in rows])
        scores = matrix @ query
        cutoff = max(minimum, float(scores.max()) - 0.25)
        return [
            {
                "id": rows[index]["id"], "filename": rows[index]["filename"],
                "page": rows[index]["page"], "position": rows[index]["position"],
                "text": rows[index]["text"], "score": round(float(scores[index]), 3),
            }
            for index in np.argsort(-scores, kind="stable")[:limit]
            if scores[index] >= cutoff
        ]
