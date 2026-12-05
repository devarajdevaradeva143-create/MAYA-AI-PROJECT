"""MAYA 10k QLoRA training for Kaggle T4.

Base model: Qwen/Qwen3.5-4B
Dataset: dev2370/maya-10k-tanglish
Output: /kaggle/working/maya_lora_4b (PEFT adapter)

The script masks system/user tokens and trains only on assistant turns.
Tool-call samples use the Qwen3.5 native tool-call template.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

WORK = Path("/kaggle/working")
LOG_PATH = WORK / "train.log"
OUT_DIR = WORK / "maya_lora_4b"
MODEL_NAME = "Qwen/Qwen3.5-4B"
MAX_LEN = 1024
NUM_EPOCHS = 2
TIME_BUDGET_HOURS = 9.5
LEARNING_RATE = 1.5e-4
LORA_R = 16
LORA_ALPHA = 32
LORA_DROPOUT = 0.05
SEED = 42

WORK.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)


def log(message: str) -> None:
    print(message, flush=True)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(message + "\n")


def install_dependencies() -> None:
    packages = [
        "transformers==5.26.0",
        "peft==0.22.0",
        "accelerate>=1.10.0",
        "bitsandbytes==0.50.2",
        "datasets>=4.0.0",
        "sentencepiece",
        "protobuf",
        "pillow",
    ]
    log("Installing dependencies: " + ", ".join(packages))
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q", "-U", *packages],
        check=True,
    )
    log("Dependencies installed.")


def find_data_dir() -> Path:
    matches = sorted(WORK.parent.glob("input/**/maya_10k_train.jsonl"))
    if not matches:
        matches = sorted(Path("/kaggle/input").glob("**/maya_10k_train.jsonl"))
    if not matches:
        raise FileNotFoundError("maya_10k_train.jsonl not found under /kaggle/input")
    return matches[0].parent


def convert_message(message: dict) -> dict:
    converted = {
        "role": message["role"],
        "content": message.get("content", "") or "",
    }
    tool_calls = message.get("tool_calls") or []
    if tool_calls:
        converted_calls = []
        for call in tool_calls:
            function = call.get("function", {})
            arguments = function.get("arguments", "{}")
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            converted_calls.append(
                {
                    "type": "function",
                    "function": {
                        "name": function["name"],
                        "arguments": arguments,
                    },
                }
            )
        converted["tool_calls"] = converted_calls
    return converted


def find_all(sequence: list[int], subsequence: list[int]) -> list[int]:
    if not subsequence:
        return []
    positions = []
    limit = len(sequence) - len(subsequence) + 1
    for index in range(max(0, limit)):
        if sequence[index : index + len(subsequence)] == subsequence:
            positions.append(index)
    return positions


def find_first(sequence: list[int], subsequence: list[int], start: int) -> int:
    if not subsequence:
        return -1
    limit = len(sequence) - len(subsequence) + 1
    for index in range(max(0, start), max(0, limit)):
        if sequence[index : index + len(subsequence)] == subsequence:
            return index
    return -1


def main() -> None:
    started = time.time()
    install_dependencies()

    import torch
    from datasets import load_dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import (
        AutoModelForImageTextToText,
        AutoTokenizer,
        BitsAndBytesConfig,
        Trainer,
        TrainingArguments,
    )

    log(f"torch={torch.__version__} cuda={torch.cuda.is_available()}")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available. Enable a Kaggle GPU.")
    log(f"gpu={torch.cuda.get_device_name(0)}")

    data_dir = find_data_dir()
    log(f"data_dir={data_dir}")
    tool_schemas = json.loads((data_dir / "tools.json").read_text(encoding="utf-8"))

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME,
        trust_remote_code=True,
        use_fast=True,
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    assistant_header = tokenizer.encode(
        "<|im_start|>assistant\n", add_special_tokens=False
    )
    im_end = tokenizer.encode("<|im_end|>", add_special_tokens=False)
    log(f"assistant_header_tokens={assistant_header}")
    log(f"im_end_tokens={im_end}")

    raw = load_dataset(
        "json",
        data_files={
            "train": str(data_dir / "maya_10k_train.jsonl"),
            "validation": str(data_dir / "maya_10k_val.jsonl"),
        },
    )

    def needs_tools(messages: list[dict]) -> bool:
        return any(
            message.get("role") == "tool" or message.get("tool_calls")
            for message in messages
        )

    def tokenize_example(example: dict) -> dict:
        messages = [convert_message(message) for message in example["messages"]]
        text = tokenizer.apply_chat_template(
            messages,
            tools=tool_schemas if needs_tools(messages) else None,
            tokenize=False,
            add_generation_prompt=False,
        )
        encoded = tokenizer(
            text,
            add_special_tokens=False,
            truncation=True,
            max_length=MAX_LEN,
            return_attention_mask=False,
        )
        input_ids = encoded["input_ids"]
        labels = [-100] * len(input_ids)
        for position in find_all(input_ids, assistant_header):
            content_start = position + len(assistant_header)
            end = find_first(input_ids, im_end, content_start)
            if end < 0:
                end = len(input_ids)
            else:
                end = min(len(input_ids), end + len(im_end))
            labels[content_start:end] = input_ids[content_start:end]
        return {
            "input_ids": input_ids,
            "labels": labels,
            "length": len(input_ids),
        }

    keep_columns = {"input_ids", "labels", "length"}
    train_ds = raw["train"].map(
        tokenize_example,
        remove_columns=[column for column in raw["train"].column_names if column not in keep_columns],
        num_proc=2,
        desc="Tokenizing train",
    )
    val_ds = raw["validation"].map(
        tokenize_example,
        remove_columns=[column for column in raw["validation"].column_names if column not in keep_columns],
        num_proc=2,
        desc="Tokenizing validation",
    )

    def has_supervision(example: dict) -> bool:
        return any(label != -100 for label in example["labels"])

    train_ds = train_ds.filter(has_supervision, num_proc=2)
    val_ds = val_ds.filter(has_supervision, num_proc=2)
    log(f"train_rows={len(train_ds)} val_rows={len(val_ds)}")

    sample_labels = sum(1 for label in train_ds[0]["labels"] if label != -100)
    log(f"first_sample_tokens={len(train_ds[0]['input_ids'])} supervised_tokens={sample_labels}")
    if sample_labels == 0:
        raise RuntimeError("First sample has no supervised assistant tokens.")

    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=True,
    )

    log(f"Loading base model {MODEL_NAME} in 4-bit")
    model = AutoModelForImageTextToText.from_pretrained(
        MODEL_NAME,
        quantization_config=bnb_config,
        device_map={"": 0},
        dtype=torch.float16,
        attn_implementation="sdpa",
        trust_remote_code=True,
    )
    model.config.use_cache = False

    model = prepare_model_for_kbit_training(
        model,
        use_gradient_checkpointing=True,
    )
    lora_config = LoraConfig(
        r=LORA_R,
        lora_alpha=LORA_ALPHA,
        lora_dropout=LORA_DROPOUT,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules="all-linear",
    )
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    for name, parameter in model.named_parameters():
        lower = name.lower()
        if "vision" in lower or "visual" in lower:
            parameter.requires_grad = False

    class CausalCollator:
        def __init__(self, pad_token_id: int):
            self.pad_token_id = pad_token_id

        def __call__(self, features: list[dict]) -> dict:
            max_length = max(len(feature["input_ids"]) for feature in features)
            input_ids = torch.full(
                (len(features), max_length),
                self.pad_token_id,
                dtype=torch.long,
            )
            attention_mask = torch.zeros(
                (len(features), max_length),
                dtype=torch.long,
            )
            labels = torch.full(
                (len(features), max_length),
                -100,
                dtype=torch.long,
            )
            for row, feature in enumerate(features):
                length = len(feature["input_ids"])
                input_ids[row, :length] = torch.tensor(feature["input_ids"], dtype=torch.long)
                attention_mask[row, :length] = 1
                labels[row, :length] = torch.tensor(feature["labels"], dtype=torch.long)
            return {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
                "labels": labels,
            }

    collator = CausalCollator(tokenizer.pad_token_id)

    log("Running one sanity forward/backward step.")
    model.train()
    sanity_batch = collator([train_ds[0]])
    sanity_batch = {key: value.to(model.device) for key, value in sanity_batch.items()}
    sanity_outputs = model(**sanity_batch)
    sanity_loss = sanity_outputs.loss
    log(f"sanity_loss={float(sanity_loss.detach().cpu())}")
    if not torch.isfinite(sanity_loss):
        raise RuntimeError("Sanity loss is not finite.")
    sanity_loss.backward()
    model.zero_grad(set_to_none=True)
    del sanity_batch, sanity_outputs, sanity_loss
    torch.cuda.empty_cache()

    import inspect

    training_kwargs = {
        "output_dir": str(WORK / "checkpoints"),
        "per_device_train_batch_size": 1,
        "per_device_eval_batch_size": 1,
        "gradient_accumulation_steps": 16,
        "num_train_epochs": NUM_EPOCHS,
        "learning_rate": LEARNING_RATE,
        "lr_scheduler_type": "cosine",
        "warmup_ratio": 0.03,
        "logging_steps": 20,
        "logging_first_step": True,
        "save_strategy": "steps",
        "save_steps": 250,
        "save_total_limit": 2,
        "eval_strategy": "epoch",
        "load_best_model_at_end": False,
        "fp16": True,
        "bf16": False,
        "optim": "paged_adamw_8bit",
        "gradient_checkpointing": True,
        "gradient_checkpointing_kwargs": {"use_reentrant": False},
        "report_to": "none",
        "remove_unused_columns": False,
        "dataloader_num_workers": 2,
        "max_grad_norm": 1.0,
        "group_by_length": True,
        "length_column_name": "length",
        "seed": SEED,
        "data_seed": SEED,
        "save_safetensors": True,
    }
    supported = inspect.signature(TrainingArguments.__init__).parameters
    training_kwargs = {key: value for key, value in training_kwargs.items() if key in supported}
    training_args = TrainingArguments(**training_kwargs)
    log(f"TrainingArguments={training_args.to_dict()}")

    from transformers import TrainerCallback

    class TimeBudgetCallback(TrainerCallback):
        def __init__(self, budget_seconds: float):
            self.deadline = time.time() + budget_seconds
            self.stopped = False

        def on_step_end(self, args, state, control, **kwargs):
            if time.time() >= self.deadline:
                log(f"Time budget reached at step {state.global_step}; stopping to keep the run within limits.")
                control.should_training_stop = True
                self.stopped = True
            return control

    trainer_kwargs = {
        "model": model,
        "args": training_args,
        "train_dataset": train_ds,
        "eval_dataset": val_ds,
        "data_collator": collator,
        "callbacks": [TimeBudgetCallback(TIME_BUDGET_HOURS * 3600)],
    }
    trainer_parameters = inspect.signature(Trainer.__init__).parameters
    if "processing_class" in trainer_parameters:
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer
    trainer = Trainer(**trainer_kwargs)

    log("Starting full training.")
    train_result = trainer.train()
    log(f"train_result={train_result.metrics}")

    log("Evaluating on validation split.")
    eval_metrics = trainer.evaluate()
    log(f"eval_metrics={eval_metrics}")

    model.save_pretrained(str(OUT_DIR))
    tokenizer.save_pretrained(str(OUT_DIR))
    log(f"Adapter saved to {OUT_DIR}")

    summary = {
        "base_model": MODEL_NAME,
        "dataset": "dev2370/maya-10k-tanglish",
        "train_rows": len(train_ds),
        "val_rows": len(val_ds),
        "max_len": MAX_LEN,
        "epochs": NUM_EPOCHS,
        "learning_rate": LEARNING_RATE,
        "lora_r": LORA_R,
        "lora_alpha": LORA_ALPHA,
        "lora_dropout": LORA_DROPOUT,
        "train_metrics": {key: float(value) for key, value in train_result.metrics.items() if isinstance(value, (int, float))},
        "eval_metrics": {key: float(value) for key, value in eval_metrics.items() if isinstance(value, (int, float))},
        "elapsed_seconds": round(time.time() - started, 1),
        "gpu": torch.cuda.get_device_name(0),
    }
    (OUT_DIR / "training_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    try:
        sample_messages = [
            {"role": "system", "content": "Nee Maya. Deva-oda classmate and girlfriend. Tanglish-la mattum pesu."},
            {"role": "user", "content": "Maya, romba tired da. Enna pannalam?"},
        ]
        prompt = tokenizer.apply_chat_template(
            sample_messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        model.eval()
        with torch.no_grad():
            generated = model.generate(
                **inputs,
                max_new_tokens=80,
                do_sample=False,
                temperature=None,
                top_p=None,
            )
        output = tokenizer.decode(
            generated[0][inputs["input_ids"].shape[1] :],
            skip_special_tokens=True,
        )
        (OUT_DIR / "sample_output.txt").write_text(output + "\n", encoding="utf-8")
        log(f"sample_output={output}")
    except Exception as exc:
        log(f"sample generation skipped: {exc}")

    log(f"DONE in {round(time.time() - started, 1)} seconds")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        error = traceback.format_exc()
        print(error, flush=True)
        (WORK / "error.txt").write_text(error, encoding="utf-8")
        raise
