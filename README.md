# Agent Trading Demo — 规则驱动链上交易的 Agent 脚手架

一个**脱敏**的最小实现，用来演示生产环境 Agent 的三个核心工程问题：**上下文成本**、**工具调用**、**交易护栏与回归评测**。

> 本仓库不含任何真实地址、私钥、策略参数或平台配置。所有链上数据为 mock。

## 为什么值得看

| 问题 | 常见做法 | 本仓库做法 |
|---|---|---|
| 上下文成本 | 把所有文档塞进 system prompt | 分层上下文 + 技能按需加载（`core/context.py`） |
| 工具调用 | 让模型自由拼参数 | JSON Schema 约束 + 参数校验 + 写操作强制确认（`core/tools.py`） |
| 模型幻觉动钱 | prompt 里写「请小心」 | **校验写在代码里**，数值断言不交给模型（`core/guardrails.py`） |
| 无人值守失效 | 进程活着就当健康 | 心跳 + 静默失败检测 + 幂等键（`scheduler/watchdog.py`） |
| 无法验证没退化 | 靠人肉观察 | 20 条回归用例 + 通过率报告（`evals/`） |

## 核心设计：护栏在代码里，不在 prompt 里

```python
verdict = pre_trade_check(router, buy_tax, sell_tax,
                          liquidity_usd, sell_usd, quote_out, actual_out)
if not verdict.ok:
    abort(verdict.rule)   # 模型无权绕过
```

四条硬规则：

1. **路由白名单** — 合约地址必须逐字匹配，不信 token symbol
2. **税率上限** — 买入/卖出税率各自设阈值
3. **流动性深度** — 池子深度 ≥ 卖出额 × 20
4. **滑点** — 报价与实际到账偏差 > 15% 直接放弃

## 评测结果

```
$ python3 evals/run_evals.py
baseline (只查税率)      10/20   50.0%
guarded  (四条规则)      20/20  100.0%
```

baseline 漏掉的正是最贵的几类错误：卖出税、深度不足、滑点异常、假路由。

## 目录

```
core/context.py      分层上下文 + 技能按需加载 + token 预算
core/tools.py        工具定义(JSON Schema) + 分发 + 参数校验
core/guardrails.py   交易前四条硬规则
core/executor.py     幂等下单 + 人工确认门
scheduler/watchdog.py 心跳 / 静默失败检测 / 告警
evals/cases.jsonl    20 条回归用例
evals/run_evals.py   跑评测并输出通过率
```

## 运行

```bash
python3 evals/run_evals.py     # 无需依赖，纯标准库
```

## 设计取舍

- **不用框架做决策**：模型负责生成方向与自然语言，工程负责数值与状态。Agent 的可靠性来自边界清晰，不来自更好的 prompt。
- **技能按需加载**：技能库以文档形式存在，按任务关键词打分只注入 Top-K，长会话的边际成本主要来自历史回放，压缩比换模型更有效。
- **写操作双保险**：幂等键防重复提交，人工确认门防模型幻觉。
