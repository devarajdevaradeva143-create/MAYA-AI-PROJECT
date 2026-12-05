"""Validate the MAYA 16-skill SFT dataset.

Run from the project root:
    python "MAYA AI/training/validate_dataset.py"

Checks:
- JSONL files parse and have the expected record counts.
- 16 skills, 10 samples each, unique ids.
- No Tamil Unicode (Roman-script Tanglish only) and ASCII-only text.
- Chat structure: system first, assistant last, user/assistant turns alternate.
- Tool samples carry a matching tool schema and valid JSON arguments.
- Memory samples have two user turns and two assistant turns.
- Train and validation splits are disjoint and cover every sample once.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALL_PATH = HERE / "maya_16skills_all.jsonl"
TRAIN_PATH = HERE / "maya_16skills_train.jsonl"
VAL_PATH = HERE / "maya_16skills_val.jsonl"
TOOLS_PATH = HERE / "tools.json"

EXPECTED_SKILLS = {
    "english",
    "tanglish",
    "friendly",
    "daily",
    "personality",
    "tool_calling",
    "logic",
    "coding",
    "technical",
    "general",
    "agentic",
    "automation",
    "website",
    "os_control",
    "security",
    "memory",
}
KNOWN_TOOLS = {"open_app", "open_website", "create_reminder", "web_search", "set_volume"}
TAMIL = re.compile(r"[\u0B80-\u0BFF]")


def load_jsonl(path: Path, errors: list[str]) -> list[dict]:
    if not path.exists():
        errors.append(f"missing file: {path.name}")
        return []
    records: list[dict] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name}:{line_no}: invalid JSON ({exc})")
            continue
        if not isinstance(record, dict):
            errors.append(f"{path.name}:{line_no}: record is not an object")
            continue
        records.append(record)
    return records


def check_record(record: dict, errors: list[str]) -> None:
    rid = record.get("id", "?")
    skill = record.get("skill")
    messages = record.get("messages")

    if skill not in EXPECTED_SKILLS:
        errors.append(f"{rid}: unknown skill {skill!r}")
    if not isinstance(messages, list) or len(messages) < 3:
        errors.append(f"{rid}: messages must be a list of at least 3 turns")
        return

    roles = [message.get("role") for message in messages]
    if roles[0] != "system":
        errors.append(f"{rid}: first message must be system")
    if roles[-1] != "assistant":
        errors.append(f"{rid}: last message must be assistant")
    if roles[1:] != ["user", "assistant"] * ((len(roles) - 1) // 2):
        errors.append(f"{rid}: user/assistant turns must alternate")

    for index, message in enumerate(messages):
        content = message.get("content", "")
        if not isinstance(content, str):
            errors.append(f"{rid}: message {index} content is not a string")
            continue
        if TAMIL.search(content):
            errors.append(f"{rid}: Tamil Unicode found in message {index}")
        if any(ord(char) > 127 for char in content):
            errors.append(f"{rid}: non-ASCII character in message {index}")

    tool_calls = messages[-1].get("tool_calls") or []
    if skill in {"tool_calling", "automation", "website", "os_control"} and not tool_calls:
        errors.append(f"{rid}: tool skill sample has no tool call")
    if tool_calls:
        if skill not in {"tool_calling", "automation", "website", "os_control"}:
            errors.append(f"{rid}: tool_calls found in non-tool skill {skill}")
        if len(tool_calls) != 1:
            errors.append(f"{rid}: expected exactly one tool call")
        call = tool_calls[0]
        function = call.get("function") or {}
        name = function.get("name")
        if name not in KNOWN_TOOLS:
            errors.append(f"{rid}: unknown tool {name!r}")
        try:
            json.loads(function.get("arguments") or "")
        except json.JSONDecodeError:
            errors.append(f"{rid}: tool arguments are not valid JSON")
        schemas = record.get("tools") or []
        schema_names = {
            (schema.get("function") or {}).get("name") for schema in schemas
        }
        if schema_names != KNOWN_TOOLS:
            errors.append(f"{rid}: tools schema set is incomplete")
        if name not in schema_names:
            errors.append(f"{rid}: tools schema is missing tool call {name!r}")

    if skill == "memory":
        if len(messages) != 5:
            errors.append(f"{rid}: memory sample must have 5 messages")
        if roles.count("user") != 2 or roles.count("assistant") != 2:
            errors.append(f"{rid}: memory sample needs two user and two assistant turns")


def main() -> int:
    errors: list[str] = []
    all_records = load_jsonl(ALL_PATH, errors)
    train = load_jsonl(TRAIN_PATH, errors)
    val = load_jsonl(VAL_PATH, errors)

    if len(all_records) != 160:
        errors.append(f"all: expected 160 records, got {len(all_records)}")
    if len(train) != 144:
        errors.append(f"train: expected 144 records, got {len(train)}")
    if len(val) != 16:
        errors.append(f"val: expected 16 records, got {len(val)}")

    all_ids = [record.get("id") for record in all_records]
    if len(all_ids) != len(set(all_ids)):
        errors.append("all: duplicate ids found")

    train_ids = {record.get("id") for record in train}
    val_ids = {record.get("id") for record in val}
    if train_ids & val_ids:
        errors.append("train/val: ids overlap")
    if train_ids | val_ids != set(all_ids):
        errors.append("train/val: split does not cover every sample")

    skill_counts = Counter(record.get("skill") for record in all_records)
    for skill in sorted(EXPECTED_SKILLS):
        if skill_counts.get(skill) != 10:
            errors.append(f"{skill}: expected 10 samples, got {skill_counts.get(skill, 0)}")

    for record in all_records:
        check_record(record, errors)

    if not TOOLS_PATH.exists():
        errors.append("missing file: tools.json")
    else:
        try:
            schemas = json.loads(TOOLS_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            errors.append("tools.json: invalid JSON")
        else:
            if set(schemas) != KNOWN_TOOLS:
                errors.append("tools.json: tool set does not match the known tools")

    tool_counts = Counter()
    for record in all_records:
        for call in record["messages"][-1].get("tool_calls") or []:
            tool_counts[call["function"]["name"]] += 1

    print("MAYA 16-skill dataset validation")
    print(f"  all:   {len(all_records)}")
    print(f"  train: {len(train)}")
    print(f"  val:   {len(val)}")
    print(f"  skills: {len(skill_counts)}")
    print("  tool calls:", dict(sorted(tool_counts.items())))

    if errors:
        print(f"\nFAILED: {len(errors)} issue(s)")
        for error in errors:
            print(" -", error)
        return 1

    print("\nOK: structure, language, splits, and tool samples are valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
