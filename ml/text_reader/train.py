"""Fine-tune one candidate encoder as the text reader and measure it on the frozen test set (OQ-07 bake-off).

Model (SRS §10.0): the encoder reads the whole description; a linear head gives, for every yes/no question of
the bank, three probabilities (NOT_MENTIONED, YES, NO). Training minimises the cross-entropy over all questions.
For each learning rate and seed: train on the train set, then predict validation and test. The learning rate
with the lowest mean validation loss is kept; the test set plays no part in any choice. For each seed of that
learning rate, the per-question thresholds start at 0.70 and are raised until validation precision reaches 0.90
(metrics.tune_thresholds), then the test set is scored once. The reported result is the mean over the seeds.

Run from the repository root (in the notebook: python -m text_reader.train ...):
  python -m ml.text_reader.train --candidate xlmr-base
  python -m ml.text_reader.train --candidate mmbert-base
Needs torch and transformers (requirements.txt in this folder). A GPU is used when there is one.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import platform
import random
import re
import statistics
import time
from pathlib import Path

import torch
import transformers
from torch import nn
from torch.nn import functional as F
from transformers import AutoConfig, AutoModel, AutoTokenizer

from . import data, metrics
from .labels import NO, QUESTIONS, VALUES, YES

CANDIDATES = {
    "mmbert-base": "jhu-clsp/mmBERT-base",
    "xlmr-base": "FacebookAI/xlm-roberta-base",
}
RESULTS = data.HERE / "results"
HEAD_LR = 1e-3  # the head starts from random weights, so it learns faster than the pretrained encoder
WARMUP = 0.1  # share of the steps with a rising learning rate; it then falls linearly to 0
WEIGHT_DECAY = 0.01


class Reader(nn.Module):
    """Encoder, mean of the token vectors, one linear layer → logits of shape (batch, questions, 3)."""

    def __init__(self, model_name: str):
        super().__init__()
        config = AutoConfig.from_pretrained(model_name)
        if hasattr(config, "reference_compile"):  # ModernBERT (mmBERT): run without torch.compile everywhere
            config.reference_compile = False
        self.encoder = AutoModel.from_pretrained(model_name, config=config)
        self.dropout = nn.Dropout(0.1)
        self.head = nn.Linear(self.encoder.config.hidden_size, len(QUESTIONS) * len(VALUES))

    def forward(self, input_ids, attention_mask):
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
        pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1.0)
        return self.head(self.dropout(pooled)).view(-1, len(QUESTIONS), len(VALUES))


def _seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _encode(tokenizer, texts: list, max_length: int, device) -> tuple:
    batch = tokenizer(texts, padding=True, truncation=True, max_length=max_length, return_tensors="pt")
    return batch["input_ids"].to(device), batch["attention_mask"].to(device)


def _targets(records: list) -> torch.Tensor:
    return torch.tensor([[VALUES.index(data.gold(r)[q]) for q in QUESTIONS] for r in records])


@torch.no_grad()
def predict_probabilities(model, tokenizer, records: list, max_length: int, device) -> tuple:
    """Per description {question: {"YES": p, "NO": p}}, and the mean cross-entropy per (description, question)."""
    model.eval()
    probs, total = [], 0.0
    for start in range(0, len(records), 32):
        chunk = records[start:start + 32]
        logits = model(*_encode(tokenizer, [r["text"] for r in chunk], max_length, device))
        total += F.cross_entropy(logits.reshape(-1, len(VALUES)), _targets(chunk).reshape(-1).to(device),
                                 reduction="sum").item()
        for row in logits.softmax(dim=-1).cpu().tolist():
            probs.append({q: {YES: row[i][VALUES.index(YES)], NO: row[i][VALUES.index(NO)]}
                          for i, q in enumerate(QUESTIONS)})
    return probs, total / max(1, len(records) * len(QUESTIONS))


def train_one(model_name: str, tokenizer, train: list, lr: float, seed: int, settings, device) -> Reader:
    _seed(seed)
    model = Reader(model_name).to(device)
    optimizer = torch.optim.AdamW([
        {"params": model.encoder.parameters(), "lr": lr},
        {"params": model.head.parameters(), "lr": HEAD_LR},
    ], weight_decay=WEIGHT_DECAY)
    steps = settings.epochs * math.ceil(len(train) / settings.batch_size)
    warmup = max(1, int(WARMUP * steps))
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda step: min((step + 1) / warmup, max(0.0, (steps - step) / max(1, steps - warmup))))
    texts, targets = [r["text"] for r in train], _targets(train)
    generator = torch.Generator().manual_seed(seed)
    for _ in range(settings.epochs):
        model.train()
        order = torch.randperm(len(train), generator=generator).tolist()
        for start in range(0, len(train), settings.batch_size):
            index = order[start:start + settings.batch_size]
            logits = model(*_encode(tokenizer, [texts[i] for i in index], settings.max_length, device))
            loss = F.cross_entropy(logits.reshape(-1, len(VALUES)), targets[index].reshape(-1).to(device))
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            schedule.step()
            optimizer.zero_grad(set_to_none=True)
    return model


@torch.no_grad()
def cpu_latency(model, tokenizer, texts: list, max_length: int) -> dict:
    """Time to read one description on this machine's CPU, tokenising included (the timeout is 3 s, §10.0)."""
    model = model.to("cpu").eval()
    for text in texts[:5]:  # warm-up
        model(*_encode(tokenizer, [text], max_length, "cpu"))
    times = []
    for text in texts:
        start = time.perf_counter()
        model(*_encode(tokenizer, [text], max_length, "cpu"))
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return {"medianMs": round(statistics.median(times), 1), "p95Ms": round(times[int(0.95 * (len(times) - 1))], 1),
            "descriptions": len(times), "device": "cpu", "threads": torch.get_num_threads(),
            "cpu": platform.processor() or platform.machine(), "cpuCount": os.cpu_count()}


