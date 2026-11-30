"""Chunking and retrieval.

BM25 is the default retriever. Most benchmark questions name the case, and
lexical matching handles exact names well, so BM25 is a strong and fully
explainable baseline. Dense retrieval is available as a robustness check.
"""

import re

import numpy as np

TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text):
    return TOKEN.findall(text.lower())


def chunk_opinion(op, chunk_words, overlap):
    """Split one opinion into overlapping word windows. Each chunk carries a
    short header with the case name and date, so a query that names the case
    can match any part of the opinion, not only the caption."""
    words = op["text"].split()
    step = max(1, chunk_words - overlap)
    header = f"{op['case_name']} ({op['date_filed']})"
    chunks = []
    for i, start in enumerate(range(0, max(len(words), 1), step)):
        body = " ".join(words[start:start + chunk_words])
        if not body:
            break
        chunks.append({
            "chunk_id": f"{op['cluster_id']}-{i}",
            "cluster_id": op["cluster_id"],
            "case_name": op["case_name"],
            "date_filed": op["date_filed"],
            "text": body,
            "index_text": f"{header}\n{body}",
        })
        if start + chunk_words >= len(words):
            break
    return chunks


class BM25Retriever:
    def __init__(self, chunks):
        from rank_bm25 import BM25Okapi
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c["index_text"]) for c in chunks])

    def search(self, query, k):
        scores = self.bm25.get_scores(tokenize(query))
        top = np.argsort(scores)[::-1][:k]
        return [(self.chunks[i], float(scores[i])) for i in top]


class DenseRetriever:
    def __init__(self, chunks, model_name, embeddings=None):
        from sentence_transformers import SentenceTransformer
        self.chunks = chunks
        self.model = SentenceTransformer(model_name)
        if embeddings is None:
            embeddings = self.encode([c["index_text"] for c in chunks])
        self.embeddings = embeddings

    def encode(self, texts):
        return self.model.encode(texts, normalize_embeddings=True,
                                 show_progress_bar=len(texts) > 100)

    def search(self, query, k):
        q = self.encode([query])[0]
        scores = self.embeddings @ q  # cosine similarity (vectors are normalized)
        top = np.argsort(scores)[::-1][:k]
        return [(self.chunks[i], float(scores[i])) for i in top]


def load_retriever(cfg, chunks):
    kind = cfg["index"]["retriever"]
    if kind == "bm25":
        return BM25Retriever(chunks)
    if kind == "dense":
        emb_path = cfg["paths"]["processed"] / "embeddings.npy"
        emb = np.load(emb_path) if emb_path.exists() else None
        return DenseRetriever(chunks, cfg["index"]["dense_model"], emb)
    raise ValueError(f"Unknown retriever: {kind}")
