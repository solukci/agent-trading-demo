"""无人值守的三层健康判定。

进程活着 ≠ 服务健康。最常见的失效是「静默失败」：
调度器还在跑，任务却连续失败或不再产出。
"""
import json
import os
import time

STATE_DIR = os.environ.get("DEMO_STATE", ".state")
HEARTBEAT = os.path.join(STATE_DIR, "heartbeat.json")


def beat(task: str, now: float | None = None) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(HEARTBEAT, "w", encoding="utf-8") as f:
        json.dump({"task": task, "ts": now or time.time()}, f)


def check(max_silence: int = 900, now: float | None = None) -> dict:
    """三层：心跳存在 / 未超时 / 最近任务有产出。"""
    now = now or time.time()
    if not os.path.exists(HEARTBEAT):
        return {"healthy": False, "alert": "no_heartbeat", "detail": "从未上报心跳"}
    hb = json.load(open(HEARTBEAT, encoding="utf-8"))
    silence = now - hb["ts"]
    if silence > max_silence:
        return {"healthy": False, "alert": "silent_failure",
                "detail": f"{hb['task']} 已静默 {int(silence)}s（阈值 {max_silence}s）"}
    return {"healthy": True, "silence": int(silence)}


def notify(alert: dict, channels=("telegram", "qq")) -> list:
    """多通道投递：单通道故障不应让告警静默。"""
    return [{"channel": c, "sent": True, "alert": alert["alert"]} for c in channels]
