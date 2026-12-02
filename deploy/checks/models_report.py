"""
deploy/checks/models_report.py: the `models` issue body, from the API's /health/models.

When Google retires a model, its calls answer 404: the API skips it for the next model in
the list and keeps answering (core/fallback.py), so nothing looks down. This turns that
state into an issue: which configured models are gone, the configured order, and the models
Google offers that aren't configured, with the fix. Standard library only:

    python3 deploy/checks/models_report.py https://api.eldenpath.seifdouida.me

Prints the issue body when a configured model is gone, nothing when none is (exit 0 both
ways; the uptime workflow opens or closes the issue). Exit 1 = the API couldn't be read;
exit 2 = the API predates /health/models (a rollback): the workflow skips the check.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from collections.abc import Callable

Transport = Callable[[str, float], tuple[int, bytes]]

MODELS_DOC = "https://ai.google.dev/gemini-api/docs/models"
DEPRECATIONS_DOC = "https://ai.google.dev/gemini-api/docs/deprecations"


def urllib_transport(url: str, timeout: float) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _ids(ids) -> str:
    return ", ".join(f"`{i}`" for i in ids)


def build_body(report: dict) -> str:
    gone: dict = report["gone"]
    if not gone:
        return ""
    roles: dict[str, list[str]] = {}  # role -> model ids, in configured order
    for tier in report.get("tiers", []):
        role, _, model = tier.partition(":")
        roles.setdefault(role, []).append(model)

    lines = [
        "Google answered 404/410 (retired or renamed) for these configured models. Requests "
        "skip them for the next model in the list, so the site still answers, and retry each "
        "once an hour.",
        "",
        "| Model | Used as | Gone since (UTC) |",
        "| --- | --- | --- |",
    ]
    for model, info in sorted(gone.items()):
        used = ", ".join(r for r, models in roles.items() if model in models) or "?"
        lines.append(f"| `{model}` | {used} | {info.get('since', '?')} |")

    lines += ["", "**Configured order**", ""]
    lines += [f"- {role}: {_ids(models)}" for role, models in roles.items()]

    lines += ["", "**Models Google offers that are not configured**", ""]
    if "candidates" in report:
        by_kind: dict[str, list[str]] = {}
        for m in report["candidates"]:
            by_kind.setdefault(m["kind"], []).append(f"`{m['id']}` ({m['display_name']})")
        for kind, label in (("text", "Text (GEN/ROUTER_TIER_ORDER)"), ("decision", "Decision")):
            lines.append(f"- {label}: {', '.join(by_kind.get(kind, [])) or 'none'}")
    else:
        lines.append(f"Not available: {report.get('candidates_error', 'unknown error')}.")
    lines += ["", f"Docs: {MODELS_DOC}, shutdown dates: {DEPRECATIONS_DOC}"]

    lines += [
        "",
        "**Fix**",
        "",
        "1. Pick replacements. Try one locally first: from `backend/`, "
        '`$env:GEN_TIER_ORDER="<model id>"; uv run python -m core.llm` (a new model family '
        "may need its entry in `thinking_kwargs`, `backend/core/llm.py`).",
        "2. On the VM, in `/opt/elden-path/.env`: `GEN_TIER_ORDER` / `ROUTER_TIER_ORDER` "
        "(comma-separated model ids, without the gone ones) or `DECISION_MODEL`. Then "
        "`deploy/host/deploy.sh <current sha>` (the running one is `API_TAG` in `.env`, "
        "without `sha-`).",
        "3. In a PR, the same change to the defaults in `backend/core/llm.py` "
        "(`_DEFAULT_GEN_ORDER`, `_DEFAULT_ROUTER_ORDER`, `DECISION_MODEL`), so a deploy "
        "without those variables doesn't bring the gone models back.",
        "",
        "This issue closes on the first uptime run where no configured model is gone.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None, transport: Transport = urllib_transport) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("api_url", help="e.g. https://api.eldenpath.seifdouida.me")
    ap.add_argument("--timeout", type=float, default=30.0)
    args = ap.parse_args(argv)

    url = args.api_url.rstrip("/") + "/health/models"
    try:
        status, raw = transport(url, args.timeout)
    except OSError as e:
        print(f"{url}: unreachable ({e})", file=sys.stderr)
        return 1
    if status == 404:
        print(f"{url}: the API has no /health/models (older deploy): skipped", file=sys.stderr)
        return 2
    if status != 200:
        print(f"{url}: HTTP {status}", file=sys.stderr)
        return 1
    try:
        report = json.loads(raw)
    except ValueError:
        report = None
    if not isinstance(report, dict) or not isinstance(report.get("gone"), dict):
        print(f"{url}: unexpected answer: {raw[:200]!r}", file=sys.stderr)
        return 1

    body = build_body(report)
    if body:
        sys.stdout.write(body)
        print(f"{len(report['gone'])} configured model(s) gone", file=sys.stderr)
    else:
        print("no configured model is gone", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
