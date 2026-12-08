"""Train a candidate adapter using explicitly reviewed text conversations."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
BASE_MODEL = "Qwen/Qwen3-VL-4B-Instruct"
ROLES = {"system", "user", "assistant"}
TOOL_NAME = re.compile(r"[a-z_][a-z_0-9]{0,63}")


def validate_tools(record, messages):
    tools = record.get("tools", [])
    if not isinstance(tools, list) or len(tools) > 20:
        raise ValueError("invalid tool list")
    schemas = {}
    for tool in tools:
        function = tool.get("function", {}) if isinstance(tool, dict) else {}
        name = function.get("name") if isinstance(function, dict) else None
        if not isinstance(name, str) or not TOOL_NAME.fullmatch(name) or name in schemas or tool.get("type") != "function":
            raise ValueError("invalid or duplicate tool name")
        schemas[name] = function
    for message in messages:
        if "tool_calls" not in message:
            continue
        calls = message["tool_calls"]
        if message is not messages[-1] or message["role"] != "assistant" or not isinstance(calls, list) or len(calls) != 1:
            raise ValueError("expected one tool call in the final assistant turn")
        call = calls[0]
        function = call.get("function", {}) if isinstance(call, dict) else {}
        name = function.get("name") if isinstance(function, dict) else None
        if (not isinstance(name, str) or name not in schemas or call.get("type") != "function"
                or not isinstance(function.get("arguments"), dict)):
            raise ValueError("tool call must name an available tool and use object arguments")
    if CREDENTIAL.search(json.dumps(tools, ensure_ascii=False)) or CREDENTIAL.search(json.dumps(messages, ensure_ascii=False)):
        raise ValueError("possible credential in tool example")
    return tools
CREDENTIAL = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-[\w-]{16,}|ghp_[\w]{20,}|AKIA[A-Z0-9]{16})\b")


def load_dataset(path):
    records = []
    seen = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError("expected a JSON object")
            if not all(isinstance(record.get(key), str) and record[key].strip() for key in ("source", "license")):
                raise ValueError("source and license are required")
            messages = record.get("messages")
            if not isinstance(messages, list) or not 2 <= len(messages) <= 30:
                raise ValueError("expected 2–30 messages")
            for message in messages:
                if (not isinstance(message, dict) or not {"role", "content"} <= set(message) <= {"role", "content", "tool_calls"}
                        or message["role"] not in ROLES or not isinstance(message["content"], str)
                        or (not message["content"].strip() and "tool_calls" not in message)
                        or len(message["content"]) > 16000):
                    raise ValueError("invalid text message")
                if CREDENTIAL.search(message["content"]):
                    raise ValueError("possible credential in message")
            roles = [m["role"] for m in messages]
            turns = roles[1:] if roles[0] == "system" else roles
            if not turns or len(turns) % 2 or turns != ["user", "assistant"] * (len(turns) // 2):
                raise ValueError("expected alternating user and assistant turns")
            tools = validate_tools(record, messages)
            fingerprint = json.dumps(messages, ensure_ascii=False, sort_keys=True)
            if fingerprint in seen:
                raise ValueError("duplicate conversation")
            seen.add(fingerprint)
            records.append((messages, tools))
        except (TypeError, ValueError) as error:
            raise ValueError(f"{path.name} line {number}: {error}") from None
    if not records:
        raise ValueError("dataset is empty")
    return records


def encode(tokenizer, conversations, max_length):
    examples = []
    for index, (conversation, tools) in enumerate(conversations, 1):
        messages = conversation[:-1]
        prefix = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, tools=tools or None)
        ids = tokenizer.apply_chat_template(conversation, tokenize=True, add_generation_prompt=False, tools=tools or None)
        if len(ids) > max_length or len(ids) <= len(prefix) or ids[:len(prefix)] != prefix:
            raise ValueError(f"example {index} exceeds context or has an incompatible chat template")
        examples.append({"input_ids": ids, "attention_mask": [1] * len(ids),
                         "labels": [-100] * len(prefix) + ids[len(prefix):]})
    return examples


def train(args, records):
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForImageTextToText, AutoProcessor, Trainer, TrainingArguments

    if args.output.exists():
        raise ValueError("choose a new output directory for this candidate")
    if not torch.cuda.is_available():
        raise ValueError("this training profile requires a CUDA GPU, separate from local desktop inference")
    torch.manual_seed(args.seed)
    bf16 = torch.cuda.is_bf16_supported()
    processor = AutoProcessor.from_pretrained(BASE_MODEL, revision=args.revision)
    examples = encode(processor.tokenizer, records, args.max_length)
    model = AutoModelForImageTextToText.from_pretrained(
        BASE_MODEL, revision=args.revision, torch_dtype=torch.bfloat16 if bf16 else torch.float32,
    )
    model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(
        r=8, lora_alpha=16, lora_dropout=0.05,
        target_modules=r".*language_model\.layers\.\d+\.self_attn\.(q_proj|v_proj)",
    ))

    def collate(batch):
        length = max(len(row["input_ids"]) for row in batch)
        padding = {"input_ids": processor.tokenizer.pad_token_id, "attention_mask": 0, "labels": -100}
        return {key: torch.tensor([row[key] + [value] * (length - len(row[key])) for row in batch])
                for key, value in padding.items()}

    trainer = Trainer(model=model, train_dataset=examples, data_collator=collate, args=TrainingArguments(
        output_dir=str(args.output), num_train_epochs=args.epochs, seed=args.seed,
        per_device_train_batch_size=1, gradient_accumulation_steps=4, learning_rate=1e-4,
        bf16=bf16, gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
        save_strategy="epoch", logging_steps=1, report_to="none", dataloader_pin_memory=False,
        remove_unused_columns=False,
    ))
    trainer.train()
    trainer.save_model(str(args.output / "adapter"))
    processor.save_pretrained(args.output / "adapter")
    if args.export_merged:
        merged = trainer.model.merge_and_unload()
        merged.config.use_cache = True
        merged.save_pretrained(args.output / "merged", safe_serialization=True)
        processor.save_pretrained(args.output / "merged")
    (args.output / "training.json").write_text(json.dumps({
        "base": BASE_MODEL, "revision": args.revision, "dataset_sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
        "count": len(records), "epochs": args.epochs, "seed": args.seed, "max_length": args.max_length,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "train.jsonl")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--approved-data", action="store_true", help="Confirm review of privacy, provenance, and dataset rights")
    parser.add_argument("--revision", help="Exact Hugging Face commit SHA for the base model")
    parser.add_argument("--output", type=Path, default=ROOT / "runs" / "candidate")
    parser.add_argument("--export-merged", action="store_true", help="Also export a standalone candidate checkpoint")
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--max-length", type=int, default=2048)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    try:
        records = load_dataset(args.data)
        if args.validate_only:
            print(f"Validated {len(records)} conversations.")
        elif not args.approved_data or not re.fullmatch(r"[a-f0-9]{40}", args.revision or ""):
            parser.error("training requires --approved-data and a pinned --revision")
        elif args.epochs < 1 or args.max_length < 128:
            parser.error("epochs must be positive and max-length must be at least 128")
        else:
            train(args, records)
    except (ValueError, OSError, ImportError) as error:
        parser.exit(1, f"{error}\n")
