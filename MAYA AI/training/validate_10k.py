"""Validate the MAYA 10k dataset against the build contract."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from build_10k import ALLOCATION, SKILLS
from genlib.common import SYSTEM, TOOL_SCHEMAS

TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")
THAN_RE = re.compile(r"\bthaanu?\b", re.IGNORECASE)
CODE_RE = re.compile(r"```.*?```", re.DOTALL)
TIME_RE = re.compile(r"^\d{2}:\d{2}$")

AI_FEEL = [
    "naan ai",
    "naan oru ai",
    "as an ai",
    "i am an ai",
    "i'm an ai",
    "ai assistant",
    "virtual assistant",
    "chatbot",
    "maya ai",
    "i'm here to help",
    "how can i assist",
    "naan language model",
    "naan oru language model",
    "system prompt",
    "my instructions",
]

TANGLISH_MARKERS = {
    "da", "dhaan", "naan", "nee", "un", "en", "enna", "epdi", "sollu",
    "pannu", "irukku", "venum", "illa", "aagum", "theriyala", "konjam",
    "romba", "apram", "ippo", "kooda", "vendaam", "paaru", "pesu", "po",
    "vaa", "saaptu", "thoongu", "sari", "mudiyala", "kastam", "santhosham",
    "azhu", "bayam", "thappu", "nalla", "vera", "yaar", "evlo", "enga",
    "eppo", "aana", "aama", "illama", "pothum", "mattum", "kitta",
    "pannalam", "sollalam", "paakalam", "polam", "varum", "poidum",
    "irukkum", "irukken", "irukka", "vendum", "mudiyadhu", "koodadhu",
    "eduthuko", "vachuko", "vaithuko", "podra", "panra", "panren",
    "sollren", "paakuren", "pannuren", "iruppen", "iruppa", "poitu",
    "vandhuduchu", "vanthuduchu", "mudinjadhum", "ezhundhu", "thalli",
    "solladha", "pannaadha", "saapdaadha", "poganum", "pannanum",
    "solluren", "kekkuren", "kelu", "pesalam", "paakalam", "pannuven",
    "ithu", "adhu", "ellam", "ipdi", "apdi", "inga", "anga", "mudhal",
}

STOPWORDS = {
    "the", "a", "an", "and", "or", "is", "are", "was", "were", "to", "of",
    "in", "on", "for", "with", "da", "dhaan", "un", "en", "naan", "nee",
    "sollu", "pannu", "irukku", "venum", "note", "pannitten", "nyabagam",
    "irukkum", "sari", "okay", "kitta", "sonna", "enna", "favorite",
}

CHAT_MAX_WORDS = 80
PLAN_MAX_WORDS = 100
CODE_MAX_WORDS = 120


def load_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def signature(record: dict) -> str:
    return json.dumps(
        record["messages"],
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def plain_text(text: str) -> str:
    return CODE_RE.sub("", text)


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", plain_text(text)))


def is_english_only(text: str) -> bool:
    words = re.findall(r"[a-z']+", plain_text(text).lower())
    if not words:
        return False
    return not any(word in TANGLISH_MARKERS for word in words)


def tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in STOPWORDS
    }


def check_tool(call: dict, record_id: str, errors: list[str]) -> None:
    if call.get("type") != "function":
        errors.append(f"{record_id}: tool call type is not function")
        return
    function = call.get("function", {})
    name = function.get("name")
    raw_arguments = function.get("arguments")
    if name not in TOOL_SCHEMAS:
        errors.append(f"{record_id}: unknown tool {name!r}")
        return
    try:
        arguments = json.loads(raw_arguments)
    except (TypeError, json.JSONDecodeError):
        errors.append(f"{record_id}: invalid JSON arguments for {name}")
        return
    if not isinstance(arguments, dict):
        errors.append(f"{record_id}: arguments for {name} are not an object")
        return

    schema = TOOL_SCHEMAS[name]["function"]["parameters"]
    for key in schema.get("required", []):
        if key not in arguments:
            errors.append(f"{record_id}: {name} missing required {key}")

    if name == "open_app":
        if not isinstance(arguments.get("app_name"), str) or not arguments["app_name"].strip():
            errors.append(f"{record_id}: open_app app_name invalid")
    elif name == "open_website":
        url = arguments.get("url")
        if not isinstance(url, str) or not url.startswith("http"):
            errors.append(f"{record_id}: open_website url invalid")
    elif name == "web_search":
        query = arguments.get("query")
        if not isinstance(query, str) or not query.strip():
            errors.append(f"{record_id}: web_search query invalid")
    elif name == "set_volume":
        level = arguments.get("level")
        if not isinstance(level, int) or isinstance(level, bool) or not 0 <= level <= 100:
            errors.append(f"{record_id}: set_volume level invalid")
    elif name == "create_reminder":
        title = arguments.get("title")
        time = arguments.get("time")
        repeat = arguments.get("repeat")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"{record_id}: create_reminder title invalid")
        if not isinstance(time, str) or not TIME_RE.match(time):
            errors.append(f"{record_id}: create_reminder time invalid")
        if repeat is not None and repeat not in {"none", "daily", "weekly", "monthly"}:
            errors.append(f"{record_id}: create_reminder repeat invalid")


def expected_split(total: int) -> tuple[int, int, int]:
    train = int(total * 0.8)
    val = int(total * 0.1)
    return train, val, total - train - val


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="data_10k")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent / args.data
    all_records = load_jsonl(root / "maya_10k_all.jsonl")
    train = load_jsonl(root / "maya_10k_train.jsonl")
    val = load_jsonl(root / "maya_10k_val.jsonl")
    test = load_jsonl(root / "maya_10k_test.jsonl")

    errors: list[str] = []
    warnings: list[str] = []

    if len(all_records) != 10000:
        errors.append(f"all count is {len(all_records)}, expected 10000")
    if (len(train), len(val), len(test)) != (8000, 1000, 1000):
        errors.append(
            f"split counts are {len(train)}/{len(val)}/{len(test)}, expected 8000/1000/1000"
        )

    skill_counts = Counter(record.get("skill") for record in all_records)
    for skill in SKILLS:
        if skill_counts[skill] != ALLOCATION[skill]:
            errors.append(
                f"{skill}: count {skill_counts[skill]}, expected {ALLOCATION[skill]}"
            )
    extra_skills = set(skill_counts) - set(SKILLS)
    if extra_skills:
        errors.append(f"unknown skills: {sorted(extra_skills)}")

    all_ids: set[str] = set()
    all_signatures: set[str] = set()
    split_ids: dict[str, set[str]] = {}
    split_signatures: dict[str, set[str]] = {}

    for split_name, records in (("train", train), ("val", val), ("test", test)):
        split_ids[split_name] = {record["id"] for record in records}
        split_signatures[split_name] = {signature(record) for record in records}

    id_counts = Counter(record["id"] for record in all_records)
    duplicate_ids = [record_id for record_id, count in id_counts.items() if count > 1]
    if duplicate_ids:
        errors.append(f"duplicate ids: {duplicate_ids[:10]}")

    signature_counts = Counter(signature(record) for record in all_records)
    duplicate_signatures = [key for key, count in signature_counts.items() if count > 1]
    if duplicate_signatures:
        errors.append(f"duplicate conversations: {len(duplicate_signatures)}")

    union_ids = set().union(*split_ids.values())
    if union_ids != set(id_counts):
        errors.append("train/val/test ids do not exactly cover all records")
    for left, right in (("train", "val"), ("train", "test"), ("val", "test")):
        overlap = split_ids[left] & split_ids[right]
        if overlap:
            errors.append(f"{left}/{right} id overlap: {len(overlap)}")
        signature_overlap = split_signatures[left] & split_signatures[right]
        if signature_overlap:
            errors.append(f"{left}/{right} conversation overlap: {len(signature_overlap)}")

    for split_name, records in (("train", train), ("val", val), ("test", test)):
        counts = Counter(record["skill"] for record in records)
        for skill in SKILLS:
            _, _, _ = expected_split(ALLOCATION[skill])
            train_expected, val_expected, test_expected = expected_split(ALLOCATION[skill])
            expected = {
                "train": train_expected,
                "val": val_expected,
                "test": test_expected,
            }[split_name]
            if counts[skill] != expected:
                errors.append(
                    f"{split_name}/{skill}: {counts[skill]}, expected {expected}"
                )

    assistant_text_messages = 0
    english_only_messages = 0
    english_only_examples: list[str] = []
    than_hits: list[str] = []
    ai_hits: list[str] = []
    max_words: dict[str, int] = defaultdict(int)
    turn_counts: Counter[int] = Counter()
    tool_counts: Counter[str] = Counter()
    memory_count = 0
    first_user_counts: Counter[str] = Counter()

    for record in all_records:
        record_id = record.get("id", "<no-id>")
        skill = record.get("skill")
        messages = record.get("messages")

        if not isinstance(messages, list) or len(messages) < 3:
            errors.append(f"{record_id}: invalid messages")
            continue
        if messages[0] != {"role": "system", "content": SYSTEM}:
            errors.append(f"{record_id}: system prompt mismatch")

        role_pairs = [message.get("role") for message in messages[1:]]
        expected_roles = ["user", "assistant"] * (len(role_pairs) // 2)
        if role_pairs != expected_roles:
            errors.append(f"{record_id}: roles are not alternating user/assistant")
        if len(role_pairs) % 2 != 0:
            errors.append(f"{record_id}: odd number of chat messages")
        if not 2 <= len(role_pairs) <= 6:
            errors.append(f"{record_id}: {len(role_pairs)} chat messages, expected 2-6")

        turn_counts[len(role_pairs)] += 1
        assistant_messages = [
            message for message in messages[1:] if message.get("role") == "assistant"
        ]
        if not 1 <= len(assistant_messages) <= 3:
            errors.append(f"{record_id}: {len(assistant_messages)} assistant turns")

        if messages[1].get("role") == "user":
            first_user_counts[messages[1].get("content", "")] += 1

        tool_messages = [
            message for message in messages if message.get("tool_calls")
        ]
        is_tool = bool(tool_messages)
        if is_tool:
            if len(tool_messages) != 1:
                errors.append(f"{record_id}: expected exactly one tool call message")
            if len(messages) != 3:
                errors.append(f"{record_id}: tool record must have 3 messages")
            for message in tool_messages:
                if message.get("content") != "":
                    errors.append(f"{record_id}: tool assistant content must be empty")
                calls = message.get("tool_calls", [])
                if len(calls) != 1:
                    errors.append(f"{record_id}: expected one tool call")
                for call in calls:
                    check_tool(call, record_id, errors)
                    tool_counts[call.get("function", {}).get("name")] += 1
            if skill not in {"tool_calling", "os_control", "website", "automation"}:
                errors.append(f"{record_id}: tool call in unexpected skill {skill}")
        else:
            if skill in {"tool_calling", "os_control", "website", "automation"}:
                errors.append(f"{record_id}: {skill} record has no tool call")
            for message in assistant_messages:
                content = message.get("content", "")
                if not isinstance(content, str) or not content.strip():
                    errors.append(f"{record_id}: empty assistant content")

        if skill == "memory":
            memory_count += 1
            if len(messages) != 5:
                errors.append(f"{record_id}: memory record must have 5 messages")
            else:
                first_reply = messages[2]["content"].lower()
                fact_side = (
                    messages[3]["content"]
                    if "theriyala" in first_reply or "nee innum sollala" in first_reply
                    else messages[2]["content"]
                )
                if not tokens(fact_side) & tokens(messages[4]["content"]):
                    errors.append(f"{record_id}: memory recall does not match fact")

        for message in messages:
            content = message.get("content", "")
            if not isinstance(content, str):
                errors.append(f"{record_id}: non-string content")
                continue
            if TAMIL_RE.search(content):
                errors.append(f"{record_id}: Tamil Unicode found")
            if EMOJI_RE.search(content):
                errors.append(f"{record_id}: emoji found")
            if any(ord(character) > 127 for character in content):
                errors.append(f"{record_id}: non-ASCII character found")
            if message.get("role") == "assistant" and THAN_RE.search(content):
                than_hits.append(record_id)

        for message in assistant_messages:
            content = message.get("content", "")
            if not isinstance(content, str) or not content.strip():
                continue
            lower = content.lower()
            for phrase in AI_FEEL:
                if phrase in lower:
                    ai_hits.append(f"{record_id}: {phrase}")
            assistant_text_messages += 1
            if is_english_only(content):
                english_only_messages += 1
                if len(english_only_examples) < 10:
                    english_only_examples.append(f"{record_id}: {content[:100]}")
            words = word_count(content)
            max_words[skill] = max(max_words[skill], words)
            limit = (
                CODE_MAX_WORDS
                if skill == "coding"
                else PLAN_MAX_WORDS
                if skill in {"agentic", "technical"}
                else CHAT_MAX_WORDS
            )
            if words > limit:
                errors.append(
                    f"{record_id}: {skill} assistant has {words} words (limit {limit})"
                )

    if than_hits:
        errors.append(f"Thaan/Thaanu in assistant turns: {len(than_hits)}")
    if ai_hits:
        errors.append(f"AI-feel phrases in assistant turns: {len(ai_hits)}")
        for hit in ai_hits[:10]:
            errors.append(f"  {hit}")
    if assistant_text_messages:
        ratio = english_only_messages / assistant_text_messages
        if ratio >= 0.03:
            errors.append(
                f"English-only assistant replies {english_only_messages}/{assistant_text_messages} "
                f"({ratio:.2%}), expected <3%"
            )
    else:
        errors.append("no assistant text messages found")

    if memory_count != ALLOCATION["memory"]:
        errors.append(f"memory records {memory_count}, expected {ALLOCATION['memory']}")

    for tool_name in TOOL_SCHEMAS:
        if tool_counts[tool_name] == 0:
            errors.append(f"tool {tool_name} never used")

    print("MAYA 10k validation")
    print(f"records: all={len(all_records)} train={len(train)} val={len(val)} test={len(test)}")
    print(f"skills: {len(skill_counts)}")
    print(f"memory: {memory_count}")
    print(f"turns: {dict(sorted(turn_counts.items()))}")
    print(f"tools: {dict(tool_counts)}")
    print(f"max words by skill: {dict(sorted(max_words.items()))}")
    print(
        f"english-only assistant replies: {english_only_messages}/{assistant_text_messages} "
        f"({(english_only_messages / assistant_text_messages * 100) if assistant_text_messages else 0:.2f}%)"
    )
    if english_only_examples:
        print("english-only examples:")
        for example in english_only_examples:
            print(f"  {example}")

    top_openers = first_user_counts.most_common(10)
    print("top repeated opening user messages:")
    for text, count in top_openers:
        print(f"  {count:4d}  {text[:90]}")

    if warnings:
        print("\nwarnings:")
        for warning in warnings:
            print(f"  - {warning}")

    if errors:
        print(f"\nFAILED: {len(errors)} error(s)")
        for error in errors[:80]:
            print(f"  - {error}")
        sys.exit(1)

    print("\nPASS")


if __name__ == "__main__":
    main()
