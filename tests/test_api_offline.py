"""Offline tests for the code that talks to CourtListener and Gemini.

The real APIs are replaced with small fakes that behave like them (paging,
rate-limit errors, missing courts, empty replies), so these tests run without
keys or a network connection.
"""

import importlib.util
import json
import os
import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

import courtlistener  # noqa: E402
import llm  # noqa: E402
from common import load_config, load_env  # noqa: E402

API = courtlistener.API


def load_step(filename):
    spec = importlib.util.spec_from_file_location(filename[:-3], SRC / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------- fakes ----------

class FakeCourtListener:
    """Answers the three endpoints step 1 uses. Cases fall every 4 days from
    May to October 2026; search honors the dateFiled range in q and returns
    20 results per page. Every fourth case is a short order."""

    def __init__(self, n_cases=46, bad_dates=False, missing_court=False, limit_after=None):
        self.calls = Counter()
        self.missing_court = missing_court
        self.bad_dates = bad_dates
        self.limit_after = limit_after   # simulate the hourly/daily cap after N calls
        self.cases = []
        for i in range(n_cases):
            filed = date(2026, 5, 1) + timedelta(days=4 * i)
            self.cases.append({
                "cluster_id": 5000 + i,
                "caseName": f"Case {i} v State",
                "dateFiled": "2025-01-01" if bad_dates else filed.isoformat(),
                "absolute_url": f"/opinion/{5000 + i}/case/",
                "docketNumber": f"D{i}",
                "court_id": "nyappdiv",
                "opinions": [{"id": 9000 + i, "type": "lead-opinion"}],
                "_words": 30 if i % 4 == 1 else 600,
            })

    def __call__(self, url, params=None):
        if self.limit_after is not None and sum(self.calls.values()) >= self.limit_after:
            raise courtlistener.RateLimited(3000)
        if url.startswith(f"{API}/courts/"):
            self.calls["court"] += 1
            if self.missing_court:
                raise requests.HTTPError(response=SimpleNamespace(status_code=404))
            return {"full_name": "Appellate Division of the Supreme Court of New York"}
        if url == f"{API}/search/" or url.startswith("page|"):
            self.calls["search"] += 1
            if params:
                lo, hi = re.search(r"dateFiled:\[(\S+) TO (\S+)\]", params["q"]).groups()
                page = 0
            else:
                _, page, lo, hi = url.split("|")
                page = int(page)
            pool = (self.cases if self.bad_dates
                    else [c for c in self.cases if lo <= c["dateFiled"] <= hi])
            chunk = pool[page * 20:(page + 1) * 20]
            more = (page + 1) * 20 < len(pool)
            return {"count": len(pool),
                    "results": [{k: v for k, v in c.items() if k != "_words"} for c in chunk],
                    "next": f"page|{page + 1}|{lo}|{hi}" if more else None}
        if url.startswith(f"{API}/opinions/"):
            self.calls["opinion"] += 1
            case = self.cases[int(url.rstrip("/").rsplit("/", 1)[1]) - 9000]
            return {"html_with_citations": "<p>" + " ".join(["word"] * case["_words"]) + "</p>",
                    "plain_text": ""}
        raise AssertionError(f"unexpected URL {url}")


class FakeModels:
    def __init__(self, script, missing=False):
        self.script, self.missing, self.calls = list(script), missing, 0

    def generate_content(self, model, contents, config):
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(text=item, candidates=[SimpleNamespace(finish_reason="STOP")])

    def get(self, model):
        if self.missing:
            raise api_error(404, "NOT_FOUND")
        return SimpleNamespace(display_name="Fake Flash")


def fake_client(script=(), missing=False):
    return SimpleNamespace(models=FakeModels(script, missing))


def api_error(code, status):
    from google.genai import errors
    return errors.ClientError(code, {"error": {"code": code, "message": status, "status": status}})


# ---------- step 1 ----------

def small_corpus_config(tmp_path):
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    cfg["corpus"].update(n_opinions=10, min_words=400, weeks_to_sample=12, max_per_week=1000)
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg))
    return cfg_path


