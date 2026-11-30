"""Step 4: Ask every benchmark question twice: without sources (closed book)
and with retrieved sources (RAG). Same model, same system prompt, same
question; the only difference is the sources.

The preregistration must say "Status: FROZEN" first. The run records hashes
of the preregistration, questions, prompts, and config, and refuses to mix
answers produced from different versions of those files.

Use --pilot N to try the first N questions before freezing. Pilot answers go
to runs/pilot/ and are never used in the analysis.

Usage:
    export GEMINI_API_KEY=your_key
    python src/04_run_conditions.py --pilot 3   # optional dry run
    python src/04_run_conditions.py
"""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import prompts
from common import (CONDITIONS, append_jsonl, ensure_dir, load_config,
                    load_questions, prereg_is_frozen, read_jsonl, sha256_file)
from llm import get_llm
from retrieval import load_retriever


def format_sources(hits):
    blocks, labels = [], []
    for i, (chunk, score) in enumerate(hits, start=1):
        label = f"S{i}"
        labels.append({"label": label, "chunk_id": chunk["chunk_id"],
                       "cluster_id": chunk["cluster_id"],
                       "case_name": chunk["case_name"], "score": round(score, 4)})
        blocks.append(prompts.SOURCE_BLOCK.format(
            label=label, case_name=chunk["case_name"],
            date_filed=chunk["date_filed"], text=chunk["text"]))
    return "\n\n".join(blocks), labels


def input_hashes(cfg):
    p = cfg["paths"]
    return {
        "preregistration": sha256_file(p["preregistration"]),
        "questions": sha256_file(p["benchmark"] / "questions.csv"),
        "prompts": sha256_file(Path(prompts.__file__)),
        "config": sha256_file(cfg["_config_path"]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--pilot", type=int, default=0,
                    help="run only the first N questions into runs/pilot/")
    args = ap.parse_args()
    cfg = load_config(args.config)

    if not args.pilot and not prereg_is_frozen(cfg["paths"]["preregistration"]):
        raise SystemExit("PREREGISTRATION.md is not frozen. Finish it, change its "
                         "status line to 'Status: FROZEN', commit it, then rerun. "
                         "(Use --pilot N to test before freezing.)")

    questions = load_questions(cfg)
    if args.pilot:
        questions = questions.head(args.pilot)
    out_dir = ensure_dir(cfg["paths"]["runs"] / ("pilot" if args.pilot else ""))

    chunks = read_jsonl(cfg["paths"]["processed"] / "chunks.jsonl")
    corpus_ids = {c["cluster_id"] for c in chunks}
    missing = questions.loc[~questions["gold_cluster_id"].isin(corpus_ids), "question_id"]
    if len(missing):
        raise SystemExit(f"gold_cluster_id not in the corpus for: {missing.tolist()}")
    retriever = load_retriever(cfg, chunks)
    llm = get_llm(cfg["llm"])

    meta_path = out_dir / "run_meta.json"
    hashes = input_hashes(cfg)
    now = datetime.now(timezone.utc).isoformat()
    started = now
    if meta_path.exists():
        old = json.loads(meta_path.read_text())
        changed = [k for k in hashes if old["input_hashes"].get(k) != hashes[k]]
        if changed and not args.pilot:
            raise SystemExit(f"These inputs changed since answers were collected: "
                             f"{changed}. Log it as a deviation, move {out_dir} "
                             f"aside, and rerun from scratch.")
        started = old.get("started", now)
    meta = {
        "started": started,
        "last_resumed": now,
        "provider": llm.provider,
        "model": llm.model,
        "llm_settings": cfg["llm"],
        "index_settings": cfg["index"],
        "input_hashes": hashes,
        "n_questions": len(questions),
        "pilot": bool(args.pilot),
    }
    meta_path.write_text(json.dumps(meta, indent=2, default=str))

    answers_path = out_dir / "answers.jsonl"
    done = set()
    if answers_path.exists():
        done = {(a["question_id"], a["condition"]) for a in read_jsonl(answers_path)}

    k = cfg["index"]["top_k"]
    todo = [(q, c) for q in questions.itertuples() for c in CONDITIONS
            if (q.question_id, c) not in done]
    print(f"{len(todo)} answers to collect ({len(done)} already done)")

    for n, (q, condition) in enumerate(todo, start=1):
        retrieved = []
        if condition == "rag":
            sources_text, retrieved = format_sources(retriever.search(q.question, k))
            prompt = prompts.RAG.format(sources=sources_text, question=q.question)
        else:
            prompt = prompts.CLOSED_BOOK.format(question=q.question)

        t0 = time.time()
        try:
            answer, info = llm.generate(prompt, system=prompts.SYSTEM)
        except Exception as e:  # noqa: BLE001
            raise SystemExit(
                f"Stopped at {q.question_id}/{condition}: {e}\n"
                f"Everything before this point is saved. If the error says "
                f"RESOURCE_EXHAUSTED, the free daily quota is used up: rerun the "
                f"same command after midnight Pacific time and it will continue.")
        append_jsonl(answers_path, {
            "question_id": q.question_id,
            "condition": condition,
            "answer": answer,
            "retrieved": retrieved,
            "gold_retrieved": (any(r["cluster_id"] == q.gold_cluster_id for r in retrieved)
                               if condition == "rag" else None),
            "prompt": prompt,
            "provider": llm.provider,
            "model": llm.model,
            "finish_reason": info.get("finish_reason"),
            "seconds": round(time.time() - t0, 2),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        if not answer:
            print(f"  warning: empty answer for {q.question_id}/{condition} "
                  f"(finish_reason={info.get('finish_reason')})")
        if n % 10 == 0 or n == len(todo):
            print(f"  {n}/{len(todo)}")

    answers = read_jsonl(answers_path)
    rag = [a for a in answers if a["condition"] == "rag"]
    if rag:
        hit = sum(a["gold_retrieved"] for a in rag) / len(rag)
        print(f"Gold opinion retrieved for {hit:.0%} of RAG questions")
    print(f"Saved {len(answers)} answers to {answers_path}")


if __name__ == "__main__":
    main()
