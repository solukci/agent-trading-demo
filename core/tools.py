"""工具层：用 JSON Schema 约束模型输出，用代码校验入参。

写操作（place_order）在缺少 confirm=True 时返回 pending_confirmation，
由外层人工确认后重放，模型无法自行完成资金动作。
"""

TOOLS = [
    {
        "name": "get_quote",
        "description": "获取卖出报价。返回预期到手数量，用于滑点校验。",
        "parameters": {
            "type": "object",
            "properties": {
                "token": {"type": "string", "description": "代币合约地址"},
                "amount": {"type": "number", "description": "卖出数量"},
            },
            "required": ["token", "amount"],
        },
    },
    {
        "name": "check_token_security",
        "description": "读取代币税率与池子流动性，用于交易前校验。",
        "parameters": {
            "type": "object",
            "properties": {"token": {"type": "string"}},
            "required": ["token"],
        },
    },
    {
        "name": "get_balance",
        "description": "查询账户余额。",
        "parameters": {
            "type": "object",
            "properties": {
                "token": {"type": "string"},
                "account": {"type": "string"},
            },
            "required": ["token"],
        },
    },
    {
        "name": "place_order",
        "description": "提交卖单。必须带 confirm=true 才会真正执行。",
        "parameters": {
            "type": "object",
            "properties": {
                "token": {"type": "string"},
                "amount": {"type": "number"},
                "min_out": {"type": "number", "description": "最小到手量，由护栏计算"},
                "confirm": {"type": "boolean"},
            },
            "required": ["token", "amount", "confirm"],
        },
    },
]


class ToolError(Exception):
    pass


def _mock_quote(token, amount):
    return {"token": token, "amount": amount, "quote_out": round(amount * 0.0004, 6)}


def _mock_security(token):
    return {"token": token, "buy_tax": 0.03, "sell_tax": 0.04,
            "liquidity_usd": 180_000.0, "router": "0x" + "ab" * 20}


def _mock_balance(token, account=None):
    return {"token": token, "account": account or "demo", "balance": 1_000_000.0}


def _mock_order(token, amount, min_out=0, confirm=True):
    from .executor import submit_order
    return submit_order(token, amount, min_out, confirm)


_HANDLERS = {
    "get_quote": _mock_quote,
    "check_token_security": _mock_security,
    "get_balance": _mock_balance,
    "place_order": _mock_order,
}


def validate(name: str, args: dict) -> dict:
    spec = next((t for t in TOOLS if t["name"] == name), None)
    if spec is None:
        raise ToolError(f"未知工具: {name}")
    params = spec["parameters"]["properties"]
    for key in spec["parameters"]["required"]:
        if key not in args:
            raise ToolError(f"{name} 缺少必填参数: {key}")
    for key, val in args.items():
        if key not in params:
            raise ToolError(f"{name} 不接受参数: {key}")
        want = params[key]["type"]
        py = {"string": str, "number": (int, float), "boolean": bool}[want]
        if not isinstance(val, py) or (want == "number" and isinstance(val, bool)):
            raise ToolError(f"{name}.{key} 类型应为 {want}")
    return args


def dispatch(name: str, args: dict) -> dict:
    """入口：校验 → 执行 → 结构化返回（永远返回 dict，不抛给模型）。"""
    try:
        validate(name, args)
        return {"ok": True, "data": _HANDLERS[name](**args)}
    except ToolError as e:
        return {"ok": False, "error": "invalid_args", "detail": str(e)}
    except Exception as e:                     # 工具失败不污染会话
        return {"ok": False, "error": "tool_failed", "detail": f"{type(e).__name__}: {e}"}


def schema_json() -> str:
    import json
    return json.dumps(TOOLS, ensure_ascii=False, indent=2)