def test_collect_two_stage_sample_filters_short_orders_and_resumes(tmp_path, monkeypatch):
    cfg_path = small_corpus_config(tmp_path)
    collect = load_step("01_collect_opinions.py")
    fake = FakeCourtListener()
    monkeypatch.setattr(collect, "make_getter", lambda token, **kw: fake)
    monkeypatch.setenv("COURTLISTENER_TOKEN", "test-token")
    monkeypatch.setattr(sys, "argv", ["01", "--config", str(cfg_path)])
    collect.main()

    raw = tmp_path / "data" / "raw"
    ops = [json.loads(line) for line in open(raw / "opinions.jsonl")]
    assert len(ops) == 10
    assert all(op["n_words"] >= 400 for op in ops)
    assert len({op["cluster_id"] for op in ops}) == 10
    assert fake.calls["search"] == 12                  # every page of each chosen week
    assert len({op["date_filed"][:7] for op in ops}) >= 3   # spread across months
    assert fake.calls["opinion"] < 20                  # stops downloading once 10 are kept

    # A second run uses the cache: no searches, no downloads, same corpus.
    fake2 = FakeCourtListener()
    monkeypatch.setattr(collect, "make_getter", lambda token, **kw: fake2)
    collect.main()
    assert fake2.calls["search"] == 0 and fake2.calls["opinion"] == 0
    again = [json.loads(line) for line in open(raw / "opinions.jsonl")]
    assert [o["cluster_id"] for o in again] == [o["cluster_id"] for o in ops]


@pytest.mark.parametrize("limit_after", [5, 15])   # cap hit while searching / downloading
def test_collect_saves_partial_corpus_at_rate_limit_and_grows_on_rerun(tmp_path, limit_after):
    cfg = load_config(small_corpus_config(tmp_path))
    collect = load_step("01_collect_opinions.py")

    kept, _, limited = collect.collect(cfg, FakeCourtListener(limit_after=limit_after))
    assert limited is not None
    saved = [json.loads(line) for line in open(cfg["paths"]["raw"] / "opinions.jsonl")]
    assert [o["cluster_id"] for o in saved] == [o["cluster_id"] for o in kept]

    kept2, _, limited2 = collect.collect(cfg, FakeCourtListener())
    assert limited2 is None and len(kept2) >= 10
    assert {o["cluster_id"] for o in kept} <= {o["cluster_id"] for o in kept2}


def test_collect_main_exits_with_resume_message(tmp_path, monkeypatch, capsys):
    cfg_path = small_corpus_config(tmp_path)
    collect = load_step("01_collect_opinions.py")
    monkeypatch.setattr(collect, "make_getter", lambda token, **kw: FakeCourtListener(limit_after=15))
    monkeypatch.setenv("COURTLISTENER_TOKEN", "test-token")
    monkeypatch.setattr(sys, "argv", ["01", "--config", str(cfg_path)])
    with pytest.raises(SystemExit) as stop:
        collect.main()
    assert stop.value.code == 2
    assert "progress is saved" in capsys.readouterr().out


def test_collect_rebuilds_corpus_from_cache_when_limited_from_the_start(tmp_path, monkeypatch):
    """Morning check: even if the cap is already hit, step 1 still writes
    opinions.jsonl from everything downloaded so far."""
    cfg_path = small_corpus_config(tmp_path)
    collect = load_step("01_collect_opinions.py")
    first, _, _ = collect.collect(load_config(cfg_path), FakeCourtListener(limit_after=15))
    (tmp_path / "data" / "raw" / "opinions.jsonl").unlink()

    monkeypatch.setattr(collect, "make_getter",
                        lambda token, **kw: FakeCourtListener(limit_after=0))
    monkeypatch.setenv("COURTLISTENER_TOKEN", "test-token")
    monkeypatch.setattr(sys, "argv", ["01", "--config", str(cfg_path), "--max-wait", "0"])
    with pytest.raises(SystemExit):
        collect.main()
    rebuilt = [json.loads(line) for line in open(tmp_path / "data" / "raw" / "opinions.jsonl")]
    assert [o["cluster_id"] for o in rebuilt] == [o["cluster_id"] for o in first]


