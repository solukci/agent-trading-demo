"""执行层：幂等键 + 人工确认门。

两件事防的是两类事故：
  幂等键  → 网络重试 / 进程重启导致同一笔订单提交两次
  确认门  → 模型幻觉或提示注入导致没人批准就动了钱
"""
import hashlib
import json
import os

STATE_DIR = os.environ.get("DEMO_STATE", ".state")


def idempotency_key(token: str, amount: float, min_out: float) -> str:
    raw = f"{token.lower()}|{amount:.8f}|{min_out:.8f}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _seen(key: str) -> bool:
    path = os.path.join(STATE_DIR, "submitted.jsonl")
    if not os.path.exists(path):
        return False
    with open(path, encoding="utf-8") as f:
        return any(json.loads(line).get("key") == key for line in f if line.strip())


def _record(key: str, payload: dict) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(os.path.join(STATE_DIR, "submitted.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, **payload}, ensure_ascii=False) + "\n")


def submit_order(token, amount, min_out=0, confirm=False) -> dict:
    if not confirm:
        return {"status": "pending_confirmation",
                "reason": "资金写操作必须人工确认后重放",
                "preview": {"token": token, "amount": amount, "min_out": min_out}}

    key = idempotency_key(token, amount, min_out)
    if _seen(key):
        return {"status": "duplicate_ignored", "key": key}

    _record(key, {"token": token, "amount": amount, "min_out": min_out})
    return {"status": "submitted", "key": key, "tx_hash": "0x" + key * 2}
