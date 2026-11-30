"""Step 0: Check that everything is in place before running the study.

Checks, in order:
  1. Python version and packages.
  2. CourtListener: the token works, the court ID exists, the date-window
     search returns cases from inside the window, and opinion text downloads.
  3. Gemini: the key works, the configured model exists, and a one-line test
     call succeeds with the settings in config.yaml (for the model under
     test and, if different, the judge model).
  4. Where you are in the study (corpus, questions, preregistration).

Makes about six API calls and costs nothing on the free tiers.

Usage:
    python src/00_check_setup.py
    python src/00_check_setup.py --skip-gemini    # before you have a Gemini key
"""

import argparse
import importlib
import os
import sys

import requests

from common import load_config, load_questions, prereg_is_frozen, read_jsonl

PACKAGES = {"requests": "requests", "yaml": "pyyaml", "numpy": "numpy",
            "pandas": "pandas", "scipy": "scipy", "sklearn": "scikit-learn",
            "matplotlib": "matplotlib", "openpyxl": "openpyxl",
            "rank_bm25": "rank-bm25", "google.genai": "google-genai"}


def check_environment(cfg):
    out = []
    ok = sys.version_info >= (3, 10)
    out.append(("PASS" if ok else "FAIL", "Python version",
                sys.version.split()[0] + ("" if ok else " (need 3.10 or newer)")))
    wanted = dict(PACKAGES)
    if cfg["index"]["retriever"] == "dense":
        wanted["sentence_transformers"] = "sentence-transformers"
    missing = []
    for module, pip_name in wanted.items():
        try:
            importlib.import_module(module)
        except ImportError:
            missing.append(pip_name)
    out.append(("FAIL", "Python packages",
                f"missing {', '.join(missing)}. Run: pip install -r requirements.txt")
               if missing else ("PASS", "Python packages", "all installed"))
    return out


def check_courtlistener(cfg, get):
    """`get` is courtlistener.make_getter(token), or a fake in the tests."""
    from courtlistener import API, fetch_opinion_text

    c = cfg["corpus"]
    out = []
    try:
        info = get(f"{API}/courts/{c['court']}/")
    except requests.HTTPError as e:
        code = getattr(e.response, "status_code", None)
        if code in (401, 403):
            out.append(("FAIL", "CourtListener token",
                        "rejected. Copy it again from your CourtListener profile into .env."))
        elif code == 404:
            out.append(("FAIL", "CourtListener court ID",
                        f"'{c['court']}' not found. Find the right ID at {API}/courts/ "
                        f"and set corpus.court in config.yaml."))
        else:
            out.append(("FAIL", "CourtListener", str(e)))
        return out
    out.append(("PASS", "CourtListener token and court ID",
                info.get("full_name", c["court"])))

    data = get(f"{API}/search/", {
        "type": "o", "court": c["court"],
        "q": f"dateFiled:[{c['filed_after']} TO {c['filed_before']}]",
        "order_by": "dateFiled desc"})
    results = data.get("results", [])
    dates = sorted((r.get("dateFiled") or "")[:10] for r in results)
    outside = [d for d in dates if not (c["filed_after"] <= d <= c["filed_before"])]
    count = data.get("count")
    if not results:
        out.append(("FAIL", "CourtListener search",
                    "no opinions in the date window. Check corpus dates in config.yaml."))
        return out
    if outside:
        out.append(("FAIL", "CourtListener date filter",
                    f"{len(outside)} of {len(results)} results fall outside "
                    f"{c['filed_after']} to {c['filed_before']}, so the date query is "
                    f"not being applied. Fix this before running step 1."))
        return out
    needed = 2 * c["n_opinions"]  # room for skipping short orders
    enough = not isinstance(count, int) or count >= needed
    out.append(("PASS" if enough else "WARN", "CourtListener search",
                f"{count} opinions in the window; first page spans {dates[0]} to {dates[-1]}"
                + ("" if enough else f". Fewer than {needed}: consider widening the window.")))

    first = next((r for r in results if r.get("opinions")), None)
    if first is None:
        out.append(("WARN", "Opinion text", "first page had no opinion IDs to test."))
        return out
    words = len(fetch_opinion_text(get, first["opinions"][0]["id"]).split())
    out.append(("PASS" if words >= 50 else "FAIL", "Opinion text download",
                f"{first.get('caseName', 'first result')}: {words} words"
                + ("" if words >= 50 else ". Text came back nearly empty.")))
    return out


def explain_gemini_error(e, model):
    code, msg = getattr(e, "code", None), str(e)
    if code == 404:
        return (f"{model} not found. Pick a current model at "
                f"https://ai.google.dev/gemini-api/docs/models and update config.yaml.")
    if code in (400, 401, 403) and "key" in msg.lower():
        return "API key rejected. Copy it again from Google AI Studio into .env."
    if code is None:
        return f"could not connect ({msg[:160]})."
    return msg[:200]