def _rounded(probs: list) -> list:
    return [{q: {k: round(v, 5) for k, v in p.items()} for q, p in item.items()} for item in probs]


def run(candidate: str, model_name: str, settings) -> tuple:
    """Train and score one candidate; returns the result and the raw probabilities of the kept runs."""
    began = time.time()
    records, split = data.load(), data.load_split()
    problems = data.check(records) + data.verify(records, split)
    if problems:
        raise SystemExit("Not training: " + "; ".join(problems))
    sets = data.parts(records, split)
    golds = {name: [data.gold(r) for r in recs] for name, recs in sets.items()}
    langs = {name: [r["lang"] for r in recs] for name, recs in sets.items()}
    device = torch.device(("cuda" if torch.cuda.is_available() else "cpu") if settings.device == "auto"
                          else settings.device)
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    runs, model = {}, None
    for lr in settings.lrs:
        for seed in settings.seeds:
            started = time.time()
            model = None  # free the previous run's weights before building the next model
            if device.type == "cuda":
                torch.cuda.empty_cache()
            model = train_one(model_name, tokenizer, sets["train"], lr, seed, settings, device)
            validation, loss = predict_probabilities(model, tokenizer, sets["validation"], settings.max_length, device)
            test, _ = predict_probabilities(model, tokenizer, sets["test"], settings.max_length, device)
            seconds = round(time.time() - started, 1)
            runs.setdefault(lr, []).append({"seed": seed, "validationLoss": loss, "seconds": seconds,
                                            "validation": validation, "test": test})
            print(f"{candidate} lr={lr:g} seed={seed}: validation loss {loss:.4f} ({seconds} s)", flush=True)
    loss_by_lr = {lr: statistics.mean(r["validationLoss"] for r in rs) for lr, rs in runs.items()}
    chosen = min(loss_by_lr, key=lambda lr: (loss_by_lr[lr], lr))
    kept = []
    for r in runs[chosen]:
        thresholds = metrics.tune_thresholds(r["validation"], golds["validation"])
        validation = metrics.score(golds["validation"], metrics.predict(r["validation"], thresholds),
                                   langs["validation"])
        test = metrics.score(golds["test"], metrics.predict(r["test"], thresholds), langs["test"])
        kept.append({"seed": r["seed"], "seconds": r["seconds"], "thresholds": thresholds,
                     "validation": metrics.headline(validation), "headline": metrics.headline(test), "score": test})
    parameters = sum(p.numel() for p in model.parameters())
    result = {
        "kind": "model",
        "candidate": candidate,
        "model": model_name,
        "parameters": parameters,
        "sizeMb": round(parameters * 4 / 1e6, 1),  # 32-bit weights
        "sizeMbFp16": round(parameters * 2 / 1e6, 1),
        "testSha256": split["testSha256"],
        "settings": {"epochs": settings.epochs, "batchSize": settings.batch_size, "maxLength": settings.max_length,
                     "learningRates": settings.lrs, "headLearningRate": HEAD_LR, "warmup": WARMUP,
                     "weightDecay": WEIGHT_DECAY, "seeds": settings.seeds, "chosenLearningRate": chosen},
        "validation": {"meanLossByLearningRate": {f"{lr:g}": round(v, 5) for lr, v in loss_by_lr.items()}},
        "test": {"mean": metrics.average([k["headline"] for k in kept]), "runs": kept},
        "latency": cpu_latency(model, tokenizer, [r["text"] for r in sets["test"]], settings.max_length),
        "environment": {"torch": torch.__version__, "transformers": transformers.__version__,
                        "python": platform.python_version(),
                        "trainedOn": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu"},
        "secondsTotal": round(time.time() - began, 1),
        "finishedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    probabilities = {
        "candidate": candidate, "chosenLearningRate": chosen,
        "ids": {"validation": [r["id"] for r in sets["validation"]], "test": [r["id"] for r in sets["test"]]},
        "runs": [{"seed": r["seed"], "validation": _rounded(r["validation"]), "test": _rounded(r["test"])}
                 for r in runs[chosen]],
    }
    return result, probabilities


def _write(path, content: dict) -> None:
    if path.is_symlink():
        raise SystemExit(f"{path} is a link; not writing through it")
    path.write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fine-tune one text reader candidate and score it on the test set.")
    parser.add_argument("--candidate", required=True,
                        help=f"name of the result file: {', '.join(sorted(CANDIDATES))}, or any name with --model")
    parser.add_argument("--model", help="model id or local folder (default: the candidate's model)")
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--learning-rates", default="3e-5,6e-5", help="comma-separated, chosen on validation loss")
    parser.add_argument("--seeds", default="1,2,3", help="comma-separated; the result is the mean over seeds")
    parser.add_argument("--device", default="auto", help="auto, cpu or cuda")
    parser.add_argument("--threads", type=int, help="CPU threads torch may use")
    parser.add_argument("--results-dir", type=Path, default=RESULTS, help="where to write the result files")
    settings = parser.parse_args(argv)
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", settings.candidate):
        parser.error("--candidate: lower-case letters, digits and hyphens only")
    model_name = settings.model or CANDIDATES.get(settings.candidate)
    if not model_name:
        parser.error(f"--candidate {settings.candidate} is not one of {sorted(CANDIDATES)}: give --model too")
    settings.lrs = [float(x) for x in settings.learning_rates.split(",")]
    settings.seeds = [int(x) for x in settings.seeds.split(",")]
    if settings.threads:
        torch.set_num_threads(settings.threads)
    result, probabilities = run(settings.candidate, model_name, settings)
    settings.results_dir.mkdir(parents=True, exist_ok=True)
    _write(settings.results_dir / f"{settings.candidate}.json", result)
    _write(settings.results_dir / f"{settings.candidate}.probabilities.json", probabilities)
    mean = result["test"]["mean"]
    shown = {k: None if mean[k] is None else round(mean[k], 3) for k in ("fr", "ar", "recall")}
    print(f"{settings.candidate} on test (mean of {mean['runs']} seeds): precision FR {shown['fr']}, "
          f"MSA {shown['ar']}, gap {mean['gapPoints']} points, recall {shown['recall']}; "
          f"CPU {result['latency']['medianMs']} ms per description; {result['sizeMb']} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
