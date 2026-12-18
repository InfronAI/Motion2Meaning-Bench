"""Adapter observations only. No authorization headers, raw prompts, code or tool output."""

import hashlib
import json
import re

ADAPTER_VERSION = "0.4.0"
LOGGED_AGENTS = {
    "m2m-native",
    "m2m-board",
    "m2m-trace",
    "m2m-trace-examples",
    "m2m-board-left-control",
    "m2m-react",
}


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def observed(transport, request, response, schema):
    return {
        "transport": transport,
        "schema_requested": schema,
        "request_sha256": fingerprint(request),
        "response_sha256": fingerprint(response),
    }


def checked_calls(calls):
    """Validate an optional v0.4 event log before it may appear in a report."""
    if not isinstance(calls, list) or not 1 <= len(calls) <= 3:
        raise ValueError("Expected one to three adapter calls")
    required = {"transport", "schema_requested", "request_sha256", "response_sha256"}
    optional = {"action", "code_sha256", "observation_sha256", "image_sha256", "exit_code"}
    for call in calls:
        if (
            not isinstance(call, dict)
            or not required <= call.keys() <= required | optional
            or call["transport"] not in ("http", "agy")
            or type(call["schema_requested"]) is not bool
        ):
            raise ValueError("Invalid adapter metadata")
        if "action" in call and call["action"] not in ("python", "submit", "invalid"):
            raise ValueError("Unexpected tool action")
        if "exit_code" in call and type(call["exit_code"]) is not int:
            raise ValueError("Expected integer exit code")
        for key in call:
            if key.endswith("_sha256") and (
                not isinstance(call[key], str) or not re.fullmatch("[a-f0-9]{64}", call[key])
            ):
                raise ValueError("Invalid call digest")
    if len({(c["transport"], c["schema_requested"]) for c in calls}) != 1:
        raise ValueError("Mixed inference protocol")
    return [dict(c) for c in calls]


def trial_protocol(trial):
    """Reconcile each successful adapter turn with the submitted artifact if possible."""
    meta = trial["metadata"]
    if "calls" not in meta:
        if trial["agent"] in LOGGED_AGENTS and trial["version"] == ADAPTER_VERSION:
            raise ValueError("Missing adapter call log")
        return None
    calls = checked_calls(meta["calls"])
    if trial["agent"] == "m2m-react":
        react = meta.get("react", {})
        if len(calls) != react.get("turns") or any("action" not in c for c in calls):
            raise ValueError("Call count or actions differ from declared turns")
        tools = 0
        for i, call in enumerate(calls):
            executed = call["action"] == "python" and i < len(calls) - 1
            fields = {"code_sha256", "exit_code", "observation_sha256"}
            if executed:
                if not fields <= call.keys():
                    raise ValueError("Incomplete Python observation")
                tools += 1
            elif (fields | {"image_sha256"}) & call.keys():
                raise ValueError("Observation without a tool invocation")
        if react.get("exec_calls") != 2 + tools or meta.get("image_requests") != (
            1 + sum("image_sha256" in c for c in calls)
        ):
            raise ValueError("Tool observations disagree with declared counts")
    else:
        if len(calls) != 1 or "react" in meta or len(calls[0]) != 4:
            raise ValueError("Expected exactly one non-interactive model call")
        if (
            "answer" in trial
            and not trial.get("truncated")
            and calls[0]["response_sha256"] != fingerprint(trial["answer"])
        ):
            raise ValueError("Adapter response differs from submitted answer")
    return calls[0]["transport"], calls[0]["schema_requested"]
