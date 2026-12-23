"""PyTorch + Hugging Face PEFT (LoRA) multi-task fine-tuning for domain & complexity classification."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn
from peft import LoraConfig, TaskType, get_peft_model
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup


class ProjectBriefDataset(Dataset[dict[str, Any]]):
    """PyTorch Dataset wrapping synthetic ScopePilot project briefs."""

    def __init__(
        self,
        records: list[dict[str, str]],
        tokenizer: Any,
        domain_to_id: dict[str, int],
        complexity_to_id: dict[str, int],
        max_length: int = 160,
    ) -> None:
        self.records = records
        self.tokenizer = tokenizer
        self.domain_to_id = domain_to_id
        self.complexity_to_id = complexity_to_id
        self.max_length = max_length

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        rec = self.records[idx]
        encoded = self.tokenizer(
            rec["text"],
            truncation=True,
            padding="max_length",
            max_length=self.max_length,
            return_tensors="pt",
        )
        return {
            "input_ids": encoded["input_ids"].squeeze(0),
            "attention_mask": encoded["attention_mask"].squeeze(0),
            "domain_label": torch.tensor(self.domain_to_id[rec["domain"]], dtype=torch.long),
            "complexity_label": torch.tensor(
                self.complexity_to_id[rec["complexity"]], dtype=torch.long
            ),
        }


class DualHeadLoRAClassifier(nn.Module):
    """Transformer encoder adapted with PEFT LoRA + joint Domain & Complexity heads."""

    def __init__(
        self,
        base_model_name: str,
        num_domains: int,
        num_complexities: int = 3,
        lora_r: int = 8,
        lora_alpha: int = 16,
        lora_dropout: float = 0.1,
    ) -> None:
        super().__init__()
        encoder = AutoModel.from_pretrained(base_model_name)
        target_modules = (
            ["q_lin", "v_lin"]
            if "distilbert" in base_model_name.lower()
            else ["query_proj", "value_proj"]
            if "deberta" in base_model_name.lower()
            else ["q_proj", "v_proj"]
        )
        lora_cfg = LoraConfig(
            task_type=TaskType.FEATURE_EXTRACTION,
            r=lora_r,
            lora_alpha=lora_alpha,
            lora_dropout=lora_dropout,
            target_modules=target_modules,
            bias="none",
        )
        self.encoder = get_peft_model(encoder, lora_cfg)
        hidden_size = int(encoder.config.hidden_size)
        self.dropout = nn.Dropout(0.15)
        self.domain_head = nn.Linear(hidden_size, num_domains)
        self.complexity_head = nn.Linear(hidden_size, num_complexities)

    def forward(
        self, input_ids: torch.Tensor, attention_mask: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor]:
        outputs = self.encoder(input_ids=input_ids, attention_mask=attention_mask)
        # Mean pooling over non-padding tokens
        token_embeddings = outputs.last_hidden_state
        mask = attention_mask.unsqueeze(-1).float()
        pooled = (token_embeddings * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
        pooled = self.dropout(pooled)
        return self.domain_head(pooled), self.complexity_head(pooled)


def load_jsonl(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def train(
    dataset_path: Path,
    output_dir: Path,
    model_name: str = "distilbert-base-uncased",
    epochs: int = 4,
    batch_size: int = 16,
    lr: float = 3e-4,
) -> dict[str, Any]:
    """Train the LoRA dual-head classifier and persist adapters, heads, and label maps."""
    records = load_jsonl(dataset_path)
    domains = sorted({r["domain"] for r in records})
    complexities = ["Low", "Medium", "High"]
    domain_to_id = {d: i for i, d in enumerate(domains)}
    complexity_to_id = {c: i for i, c in enumerate(complexities)}

    train_records = [r for r in records if r.get("split") == "train"]
    val_records = [r for r in records if r.get("split") == "val"]

    tokenizer = AutoTokenizer.from_pretrained(model_name)
    train_ds = ProjectBriefDataset(train_records, tokenizer, domain_to_id, complexity_to_id)
    val_ds = ProjectBriefDataset(val_records, tokenizer, domain_to_id, complexity_to_id)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = DualHeadLoRAClassifier(
        base_model_name=model_name,
        num_domains=len(domains),
        num_complexities=len(complexities),
    ).to(device)

    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total_params = sum(p.numel() for p in model.parameters())
    print(
        f"Training LoRA on {device} | Trainable params: {trainable_params:,} / {total_params:,} "
        f"({trainable_params / total_params * 100:.2f}%)"
    )

    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=lr, weight_decay=0.01
    )
    total_steps = max(1, len(train_loader) * epochs)
    scheduler = get_linear_schedule_with_warmup(
        optimizer, num_warmup_steps=int(0.1 * total_steps), num_training_steps=total_steps
    )
    loss_fn = nn.CrossEntropyLoss()

    history: list[dict[str, float]] = []
    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        for batch in train_loader:
            optimizer.zero_grad()
            dom_logits, cmp_logits = model(
                batch["input_ids"].to(device), batch["attention_mask"].to(device)
            )
            loss = loss_fn(dom_logits, batch["domain_label"].to(device)) + loss_fn(
                cmp_logits, batch["complexity_label"].to(device)
            )
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            running_loss += float(loss.item())

        # Validation accuracy
        model.eval()
        dom_correct = 0
        cmp_correct = 0
        total_val = 0
        with torch.no_grad():
            for batch in val_loader:
                dom_logits, cmp_logits = model(
                    batch["input_ids"].to(device), batch["attention_mask"].to(device)
                )
                dom_preds = dom_logits.argmax(dim=-1).cpu()
                cmp_preds = cmp_logits.argmax(dim=-1).cpu()
                dom_correct += int((dom_preds == batch["domain_label"]).sum().item())
                cmp_correct += int((cmp_preds == batch["complexity_label"]).sum().item())
                total_val += int(batch["domain_label"].size(0))

        metrics = {
            "epoch": float(epoch),
            "train_loss": round(running_loss / max(1, len(train_loader)), 4),
            "val_domain_acc": round(dom_correct / max(1, total_val), 4),
            "val_complexity_acc": round(cmp_correct / max(1, total_val), 4),
        }
        history.append(metrics)
        print(json.dumps(metrics))

    output_dir.mkdir(parents=True, exist_ok=True)
    model.encoder.save_pretrained(output_dir)
    tokenizer.save_pretrained(output_dir)
    torch.save(
        {
            "domain_head": model.domain_head.state_dict(),
            "complexity_head": model.complexity_head.state_dict(),
        },
        output_dir / "classification_heads.pt",
    )
    (output_dir / "label_maps.json").write_text(
        json.dumps(
            {
                "base_model": model_name,
                "domain_to_id": domain_to_id,
                "complexity_to_id": complexity_to_id,
                "history": history,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return {"output_dir": str(output_dir), "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune ScopePilot LoRA classifier.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(__file__).resolve().parent / "dataset" / "project_briefs.jsonl",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "artifacts" / "lora_classifier",
    )
    parser.add_argument("--model-name", default="distilbert-base-uncased")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=3e-4)
    args = parser.parse_args()

    if not args.dataset.exists():
        from ml_training.dataset.generate_dataset import generate_dataset

        generate_dataset(args.dataset, count=600)

    train(
        dataset_path=args.dataset,
        output_dir=args.output_dir,
        model_name=args.model_name,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
    )


if __name__ == "__main__":
    main()
