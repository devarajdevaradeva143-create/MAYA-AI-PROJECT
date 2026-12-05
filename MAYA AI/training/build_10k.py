"""Build the MAYA 10k Tanglish SFT dataset.

Usage:
    python build_10k.py
    python build_10k.py --out data_10k --seed 42
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from genlib import (
    agentic,
    english,
    friendly,
    logic_coding,
    memory,
    security,
    tanglish,
    technical_general,
    tools,
)
from genlib.common import ALL_TOOL_SCHEMAS, PREFIX, SYSTEM

ALLOCATION = {
    "english": 350,
    "tanglish": 2000,
    "friendly": 1000,
    "daily": 1400,
    "personality": 700,
    "tool_calling": 600,
    "logic": 300,
    "coding": 400,
    "technical": 400,
    "general": 300,
    "agentic": 300,
    "automation": 300,
    "website": 300,
    "os_control": 400,
    "security": 450,
    "memory": 800,
}

SKILLS = list(ALLOCATION)

GENERATORS = {
    "english": english.english_samples,
    "tanglish": tanglish.tanglish_conversations,
    "friendly": friendly.friendly_conversations,
    "daily": tanglish.daily_conversations,
    "personality": friendly.personality_conversations,
    "tool_calling": tools.tool_calling_samples,
    "logic": logic_coding.logic_samples,
    "coding": logic_coding.coding_samples,
    "technical": technical_general.technical_samples,
    "general": technical_general.general_samples,
    "agentic": agentic.agentic_samples,
    "automation": tools.automation_samples,
    "website": tools.website_samples,
    "os_control": tools.os_control_samples,
    "security": security.security_samples,
    "memory": memory.memory_samples,
}


def signature(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def collect(skill: str, allocation: int, seed: int) -> list[dict]:
    generator = GENERATORS[skill]
    requested = max(allocation * 2, allocation + 100)
    seen: set[str] = set()
    unique: list[dict] = []
    for sample in generator(requested):
        key = signature(sample)
        if key in seen:
            continue
        seen.add(key)
        unique.append(sample)
    if len(unique) < allocation:
        raise RuntimeError(
            f"{skill}: only {len(unique)} unique samples, need {allocation}"
        )
    rng = random.Random(f"{seed}:{skill}")
    rng.shuffle(unique)
    return unique[:allocation]


def to_record(sample: dict, skill: str, record_id: str) -> dict:
    messages: list[dict] = [{"role": "system", "content": SYSTEM}]
    kind = sample["kind"]

    if kind == "text":
        turns = [(sample["user"], sample["assistant"])]
    elif kind in {"conversation", "memory"}:
        turns = sample["turns"]
    elif kind == "tool":
        turns = []
    else:
        raise ValueError(f"unknown sample kind: {kind}")

    for user, assistant in turns:
        messages.append({"role": "user", "content": user})
        messages.append({"role": "assistant", "content": assistant})

    if kind == "tool":
        arguments = json.dumps(
            sample["args"],
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        messages.append({"role": "user", "content": sample["user"]})
        messages.append(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": f"call_{record_id}",
                        "type": "function",
                        "function": {
                            "name": sample["tool"],
                            "arguments": arguments,
                        },
                    }
                ],
            }
        )

    return {"id": record_id, "skill": skill, "messages": messages}


def build(seed: int) -> tuple[list[dict], dict]:
    records: list[dict] = []
    per_skill: dict[str, list[dict]] = {}

    for skill in SKILLS:
        samples = collect(skill, ALLOCATION[skill], seed)
        skill_records = [
            to_record(sample, skill, f"{PREFIX[skill]}_{index:05d}")
            for index, sample in enumerate(samples, start=1)
        ]
        per_skill[skill] = skill_records
        records.extend(skill_records)

    if len(records) != 10000:
        raise RuntimeError(f"expected 10000 records, got {len(records)}")

    train: list[dict] = []
    val: list[dict] = []
    test: list[dict] = []
    skill_split: dict[str, dict[str, int]] = {}

    for skill in SKILLS:
        skill_records = per_skill[skill]
        total = len(skill_records)
        n_train = int(total * 0.8)
        n_val = int(total * 0.1)
        n_test = total - n_train - n_val
        train.extend(skill_records[:n_train])
        val.extend(skill_records[n_train : n_train + n_val])
        test.extend(skill_records[n_train + n_val :])
        skill_split[skill] = {
            "total": total,
            "train": n_train,
            "val": n_val,
            "test": n_test,
        }

    if (len(train), len(val), len(test)) != (8000, 1000, 1000):
        raise RuntimeError(
            f"bad split: train={len(train)} val={len(val)} test={len(test)}"
        )

    rng = random.Random(seed)
    rng.shuffle(train)
    rng.shuffle(val)
    rng.shuffle(test)

    tool_counts: Counter[str] = Counter()
    turn_counts: Counter[int] = Counter()
    for record in records:
        messages = record["messages"]
        turn_counts[len(messages) - 1] += 1
        for message in messages:
            for call in message.get("tool_calls", []):
                tool_counts[call["function"]["name"]] += 1

    stats = {
        "total": len(records),
        "seed": seed,
        "allocation": ALLOCATION,
        "split": {"train": len(train), "val": len(val), "test": len(test)},
        "per_skill": skill_split,
        "turn_counts": {str(key): value for key, value in sorted(turn_counts.items())},
        "tool_counts": dict(tool_counts),
    }
    return train + val + test, {"stats": stats, "train": train, "val": val, "test": test}


def write_jsonl(path: Path, records: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data_10k")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    output = Path(__file__).resolve().parent / args.out
    output.mkdir(parents=True, exist_ok=True)

    all_records, parts = build(args.seed)

    write_jsonl(output / "maya_10k_all.jsonl", all_records)
    write_jsonl(output / "maya_10k_train.jsonl", parts["train"])
    write_jsonl(output / "maya_10k_val.jsonl", parts["val"])
    write_jsonl(output / "maya_10k_test.jsonl", parts["test"])
    (output / "tools.json").write_text(
        json.dumps(ALL_TOOL_SCHEMAS, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (output / "stats.json").write_text(
        json.dumps(parts["stats"], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(json.dumps(parts["stats"], indent=2, ensure_ascii=False))
    print(f"\nWrote {len(all_records)} records to {output}")


if __name__ == "__main__":
    main()