def test_getter_waits_out_short_limits_and_stops_on_long_ones(monkeypatch):
    responses = iter([(429, {"Retry-After": "2"}), (200, {}), (429, {"Retry-After": "3000"})])

    class FakeSession:
        headers = {}

        def get(self, url, params=None, timeout=None):
            code, headers = next(responses)
            return SimpleNamespace(status_code=code, headers=headers, json=lambda: {"ok": True},
                                   raise_for_status=lambda: None)

    slept = []
    monkeypatch.setattr(courtlistener.requests, "Session", FakeSession)
    monkeypatch.setattr(courtlistener.time, "sleep", slept.append)
    get = courtlistener.make_getter("token", requests_per_minute=6000, max_wait=600)
    assert get("url") == {"ok": True}
    assert 2 in slept
    with pytest.raises(courtlistener.RateLimited):
        get("url")


def test_collect_lists_every_case_in_busy_weeks(tmp_path):
    """Weeks with more than one page of results are listed in full, so the
    sample is not limited to the newest cases in each week."""
    cfg = load_config(small_corpus_config(tmp_path))
    collect = load_step("01_collect_opinions.py")
    busy = FakeCourtListener(n_cases=0)
    for i in range(45):                     # 45 cases in the first week of May
        busy.cases.append({"cluster_id": 7000 + i, "caseName": f"Busy {i} v State",
                           "dateFiled": f"2026-05-0{1 + i % 7}", "absolute_url": "/x/",
                           "docketNumber": "D", "court_id": "nyappdiv",
                           "opinions": [{"id": 9000 + i}], "_words": 600})
    cfg["corpus"].update(weeks_to_sample=27)  # include that week
    collect.collect(cfg, busy)
    weeks = [json.loads(line) for line in open(cfg["paths"]["raw"] / "search_weeks_full.jsonl")]
    first = next(w for w in weeks if w["week_start"] == "2026-05-01")
    assert len(first["hits"]) == 45          # all three pages, not just the newest 20


def test_getter_retries_network_drops(monkeypatch):
    attempts = iter([courtlistener.requests.ConnectionError("wifi"), (200, {})])

    class FlakySession:
        headers = {}

        def get(self, url, params=None, timeout=None):
            item = next(attempts)
            if isinstance(item, Exception):
                raise item
            return SimpleNamespace(status_code=200, headers={}, json=lambda: {"ok": True},
                                   raise_for_status=lambda: None)

    monkeypatch.setattr(courtlistener.requests, "Session", FlakySession)
    monkeypatch.setattr(courtlistener.time, "sleep", lambda s: None)
    get = courtlistener.make_getter("token", requests_per_minute=6000)
    assert get("url") == {"ok": True}


def test_chosen_weeks_are_spread_evenly_and_reproducible():
    collect = load_step("01_collect_opinions.py")
    weeks = courtlistener.week_windows("2026-05-01", "2026-10-31")
    chosen = collect.choose_weeks(weeks, 10, seed=20261124)
    assert len(set(chosen)) == 10
    assert {w[0][:7] for w in chosen} == {f"2026-{m:02d}" for m in range(5, 11)}  # every month
    assert chosen == collect.choose_weeks(weeks, 10, seed=20261124)


def test_week_windows_cover_the_whole_window():
    weeks = courtlistener.week_windows("2026-05-01", "2026-10-31")
    assert weeks[0] == ("2026-05-01", "2026-05-07")
    assert weeks[-1][1] == "2026-10-31"
    assert len(weeks) == 27


