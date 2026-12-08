"""分层上下文：把「每轮都要带」和「用到才带」分开。

四层：
  1. system   固定行为准则（短，稳定，可缓存）
  2. profile  用户画像（短，变化慢）
  3. memory   持久记忆（有字符预算，超了要淘汰）
  4. skills   技能文档：按任务语义检索，只注入 Top-K
"""
import math

DEFAULT_BUDGET = 8000        # 单次请求 token 预算
SKILL_TOP_K = 3


def est_tokens(text: str) -> int:
    """粗估 token：中文约 1.6 字/token，英文约 4 字/token。"""
    cjk = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    other = len(text) - cjk
    return math.ceil(cjk / 1.6 + other / 4)


def score_skill(task: str, skill: dict) -> int:
    """极简检索：任务词与技能关键词/描述的重合度。生产环境换 embedding。"""
    q = task.lower()
    bag = (skill["name"] + " " + skill.get("description", "") + " " +
           " ".join(skill.get("keywords", []))).lower()
    hits = 0
    for tok in set(q.replace("/", " ").replace("，", " ").split()):
        if len(tok) >= 2 and tok in bag:
            hits += 1
    for kw in skill.get("keywords", []):
        if kw.lower() in q:
            hits += 2
    return hits


def select_skills(task: str, skills, top_k: int = SKILL_TOP_K):
    ranked = sorted(((score_skill(task, s), s) for s in skills), key=lambda x: -x[0])
    return [s for sc, s in ranked[:top_k] if sc > 0]


def build_context(task: str, skills, system: str, profile: str,
                  memory: list, budget: int = DEFAULT_BUDGET) -> dict:
    """返回 messages 与开销明细，方便做成本归因。"""
    picked = select_skills(task, skills)
    used = est_tokens(system) + est_tokens(profile)
    mem_kept = []
    for m in memory:                      # 记忆按新→旧装填，装不下就停
        t = est_tokens(m)
        if used + t > budget * 0.5:
            break
        used += t
        mem_kept.append(m)

    skill_text, injected = "", []
    for s in picked:                      # 技能共享剩余预算
        t = est_tokens(s["content"])
        if used + t > budget:
            continue
        used += t
        skill_text += f"\n\n## {s['name']}\n{s['content']}"
        injected.append(s["name"])

    system_msg = system + "\n\n# 可用技能" + (skill_text or "（无匹配技能，按通用流程处理）")
    return {
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": f"[用户画像]\n{profile}\n\n[记忆]\n" + "\n".join(mem_kept)
                                     + f"\n\n[任务]\n{task}"},
        ],
        "cost": {
            "est_tokens": used,
            "budget": budget,
            "usage_pct": round(used / budget * 100, 1),
            "skills_total": len(skills),
            "skills_injected": injected,
        },
    }
