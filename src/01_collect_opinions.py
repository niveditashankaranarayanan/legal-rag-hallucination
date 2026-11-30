"""Step 1: Collect a random sample of recent appellate opinions from CourtListener.

Two-stage random sample, sized to fit the API's rate limits:

1. Pick weeks by systematic random sampling: a random start, then evenly
   spaced weeks across the window (every week has the same chance).
2. List every case filed in each chosen week (all pages of search results).
3. Pool those cases and shuffle them with a fixed seed: a simple random sample
   from the chosen weeks, so no department or weekday is favored.
4. Download full text one opinion at a time, in that order, until enough
   opinions above the minimum length are kept.

Everything is saved as it arrives: each week's list, and each opinion. If the
hourly or daily cap is hit, the script writes the opinions it has so far, says
when to rerun, and stops. Rerunning continues where it left off. Downloads
start only after every chosen week is listed, so the order never changes and
opinions already kept stay kept.

Cost: about 7 search requests per chosen week, plus one per opinion downloaded.

Usage:
    python src/01_collect_opinions.py      # needs COURTLISTENER_TOKEN (see README)
    python src/01_collect_opinions.py --max-wait 90000   # run unattended overnight
    python src/01_collect_opinions.py --max-wait 0       # rebuild from downloads only
"""

import argparse
import json
import os
import random
import sys
from datetime import datetime, timedelta

from common import append_jsonl, ensure_dir, load_config, read_jsonl, write_jsonl
from courtlistener import (RateLimited, check_court, fetch_opinion_text, make_getter,
                           search_clusters, week_windows)


def choose_weeks(weeks, k, seed):
    """Systematic random sample of weeks: a random start, then every (n/k)-th
    week. Every week has the same chance (k/n) of selection, and the chosen
    weeks are spread evenly across the whole window."""
    k = min(k, len(weeks))
    step = len(weeks) / k
    start = random.Random(seed).uniform(0, step)
    return [weeks[int(start + i * step)] for i in range(k)]


def collect(cfg, get):
    """Run the collection with an injected `get` (the real API or a test fake).
    Returns (kept_opinions, n_short_skipped, RateLimited error or None)."""
    c = cfg["corpus"]
    raw = ensure_dir(cfg["paths"]["raw"])
    cache = ensure_dir(raw / "opinions")
    weeks_path = raw / "search_weeks_full.jsonl"

    weeks = week_windows(c["filed_after"], c["filed_before"])
    chosen = choose_weeks(weeks, c["weeks_to_sample"], cfg["seed"])

    # Stage 1: list every case in each chosen week, saving week by week.
    done = {r["week_start"]: r for r in read_jsonl(weeks_path)} if weeks_path.exists() else {}
    limited = None
    try:
        for start, end in chosen:
            if start in done:
                continue
            hits = search_clusters(get, c["court"], start, end, c["max_per_week"])
            done[start] = {"week_start": start, "week_end": end, "hits": hits}
            append_jsonl(weeks_path, done[start])
            print(f"  week of {start}: {len(hits)} cases listed")
    except RateLimited as e:
        limited = e
    listing_complete = all(start in done for start, _ in chosen)

    # Stage 2: pool the chosen weeks and shuffle with a fixed seed. Built only
    # from a complete listing, so the order is the same on every run.
    order = []
    if listing_complete:
        pool = {}
        for start, _ in chosen:
            for hit in done[start]["hits"]:
                pool.setdefault(hit["cluster_id"], hit)
        order = [pool[k] for k in sorted(pool)]
        random.Random(cfg["seed"] + 1).shuffle(order)
        print(f"  {len(order)} cases listed across {len(chosen)} weeks")

    # Opinions already downloaded are always used, so the corpus only grows
    # across reruns; new downloads then fill it up to n_opinions.
    kept, short, cached = [], 0, {}
    for hit in order:
        path = cache / f"{hit['cluster_id']}.json"
        if path.exists():
            cached[hit["cluster_id"]] = json.loads(path.read_text(encoding="utf-8"))
    for hit in order:
        record = cached.get(hit["cluster_id"])
        if record is None:
            continue
        if record["n_words"] < c["min_words"]:
            short += 1
        else:
            kept.append(record)

    for hit in order:
        if len(kept) >= c["n_opinions"] or limited:
            break
        if hit["cluster_id"] in cached:
            continue
        try:
            texts = [fetch_opinion_text(get, o["id"]) for o in hit["opinions"]]
        except RateLimited as e:
            limited = e
            break
        record = {**hit, "text": "\n\n".join(t for t in texts if t)}
        record["n_words"] = len(record["text"].split())
        (cache / f"{hit['cluster_id']}.json").write_text(
            json.dumps(record, ensure_ascii=False), encoding="utf-8")
        if record["n_words"] < c["min_words"]:
            short += 1
            continue
        kept.append(record)
        if len(kept) % 10 == 0:
            print(f"  kept {len(kept)}/{c['n_opinions']}")

    write_jsonl(raw / "opinions.jsonl", kept)
    return kept, short, limited


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--max-wait", type=int, default=None,
                    help="longest rate-limit wait to sit through, in seconds. Use a large "
                         "value (e.g. 90000) to run unattended overnight, or 0 to just "
                         "rebuild opinions.jsonl from what's downloaded and stop.")
    args = ap.parse_args()
    cfg = load_config(args.config)
    c = cfg["corpus"]

    token = os.environ.get("COURTLISTENER_TOKEN")
    if not token:
        raise SystemExit("COURTLISTENER_TOKEN is not set. Add it to the .env file "
                         "(see README, Setup).")
    max_wait = args.max_wait if args.max_wait is not None else c.get("max_wait_seconds", 600)
    get = make_getter(token, requests_per_minute=c.get("requests_per_minute", 4),
                      max_wait=max_wait)
    try:
        print(f"Court: {check_court(get, c['court'])}")
    except RateLimited:
        print("CourtListener's rate limit is active; using what's already downloaded.")

    kept, short, limited = collect(cfg, get)
    print(f"Kept {len(kept)} opinions; skipped {short} under {c['min_words']} words. "
          f"Saved to {cfg['paths']['raw'] / 'opinions.jsonl'}")
    if limited:
        resume = datetime.now() + timedelta(seconds=limited.wait_seconds)
        ready = ("Steps 2 and 3 can already run on what's collected." if kept else
                 "The case listing isn't finished yet, so no opinions are downloaded yet.")
        print(f"\nStopped at CourtListener's rate limit; progress is saved. Run this "
              f"command again after {resume:%H:%M} (about {limited.wait_seconds // 60} "
              f"min) to continue. {ready}")
        sys.exit(2)
    if len(kept) < c["n_opinions"]:
        print("Fewer opinions than requested: raise corpus.weeks_to_sample in "
              "config.yaml by 1 or 2 and rerun. Opinions already kept stay kept.")
    else:
        print("Done.")


if __name__ == "__main__":
    main()
