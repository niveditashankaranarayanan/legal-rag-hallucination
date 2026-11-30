"""Step 2: Split opinions into chunks and build the retrieval index.

BM25 is rebuilt from chunks.jsonl at query time (it takes seconds), so this
step only writes the chunks. For dense retrieval it also saves embeddings.

Usage:
    python src/02_build_index.py
"""

import argparse
from collections import Counter

import numpy as np

from common import ensure_dir, load_config, read_jsonl, write_jsonl
from retrieval import DenseRetriever, chunk_opinion


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    args = ap.parse_args()
    cfg = load_config(args.config)
    ix = cfg["index"]

    opinions = read_jsonl(cfg["paths"]["raw"] / "opinions.jsonl")
    out = ensure_dir(cfg["paths"]["processed"])

    chunks = []
    for op in opinions:
        chunks.extend(chunk_opinion(op, ix["chunk_words"], ix["chunk_overlap"]))
    write_jsonl(out / "chunks.jsonl", chunks)

    # A slim copy of the corpus (no full text) for joining results later
    corpus = [{k: op[k] for k in ("cluster_id", "case_name", "date_filed",
                                  "docket_number", "url", "n_words")}
              for op in opinions]
    write_jsonl(out / "corpus_index.jsonl", corpus)

    per_case = Counter(c["cluster_id"] for c in chunks)
    print(f"{len(opinions)} opinions -> {len(chunks)} chunks "
          f"(median {int(np.median(list(per_case.values())))} per opinion)")

    if ix["retriever"] == "dense":
        print("Encoding chunks for dense retrieval...")
        r = DenseRetriever(chunks, ix["dense_model"])
        np.save(out / "embeddings.npy", r.embeddings)
        print(f"Saved embeddings {r.embeddings.shape}")


if __name__ == "__main__":
    main()