def check_gemini(section, label, client=None):
    """Confirm the model exists and a short call works with the configured
    settings. `client` lets the tests pass a fake."""
    from llm import GeminiLLM

    out = []
    try:
        llm = GeminiLLM(section, client=client)
    except SystemExit as e:
        return [("FAIL", f"{label}: API key", str(e))]
    try:
        model = llm.client.models.get(model=section["model"])
        out.append(("PASS", f"{label}: model", getattr(model, "display_name", None)
                    or section["model"]))
    except Exception as e:  # noqa: BLE001 (report any API failure)
        return [("FAIL", f"{label}: model", explain_gemini_error(e, section["model"]))]
    try:
        text, info = llm.generate("Reply with the single word OK.", retries=2)
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        hint = ""
        if "think" in msg.lower():
            hint = " Set thinking_level: null in config.yaml."
        elif "limit: 0" in msg or "billing" in msg.lower():
            hint = (" This model has no free tier. Pick a Flash-Lite model in config.yaml. "
                    "Do not enable billing to fix this.")
        elif getattr(e, "code", None) == 429:
            hint = " Free quota used up for now; wait and rerun (daily limits reset at midnight Pacific)."
        return out + [("FAIL", f"{label}: test call", f"{msg[:300]}.{hint}")]
    out.append(("PASS" if text else "WARN", f"{label}: test call",
                f"replied {text[:40]!r} (finish reason {info.get('finish_reason')})"
                + ("" if text else ". Empty reply: raise max_output_tokens in config.yaml.")))
    return out


def study_status(cfg):
    p = cfg["paths"]
    out = []
    corpus = p["raw"] / "opinions.jsonl"
    out.append(("INFO", "Corpus (step 1)",
                f"{len(read_jsonl(corpus))} opinions collected" if corpus.exists()
                else "not collected yet"))
    chunks = p["processed"] / "chunks.jsonl"
    out.append(("INFO", "Index (step 2)", "built" if chunks.exists() else "not built yet"))
    try:
        q = load_questions(cfg)
        counts = q["question_type"].value_counts().to_dict()
        out.append(("INFO", "Questions", f"{len(q)} written {counts}"))
    except SystemExit as e:
        out.append(("INFO", "Questions", str(e).splitlines()[0]))
    frozen = prereg_is_frozen(p["preregistration"])
    out.append(("INFO", "Preregistration", "FROZEN" if frozen else
                "DRAFT (freeze it before step 4)"))
    answers = p["runs"] / "answers.jsonl"
    if answers.exists():
        out.append(("INFO", "Answers (step 4)", f"{len(read_jsonl(answers))} collected"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--skip-courtlistener", action="store_true")
    ap.add_argument("--skip-gemini", action="store_true")
    args = ap.parse_args()
    cfg = load_config(args.config)

    results = check_environment(cfg)

    if not args.skip_courtlistener:
        token = os.environ.get("COURTLISTENER_TOKEN")
        if not token:
            results.append(("FAIL", "CourtListener token",
                            "COURTLISTENER_TOKEN is not set. Add it to .env."))
        else:
            from courtlistener import RateLimited, make_getter
            try:
                results += check_courtlistener(cfg, make_getter(token, network_retries=2))
            except RateLimited as e:
                results.append(("WARN", "CourtListener", f"rate limit active for about "
                                f"{e.wait_seconds // 60} min; skipped. Free accounts get "
                                f"5/minute, 50/hour, 125/day."))
            except requests.RequestException as e:
                results.append(("FAIL", "CourtListener", f"could not connect ({str(e)[:160]})."))

    if not args.skip_gemini:
        results.append(("INFO", "Gemini billing",
                        "stays free only while AI Studio shows Billing Tier = Free for your "
                        "project (Dashboard > Projects). Never click Set up billing."))
        results += check_gemini(cfg["llm"], "Gemini (model under test)")
        same = all(cfg["judge"].get(k) == cfg["llm"].get(k)
                   for k in ("provider", "model", "thinking_level", "temperature"))
        if not same and cfg["judge"]["provider"] == "gemini":
            results += check_gemini(cfg["judge"], "Gemini (judge)")

    results += study_status(cfg)

    width = max(len(name) for _, name, _ in results)
    for status, name, detail in results:
        print(f"[{status:4}] {name:<{width}}  {detail}")
    failed = [r for r in results if r[0] == "FAIL"]
    print()
    if failed:
        print(f"{len(failed)} check(s) failed. Fix them before running the study.")
        sys.exit(1)
    print("All checks passed.")


if __name__ == "__main__":
    main()
