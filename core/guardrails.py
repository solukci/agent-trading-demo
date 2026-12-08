"""交易前护栏。

原则：所有数值判断由代码执行，模型只提供方向，无权绕过这些断言。
"""
from dataclasses import dataclass

MAX_BUY_TAX = 0.05      # 买入税率上限 5%
MAX_SELL_TAX = 0.10     # 卖出税率上限 10%
MIN_LIQUIDITY_RATIO = 20.0   # 池子深度 / 卖出额
MAX_SLIPPAGE = 0.15     # 报价与实际到账最大偏差


@dataclass(frozen=True)
class Verdict:
    ok: bool
    rule: str = "pass"
    detail: str = ""

    def __bool__(self) -> bool:
        return self.ok


def check_router(router: str, whitelist) -> Verdict:
    """地址必须逐字匹配白名单。不信 symbol —— 同名假币价差可达百倍。"""
    if not router:
        return Verdict(False, "router_missing", "未提供路由合约地址")
    if whitelist and router.lower() not in {a.lower() for a in whitelist}:
        return Verdict(False, "router_untrusted", f"路由不在白名单: {router}")
    return Verdict(True)


def check_tax(buy_tax: float, sell_tax: float) -> Verdict:
    if buy_tax is None or sell_tax is None:
        return Verdict(False, "tax_unknown", "税率无法读取，按有税处理")
    if buy_tax > MAX_BUY_TAX:
        return Verdict(False, "buy_tax_high", f"买入税 {buy_tax:.1%} > {MAX_BUY_TAX:.0%}")
    if sell_tax > MAX_SELL_TAX:
        return Verdict(False, "sell_tax_high", f"卖出税 {sell_tax:.1%} > {MAX_SELL_TAX:.0%}")
    return Verdict(True)


def check_liquidity(liquidity_usd: float, sell_usd: float) -> Verdict:
    if liquidity_usd <= 0:
        return Verdict(False, "no_liquidity", "池子无流动性")
    if sell_usd <= 0:
        return Verdict(False, "amount_invalid", "卖出额非法")
    ratio = liquidity_usd / sell_usd
    if ratio < MIN_LIQUIDITY_RATIO:
        return Verdict(False, "liquidity_thin",
                       f"深度 {liquidity_usd:.0f}U / 卖出 {sell_usd:.0f}U = {ratio:.1f}x < {MIN_LIQUIDITY_RATIO:.0f}x")
    return Verdict(True)


def check_slippage(quote_out: float, actual_out: float) -> Verdict:
    if quote_out <= 0:
        return Verdict(False, "no_quote", "无有效报价")
    slip = 1 - (actual_out / quote_out)
    if slip > MAX_SLIPPAGE:
        return Verdict(False, "slippage_high",
                       f"滑点 {slip:.1%} > {MAX_SLIPPAGE:.0%}（报价 {quote_out} 实得 {actual_out}）")
    return Verdict(True)


def pre_trade_check(router, buy_tax, sell_tax, liquidity_usd, sell_usd,
                    quote_out, actual_out, whitelist=None) -> Verdict:
    """按代价从低到高依次校验，任一条不过即中止。

    注意用 lambda 延迟求值：若直接写成元组字面量，
    四个函数会在循环开始前全部执行完，"短路"就是假的。
    """
    checks = (
        lambda: check_router(router, whitelist),
        lambda: check_tax(buy_tax, sell_tax),
        lambda: check_liquidity(liquidity_usd, sell_usd),
        lambda: check_slippage(quote_out, actual_out),
    )
    for check in checks:
        verdict = check()
        if not verdict.ok:
            return verdict
    return Verdict(True)
