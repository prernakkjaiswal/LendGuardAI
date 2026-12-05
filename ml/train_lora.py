"""Unified QLoRA fine-tuning script for LendGuard AI (Colab T4/L4/A100 compatible)."""

import argparse
from pathlib import Path


def train(
    base_model: str,
    dataset_path: Path,
    val_dataset_path: Path | None,
    output_dir: Path,
    epochs: int,
    batch_size: int,
    learning_rate: float,
    max_length: int,
) -> None:
    import torch
    from datasets import load_dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        DataCollatorForLanguageModeling,
        Trainer,
        TrainingArguments,
    )

    if not dataset_path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {dataset_path}. Run ml/data_prep.py first."
        )

    tokenizer = AutoTokenizer.from_pretrained(base_model, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16 if use_bf16 else torch.float16,
        bnb_4bit_use_double_quant=True,
    )

    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        quantization_config=bnb_config,
        device_map="auto",
    )
    model = prepare_model_for_kbit_training(model)

    lora_config = LoraConfig(
        r=16,
        lora_alpha=32,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    data_files = {"train": str(dataset_path)}
    if val_dataset_path and val_dataset_path.exists():
        data_files["validation"] = str(val_dataset_path)

    raw_ds = load_dataset("json", data_files=data_files)

    def tokenize_fn(batch):
        texts = [
            f"{p}\n{c}{tokenizer.eos_token}"
            for p, c in zip(batch["prompt"], batch["completion"])
        ]
        tokens = tokenizer(
            texts,
            truncation=True,
            max_length=max_length,
            padding="max_length",
        )
        tokens["labels"] = tokens["input_ids"].copy()
        return tokens

    tokenized_ds = raw_ds.map(
        tokenize_fn,
        batched=True,
        remove_columns=raw_ds["train"].column_names,
    )

    has_val = "validation" in tokenized_ds
    args = TrainingArguments(
        output_dir=str(output_dir),
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        gradient_accumulation_steps=4,
        num_train_epochs=epochs,
        learning_rate=learning_rate,
        warmup_ratio=0.05,
        lr_scheduler_type="cosine",
        logging_steps=10,
        eval_strategy="epoch" if has_val else "no",
        save_strategy="epoch",
        fp16=torch.cuda.is_available() and not use_bf16,
        bf16=use_bf16,
        report_to="none",
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=tokenized_ds["train"],
        eval_dataset=tokenized_ds["validation"] if has_val else None,
        data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    )
    trainer.train()
    model.save_pretrained(str(output_dir))
    tokenizer.save_pretrained(str(output_dir))
    print(f"Saved LoRA adapter and tokenizer to {output_dir}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Train LendGuard AI QLoRA backbone")
    parser.add_argument("--base-model", default="Qwen/Qwen2.5-3B-Instruct")
    parser.add_argument("--dataset", type=Path, default=root / "ml" / "outputs" / "train.jsonl")
    parser.add_argument("--val-dataset", type=Path, default=root / "ml" / "outputs" / "val.jsonl")
    parser.add_argument("--output-dir", type=Path, default=root / "ml" / "outputs" / "lendguard-lora")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--max-length", type=int, default=1024)
    cli_args = parser.parse_args()
    train(
        base_model=cli_args.base_model,
        dataset_path=cli_args.dataset,
        val_dataset_path=cli_args.val_dataset,
        output_dir=cli_args.output_dir,
        epochs=cli_args.epochs,
        batch_size=cli_args.batch_size,
        learning_rate=cli_args.lr,
        max_length=cli_args.max_length,
    )
