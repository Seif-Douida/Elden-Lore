"""
deploy/checks/canary.py — end-to-end canary for the public Elden Path API.

Asks a few fixed questions through the real API, exactly as the website does
(own anonymous visitor id, conversation + SSE chat), and checks each answer:
  - the stream ends with `done` and has no `error` event,
  - the expected wiki page is among the sources,
  - it took less than --max-seconds.
Conversations it creates are always deleted. Standard library only, so it runs
anywhere (GitHub Actions, the VM, a laptop):

    python deploy/checks/canary.py https://api.eldenpath.seifdouida.me

Exit code 0 = all passed, 1 = at least one failed (the workflow opens an issue).
Each run costs len(QUESTIONS) questions of the daily budget.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

# Covers the main paths: an item location, a boss's drops, an NPC's lore.
QUESTIONS = [
    {"question": "Where do I find the Moonveil katana?", "expect_source": "Moonveil"},
    {"question": "What does Starscourge Radahn drop?", "expect_source": "Radahn"},
    {"question": "Who is Ranni the Witch?", "expect_source": "Ranni"},
]

Transport = Callable[[str, str, dict, bytes | None, float], tuple[int, bytes]]


@dataclass
class Result:
    question: str
    ok: bool = True
    seconds: float = 0.0
    problems: list[str] = field(default_factory=list)


def urllib_transport(method, url, headers, body, timeout):
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for frame in text.replace("\r\n", "\n").split("\n\n"):
        name, data = None, None
        for line in frame.split("\n"):
            if line.startswith("event: "):
                name = line[len("event: ") :]
            elif line.startswith("data: "):
                data = line[len("data: ") :]
        if name:
            events.append((name, json.loads(data) if data else {}))
    return events


def _server_message(body: bytes) -> str:
    try:
        return json.loads(body)["error"]["message"]
    except Exception:
        return body[:200].decode("utf-8", "replace")


def _check_stream(body: bytes, expect_source: str) -> list[str]:
    problems = []
    events = parse_sse(body.decode("utf-8", "replace"))
    names = [name for name, _ in events]
    for name, data in events:
        if name == "error":
            problems.append(f"error event: {data.get('message', '')}")
    if "done" not in names:
        problems.append(f"no done event (got {names})")
    titles = [s.get("title", "") for n, d in events if n == "sources" for s in d.get("sources", [])]
    if not any(expect_source.lower() in t.lower() for t in titles):
        problems.append(f"expected source '{expect_source}' not in {titles}")
    return problems


def run_canary(
    base_url: str,
    questions: list[dict] = QUESTIONS,
    transport: Transport | None = None,
    clock: Callable[[], float] = time.monotonic,
    max_seconds: float = 90,
) -> list[Result]:
    transport = transport or urllib_transport
    base = base_url.rstrip("/")
    headers = {"Content-Type": "application/json", "X-Visitor-Id": str(uuid.uuid4())}
    results = []
    for q in questions:
        result = Result(question=q["question"])
        conv_id = None
        try:
            status, body = transport("POST", f"{base}/conversations", headers, b"{}", 30)
            if status != 200:
                message = _server_message(body)
                result.problems.append(f"create conversation: HTTP {status} {message}")
                continue
            conv_id = json.loads(body)["id"]
            start = clock()
            payload = json.dumps({"question": q["question"]}).encode()
            status, body = transport(
                "POST", f"{base}/conversations/{conv_id}/chat", headers, payload, max_seconds + 30
            )
            result.seconds = clock() - start
            if status != 200:
                result.problems.append(f"chat: HTTP {status} {_server_message(body)}")
            else:
                result.problems += _check_stream(body, q["expect_source"])
            if result.seconds > max_seconds:
                result.problems.append(f"too slow: {result.seconds:.1f}s > {max_seconds:.0f}s")
        except Exception as e:  # network errors, bad JSON: all are canary failures
            result.problems.append(f"{type(e).__name__}: {e}")
        finally:
            if conv_id is not None:
                try:
                    transport("DELETE", f"{base}/conversations/{conv_id}", headers, None, 30)
                except Exception as e:
                    result.problems.append(f"cleanup failed: {type(e).__name__}")
            result.ok = not result.problems
            results.append(result)
    return results


def main(
    argv: list[str] | None = None,
    transport: Transport | None = None,
    questions: list[dict] = QUESTIONS,
) -> int:
    ap = argparse.ArgumentParser(description="End-to-end canary for the Elden Path API.")
    ap.add_argument("base_url", help="e.g. https://api.eldenpath.seifdouida.me")
    ap.add_argument("--max-seconds", type=float, default=90)
    args = ap.parse_args(argv)

    results = run_canary(args.base_url, questions, transport, max_seconds=args.max_seconds)
    for r in results:
        verdict = "PASS" if r.ok else "FAIL"
        print(f"{verdict}  {r.seconds:5.1f}s  {r.question}")
        for p in r.problems:
            print(f"        - {p}")
    failed = sum(not r.ok for r in results)
    print(f"\n{len(results) - failed}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
