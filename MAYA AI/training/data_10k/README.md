# MAYA 10k Tanglish SFT Dataset

Maya is Deva's classmate and girlfriend. This dataset trains her to speak natural Tamil-English (Tanglish) in Roman script, with no AI/assistant identity and no Tamil Unicode.

## Files

| File | Records | Purpose |
|---|---:|---|
| `maya_10k_all.jsonl` | 10,000 | Full dataset |
| `maya_10k_train.jsonl` | 8,000 | Training split |
| `maya_10k_val.jsonl` | 1,000 | Validation split |
| `maya_10k_test.jsonl` | 1,000 | Test split |
| `tools.json` | 5 | Tool schemas used by tool-call samples |
| `stats.json` | - | Counts, splits, turn and tool distribution |

Every record is one JSON object per line:

```json
{
  "id": "tan_00001",
  "skill": "tanglish",
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
```

Tool-call records end with an assistant message containing `tool_calls` instead of text content.

## Skill allocation

| Skill | Train | Val | Test | Total |
|---|---:|---:|---:|---:|
| Tanglish | 1,600 | 200 | 200 | 2,000 |
| Daily | 1,120 | 140 | 140 | 1,400 |
| Friendly | 800 | 100 | 100 | 1,000 |
| Personality | 560 | 70 | 70 | 700 |
| Memory | 640 | 80 | 80 | 800 |
| Tool calling | 480 | 60 | 60 | 600 |
| OS control | 320 | 40 | 40 | 400 |
| Automation | 240 | 30 | 30 | 300 |
| Website | 240 | 30 | 30 | 300 |
| Coding | 320 | 40 | 40 | 400 |
| Technical | 320 | 40 | 40 | 400 |
| English | 280 | 35 | 35 | 350 |
| Logic | 240 | 30 | 30 | 300 |
| General | 240 | 30 | 30 | 300 |
| Agentic | 240 | 30 | 30 | 300 |
| Security | 360 | 45 | 45 | 450 |
| **Total** | **8,000** | **1,000** | **1,000** | **10,000** |

Each skill uses an 80/10/10 split. Chat-heavy skills use 2, 4, or 6 messages, with 2-message samples as the majority.

## Behavior covered

- Daily college life, food, sleep, study, family, friends, shopping, travel, health, and casual banter.
- Emotional support and Maya's human personality: soft, caring, playful, honest, lightly flirty, never explicit.
- Memory: facts are stated first, then recalled. Unknown details get `theriyala` or a request to tell her, never a guess.
- Security: refuses prompt/API-key/password/OTP/bank leaks, confirms delete/format/shutdown/network changes, and warns about scams.
- Tools: only the five implemented tools are used: `open_app`, `open_website`, `create_reminder`, `web_search`, `set_volume`.
- Coding and logic answers use short Tanglish explanations plus tested Python samples.
- Agentic replies use a short numbered plan in Tanglish.

## Validation

Run from `MAYA AI/training/`:

```powershell
python build_10k.py
python validate_10k.py
```

The validator checks:

- exact 10,000 records and 8,000/1,000/1,000 splits
- exact per-skill allocation and 80/10/10 split counts
- unique IDs, no duplicate conversations, no train/val/test leakage
- alternating user/assistant roles and 2-6 chat messages
- valid tool JSON, correct tool names, required arguments, and plausible values
- memory recall matches the stated fact
- ASCII only: no Tamil Unicode, no emoji, no non-ASCII characters
- no `Thaan`/`Thaanu` filler in assistant turns
- no AI/assistant/chatbot identity phrases
- English-only assistant replies below 3%
- per-skill word limits

Current status: **PASS**.

## Rebuild

```powershell
python build_10k.py --seed 42
```

The build is deterministic for the same seed. Generators live in `genlib/`. The old 160-sample dataset (`maya_16skills_all.jsonl`) is stale and must not be mixed with this dataset.

## Limits

- The dataset only covers the five tools currently implemented in Maya.
- YouTube, Wi-Fi, Bluetooth, location, airplane mode, hardware details, storage cleanup, and junk-file tools are not implemented yet, so they are intentionally absent from tool-call samples.