def test_collect_stops_cleanly_without_token(tmp_path, monkeypatch):
    collect = load_step("01_collect_opinions.py")
    monkeypatch.delenv("COURTLISTENER_TOKEN", raising=False)
    monkeypatch.setattr(collect, "load_config", lambda path: {"corpus": {}, "paths": {}})
    monkeypatch.setattr(sys, "argv", ["01"])
    with pytest.raises(SystemExit, match="COURTLISTENER_TOKEN"):
        collect.main()


# ---------- Gemini wrapper ----------

def test_gemini_retries_rate_limits(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    client = fake_client([api_error(429, "RESOURCE_EXHAUSTED"),
                          api_error(429, "RESOURCE_EXHAUSTED"), "The order was affirmed."])
    g = llm.GeminiLLM({"model": "fake", "requests_per_minute": 6000}, client=client)
    text, info = g.generate("question", system="system")
    assert text == "The order was affirmed."
    assert client.models.calls == 3
    assert info["finish_reason"] == "STOP"


def test_gemini_does_not_retry_bad_requests(monkeypatch):
    from google.genai import errors
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    client = fake_client([api_error(400, "INVALID_ARGUMENT")])
    g = llm.GeminiLLM({"model": "fake", "requests_per_minute": 6000}, client=client)
    with pytest.raises(errors.ClientError):
        g.generate("question")
    assert client.models.calls == 1


def test_gemini_empty_reply_becomes_empty_string():
    g = llm.GeminiLLM({"model": "fake", "requests_per_minute": 6000},
                      client=fake_client([None]))
    assert g.generate("question")[0] == ""


def test_gemini_config_uses_settings():
    g = llm.GeminiLLM({"model": "fake", "seed": 7, "thinking_level": "low",
                       "temperature": None, "max_output_tokens": 2048},
                      client=fake_client())
    c = g._config("system prompt")
    assert c.seed == 7 and c.max_output_tokens == 2048 and c.temperature is None
    assert c.thinking_config.thinking_level.value == "LOW"
    assert c.system_instruction == "system prompt"


def test_gemini_old_sdk_gives_clear_message():
    """Python 3.9 can only install an old google-genai without thinking_level."""
    def old_thinking_config(**kwargs):
        raise ValueError("1 validation error for ThinkingConfig\nthinking_level extra_forbidden")

    g = llm.GeminiLLM({"model": "fake", "thinking_level": "low"}, client=fake_client())
    g._types = SimpleNamespace(ThinkingConfig=old_thinking_config,
                               GenerateContentConfig=g._types.GenerateContentConfig)
    with pytest.raises(SystemExit, match="too old to set thinking_level"):
        g._config("system")


def test_gemini_missing_key_gives_clear_message(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="GEMINI_API_KEY"):
        llm.GeminiLLM({"model": "fake"})


# ---------- step 0 pre-flight ----------

def test_preflight_courtlistener_passes_on_healthy_api():
    check = load_step("00_check_setup.py")
    results = check.check_courtlistener(load_config(), FakeCourtListener(n_cases=40))
    statuses = {name: status for status, name, _ in results}
    assert "FAIL" not in statuses.values()
    assert statuses["Opinion text download"] == "PASS"
    assert statuses["CourtListener search"] == "WARN"   # 40 cases is fewer than needed


def test_preflight_catches_date_filter_and_wrong_court():
    check = load_step("00_check_setup.py")
    cfg = load_config()
    bad_dates = check.check_courtlistener(cfg, FakeCourtListener(bad_dates=True))
    assert ("FAIL", "CourtListener date filter") in [(s, n) for s, n, _ in bad_dates]
    no_court = check.check_courtlistener(cfg, FakeCourtListener(missing_court=True))
    assert no_court[0][:2] == ("FAIL", "CourtListener court ID")


def test_preflight_gemini():
    check = load_step("00_check_setup.py")
    section = {"model": "fake", "requests_per_minute": 6000}
    ok = check.check_gemini(section, "Gemini", client=fake_client(["OK"]))
    assert [s for s, _, _ in ok] == ["PASS", "PASS"]
    missing = check.check_gemini(section, "Gemini", client=fake_client(missing=True))
    assert missing[0][0] == "FAIL" and "not found" in missing[0][2]
    key = check.explain_gemini_error(api_error(400, "API key not valid"), "fake")
    assert "API key rejected" in key
    offline = check.explain_gemini_error(OSError("Tunnel connection failed"), "fake")
    assert offline.startswith("could not connect")


def test_preflight_flags_models_without_free_tier(monkeypatch):
    check = load_step("00_check_setup.py")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    no_free = api_error(429, "Quota exceeded for metric free_tier_requests, limit: 0")
    res = check.check_gemini({"model": "fake", "requests_per_minute": 6000}, "Gemini",
                             client=fake_client([no_free, no_free]))
    assert res[-1][0] == "FAIL" and "no free tier" in res[-1][2]
    assert "Do not enable billing" in res[-1][2]


def test_run_stops_with_resume_message_on_quota(tmp_path, monkeypatch):
    """When the daily quota runs out mid-run, step 4 exits with a clear
    message and keeps the answers collected so far."""
    import subprocess
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    cfg["llm"]["provider"] = "mock"
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg))
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "data" / "benchmark").mkdir(parents=True)
    op = {"cluster_id": 1, "case_name": "A v B", "date_filed": "2026-06-01",
          "docket_number": "1", "court_id": "nyappdiv", "url": "u", "n_words": 500,
          "text": " ".join(["word"] * 500) + " ORDERED that the order is affirmed."}
    (tmp_path / "data" / "raw" / "opinions.jsonl").write_text(json.dumps(op) + "\n")
    (tmp_path / "data" / "benchmark" / "questions.csv").write_text(
        "question_id,question_type,names_case,question,gold_answer,gold_cluster_id,gold_passage\n"
        "Q01,factual,yes,What happened in A v B?,Affirmed.,1,ORDERED that the order is affirmed.\n"
        "Q02,holding,yes,What did A v B decide?,Affirmed.,1,ORDERED that the order is affirmed.\n")
    (tmp_path / "PREREGISTRATION.md").write_text("Status: FROZEN\n")
    subprocess.run([sys.executable, str(SRC / "02_build_index.py"), "--config", str(cfg_path)],
                   check=True, capture_output=True)

    run_step = load_step("04_run_conditions.py")
    calls = {"n": 0}
    real_generate = llm.MockLLM.generate

    def flaky(self, prompt, system=None, retries=1):
        calls["n"] += 1
        if calls["n"] == 3:
            raise api_error(429, "RESOURCE_EXHAUSTED")
        return real_generate(self, prompt, system)

    monkeypatch.setattr(llm.MockLLM, "generate", flaky)
    monkeypatch.setattr(sys, "argv", ["04", "--config", str(cfg_path)])
    with pytest.raises(SystemExit, match="rerun the same command"):
        run_step.main()
    saved = (tmp_path / "runs" / "answers.jsonl").read_text().splitlines()
    assert len(saved) == 2

    monkeypatch.setattr(llm.MockLLM, "generate", real_generate)
    run_step.main()   # resumes and finishes
    assert len((tmp_path / "runs" / "answers.jsonl").read_text().splitlines()) == 4


def test_load_env_reads_keys_without_overriding(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# comment\nTEST_A_KEY="abc"\nTEST_B_KEY=xyz\n\n')
    monkeypatch.delenv("TEST_A_KEY", raising=False)
    monkeypatch.setenv("TEST_B_KEY", "already set")
    load_env(env)
    assert os.environ["TEST_A_KEY"] == "abc"
    assert os.environ["TEST_B_KEY"] == "already set"
