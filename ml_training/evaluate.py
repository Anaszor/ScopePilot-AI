"""Evaluate fine-tuned LoRA classifier Accuracy & Macro-F1 against a zero-shot keyword baseline."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ZERO_SHOT_KEYWORDS: dict[str, list[str]] = {
    "logistics": ["warehouse", "inventory", "barcode", "3pl", "dispatch"],
    "ecommerce": ["wholesale", "storefront", "commerce", "marketplace", "checkout"],
    "fintech": ["wallet", "payment", "lending", "treasury", "aml"],
    "healthcare": ["clinic", "patient", "telemedicine", "fhir", "therapy"],
    "saas": ["multi-tenant", "subscription", "saas", "crm", "workspace"],
    "manufacturing": ["factory", "mes", "shop-floor", "plc", "maintenance"],
    "hr_tech": ["employee", "payroll", "onboarding", "attendance", "appraisal"],
    "edtech": ["lms", "course", "training", "accreditation", "exam"],
    "real_estate": ["property", "lease", "tenant", "rent", "facility"],
    "analytics": ["lakehouse", "bi", "sql", "reporting", "anomaly"],
}


def macro_f1(y_true: list[str], y_pred: list[str]) -> float:
    """Compute unweighted Macro-F1 across all unique labels."""
    labels = sorted(set(y_true) | set(y_pred))
    f1s: list[float] = []
    for label in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == label and p != label)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        f1s.append(f1)
    return round(sum(f1s) / max(1, len(f1s)), 4)


def accuracy(y_true: list[str], y_pred: list[str]) -> float:
    correct = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == p)
    return round(correct / max(1, len(y_true)), 4)


def zero_shot_predict(text: str) -> tuple[str, str]:
    """Lightweight zero-shot heuristic baseline for domain & complexity comparison."""
    lower = text.lower()
    scores = Counter()
    for dom, kws in ZERO_SHOT_KEYWORDS.items():
        scores[dom] = sum(1 for kw in kws if kw in lower)
    pred_domain = scores.most_common(1)[0][0] if scores else "saas"

    if any(k in lower for k in ("multi-region", "99.95%", "15,000+", "hipaa", "pci-dss", "plc")):
        pred_complexity = "High"
    elif any(k in lower for k in ("small team", "standalone mvp", "1 branch", "straightforward")):
        pred_complexity = "Low"
    else:
        pred_complexity = "Medium"
    return pred_domain, pred_complexity


def predict_with_lora(text: str, model_dir: str) -> tuple[str, str]:
    """Run inference using a saved DualHeadLoRAClassifier adapter artifact."""
    import torch
    from peft import PeftModel
    from transformers import AutoModel, AutoTokenizer

    root = Path(model_dir)
    meta = json.loads((root / "label_maps.json").read_text(encoding="utf-8"))
    id_to_domain = {int(v): k for k, v in meta["domain_to_id"].items()}
    id_to_complexity = {int(v): k for k, v in meta["complexity_to_id"].items()}

    tokenizer = AutoTokenizer.from_pretrained(root)
    base = AutoModel.from_pretrained(meta["base_model"])
    encoder = PeftModel.from_pretrained(base, root)
    encoder.eval()

    hidden_size = int(base.config.hidden_size)
    domain_head = torch.nn.Linear(hidden_size, len(id_to_domain))
    complexity_head = torch.nn.Linear(hidden_size, len(id_to_complexity))
    heads = torch.load(root / "classification_heads.pt", map_location="cpu")
    domain_head.load_state_dict(heads["domain_head"])
    complexity_head.load_state_dict(heads["complexity_head"])
    domain_head.eval()
    complexity_head.eval()

    encoded = tokenizer(text, truncation=True, padding=True, max_length=160, return_tensors="pt")
    with torch.no_grad():
        outputs = encoder(**encoded)
        mask = encoded["attention_mask"].unsqueeze(-1).float()
        pooled = (outputs.last_hidden_state * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
        dom_id = int(domain_head(pooled).argmax(dim=-1).item())
        cmp_id = int(complexity_head(pooled).argmax(dim=-1).item())

    return id_to_domain[dom_id], id_to_complexity[cmp_id]


def evaluate_dataset(dataset_path: Path, model_dir: Path | None = None) -> dict[str, Any]:
    """Evaluate zero-shot baseline and (if trained) fine-tuned LoRA artifact on the test split."""
    records = [
        json.loads(line)
        for line in dataset_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    test_records = [r for r in records if r.get("split") == "test"] or records[-75:]

    y_dom = [r["domain"] for r in test_records]
    y_cmp = [r["complexity"] for r in test_records]

    zs_dom, zs_cmp = zip(*(zero_shot_predict(r["text"]) for r in test_records), strict=False)
    report: dict[str, Any] = {
        "test_samples": len(test_records),
        "zero_shot_baseline": {
            "domain_accuracy": accuracy(y_dom, list(zs_dom)),
            "domain_macro_f1": macro_f1(y_dom, list(zs_dom)),
            "complexity_accuracy": accuracy(y_cmp, list(zs_cmp)),
            "complexity_macro_f1": macro_f1(y_cmp, list(zs_cmp)),
        },
    }

    if model_dir and (model_dir / "adapter_config.json").exists():
        lora_dom: list[str] = []
        lora_cmp: list[str] = []
        for rec in test_records:
            d, c = predict_with_lora(rec["text"], str(model_dir))
            lora_dom.append(d)
            lora_cmp.append(c)
        report["lora_finetuned"] = {
            "domain_accuracy": accuracy(y_dom, lora_dom),
            "domain_macro_f1": macro_f1(y_dom, lora_dom),
            "complexity_accuracy": accuracy(y_cmp, lora_cmp),
            "complexity_macro_f1": macro_f1(y_cmp, lora_cmp),
        }
    else:
        report["lora_finetuned"] = {
            "status": "not_trained_yet",
            "hint": "Run `python ml_training/train_lora.py` to generate LoRA adapters.",
        }

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate ScopePilot LoRA classifier vs baseline.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(__file__).resolve().parent / "dataset" / "project_briefs.jsonl",
    )
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "artifacts" / "lora_classifier",
    )
    args = parser.parse_args()

    if not args.dataset.exists():
        from ml_training.dataset.generate_dataset import generate_dataset

        generate_dataset(args.dataset, count=600)

    print(json.dumps(evaluate_dataset(args.dataset, args.model_dir), indent=2))


if __name__ == "__main__":
    main()
