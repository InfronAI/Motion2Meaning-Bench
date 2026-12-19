"""Model-facing text for the versioned one-call baselines."""

import json
import re
from pathlib import Path

from .scenes import EXAMPLES, example, response_guide


def model_prompt(instruction):
    """Keep the answer format but remove file operations for API calls."""
    prompt = instruction.partition("## File delivery")[0].strip()
    marker = re.search(r"Use `/app/response-([a-z0-9-]+)\.json` for an unrelated format example and any fixed vocabulary\.", prompt)
    if marker:
        guide = json.dumps(response_guide(marker[1]), ensure_ascii=False, separators=(",", ":"))
        prompt = prompt.replace(marker[0], "Public format example and vocabulary\n" + guide)
    if "```json" in prompt or marker:
        prompt = prompt.replace("```json\n", "").replace("\n```", "")
        prompt += "\n\nReturn one line of JSON starting with { and ending with }. Omit unstated fields."
    return prompt


def trace_prompt(prompt):
    return (
        "The image reconstructs pen strokes frame by frame. Transcribe the Simplified Chinese "
        "message from left to right and top to bottom.\n\n" + prompt
    )


def examples_prompt():
    template = (Path(__file__).with_name("templates") / "trace-examples.txt").read_text()
    rows = [json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in EXAMPLES["trace"]]
    return template.replace("{examples}", "\n".join(rows)).strip()


def uses_trace(prompt):
    return "inkless writing" in prompt and "orange tip" in prompt


def stylus_tool(prompt):
    if "unmarked synthetic inkless writing" in prompt:
        return "kinematics.py"
    if uses_trace(prompt) or "synthetic inkless writing" in prompt:
        return "trace.py"
    return None


def board_prompt(prompt):
    if uses_trace(prompt):
        note = (
            "Choose the matching character from the fixed vocabulary."
            if "fixed vocabulary" in prompt else "Read the Chinese digits."
        )
        return "The image shows the reconstructed pen trace. " + note + "\n\n" + prompt
    note = (
        "The 4 by 4 contact sheet shows 16 equally spaced frames of one silent video. "
        "Read left to right and top to bottom. Give a single answer for all frames."
    )
    if "Lip-read" in prompt:
        note += " Transcribe the speech without describing the movement of the lips."
    if "Taiwan Sign Language" in prompt:
        note += " For Taiwan Sign Language numbers, consider handshape and orientation."
    if "Chinese National Sign Language" in prompt:
        note += " Consider relative position, motion and handshape."
        if "sparse frames" in prompt:
            note += " Adjacent tiles may repeat the same frame."
    if "touchless gesture" in prompt:
        note += " Track the palm center and changes in handshape before and after the motion."
    return note + "\n\n" + prompt


def left_control(prompt):
    """Mirror the direction in both fields of the gesture example."""
    from .provenance import records

    prior = records("control-evidence.json")["gesture"]
    if prompt.count(prior["right"]) == 1:
        return prompt.replace(prior["right"], prior["left"])
    original = example("gesture-v1")
    if prompt.count(original) != 1 or "touchless gesture" not in prompt:
        raise ValueError("Expected the public gesture format example")
    return prompt.replace(original, example("gesture-left"))


def replay_prompt(name, instruction):
    prompt = model_prompt(instruction)
    if name == "m2m-trace":
        return trace_prompt(prompt)
    if name == "m2m-trace-examples":
        return examples_prompt()
    if name == "m2m-native":
        return prompt
    if name == "m2m-board":
        return board_prompt(prompt)
    if name == "m2m-board-left-control":
        return board_prompt(left_control(prompt))
    return None
