"""Organizer-only issue review. Decisions can never replace gold labels or reader results."""

import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from .catalog import ROOT
from .grade import _unique
from .report import digest_of

FORM = "m2m-adjudication-1"
REASONS = {
    "readable": "Readable on review",
    "ambiguity": "Motion is ambiguous",
    "variation": "Language variant or alternative translation",
    "visibility": "Occlusion, framing or image quality",
    "performance": "Recording deviates from instructions",
    "reference": "Check prompt or reference",
    "unclear": "Further review needed",
}
ACTIONS = {
    "keep": "Keep and document the disagreement",
    "repeat": "Record again and repeat blind reading",
    "revise": "Revise the task or scoring rules in the next version",
    "consult": "Ask a fluent user to review",
}
TEMPLATES = Path(__file__).with_name("templates")
PAGE = "adjudicate.html"
MARKER = "<!doctype html>\n<!-- m2m private adjudication -->"


def decisions(file, key, issues):
    if file is None:
        return {}
    if file.is_symlink() or not file.is_file() or file.stat().st_size > 1_000_000:
        raise ValueError("Expected an adjudication JSON file")
    doc = json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (
        not isinstance(doc, dict)
        or set(doc) != {"version", "round", "decisions"}
        or doc["version"] != FORM
        or doc["round"] != key
        or not isinstance(doc["decisions"], dict)
    ):
        raise ValueError("Adjudication does not match these inputs, reader assignments and returns")
    for name, item in doc["decisions"].items():
        if (
            name not in issues
            or not isinstance(item, dict)
            or set(item) != {"reason", "action"}
            or not isinstance(item["reason"], str)
            or item["reason"] not in REASONS
            or not isinstance(item["action"], str)
            or item["action"] not in ACTIONS
        ):
            raise ValueError("Invalid or out-of-scope adjudication choice")
    return doc["decisions"]


def issues_for(cases, analysis, flags):
    issues = {r["task"]: r.copy() for group in analysis.values() for r in group["review"]}
    for family, rows in cases.items():
        for name, row in rows.items():
            if name in flags:
                issues.setdefault(
                    name,
                    {
                        "mode": row["mode"],
                        "take": row["take"],
                        "task": name,
                        "reason": "screen",
                        "correct": 3,
                        "abstained": 0,
                        "noted": 0,
                    },
                )
            if name in issues:
                issues[name].update(family=family, **flags.get(name, {"flags": [], "moments": []}))
    return dict(sorted(issues.items()))


def write_view(study, payload):
    file = study / PAGE
    if file.is_symlink() or (file.exists() and not file.read_text().startswith(MARKER)):
        raise ValueError("Will not replace an unrelated adjudication file")
    raw = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    html = (
        (TEMPLATES / PAGE)
        .read_text()
        .replace("@@STYLE@@", (TEMPLATES / "field.css").read_text())
        .replace("@@CONTROLS@@", (TEMPLATES / "moments.js").read_text())
        .replace("@@DATA@@", raw)
    )
    if not html.startswith(MARKER):
        raise ValueError("Invalid adjudication template")
    with tempfile.TemporaryDirectory(dir=study) as temp:
        page = Path(temp) / PAGE
        page.write_text(html, encoding="utf-8")
        page.chmod(0o600)
        page.replace(file)


def review(study, report, cases, flags, media_suite, *, file=None, desk=False):
    if not report["ready"]:
        raise ValueError("Adjudication requires a complete independent panel")
    issues = issues_for(cases, report["analysis"], flags)
    key = digest_of(
        {
            "version": FORM,
            "study": report["study"],
            "returns": report["returns_sha256"],
            "roster": report["roster_sha256"],
            "receipt": report.get("intake", {}).get("receipt_sha256"),
            **({"assignment": report["assignment"]["sha256"]} if "assignment" in report else {}),
            **({"development": report["development"]} if "development" in report else {}),
            "issues": issues,
        }
    )
    entries = decisions(file, key, issues)
    n = len(entries)
    result = {
        "round": key,
        "issues": len(issues),
        "reviewed": n,
        "pending": len(issues) - n,
        "reasons": dict(Counter(d["reason"] for d in entries.values())),
        "actions": dict(Counter(d["action"] for d in entries.values())),
        "decisions_sha256": digest_of(entries),
    }
    if desk:
        for name, issue in issues.items():
            family = issue["family"]
            rows = cases[family]
            row = rows[name]
            suite = media_suite or ROOT / f"tasks-{family}" / report["split"]
            nearby = []
            for other, r in rows.items():
                if r["pair"] != row["pair"] or r["mode"] != row["mode"]:
                    continue
                path = suite / other / "environment/input.mp4"
                url = quote(os.path.relpath(path.resolve(), study.resolve()))
                nearby.append(
                    {
                        "current": other == name,
                        "moments": flags.get(other, {}).get("moments", []),
                        "side": r["side"],
                        "take": r["take"],
                        "url": url,
                        "text": r["text"],
                        "sha256": r["sha256"],
                    }
                )
            issue["clips"] = sorted(nearby, key=lambda x: (not x["current"], x["take"], x["side"]))
        write_view(
            study,
            {
                "version": FORM,
                "round": key,
                "decisions": entries,
                "issues": list(issues.values()),
                "reasons": REASONS,
                "actions": ACTIONS,
            },
        )
    return result
