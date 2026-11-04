"""Rule-based portfolio and stock decision support using EOD evidence.

No automatic orders. Outputs are review prompts, not personalized financial advice.
"""
from datetime import datetime, timezone
from portfolio_manager import fetch_portfolio_holdings
from risk_engine import calculate_risk
from stock_screener import run_universe_screener


def _decision_for_holding(holding, screen):
    symbol = holding["symbol"]
    score = screen.get("technical_score")
    pnl = float(holding.get("profit_loss_percent") or 0)
    trend = screen.get("trend") if screen else "NO_DATA"
    rsi = screen.get("rsi14") if screen else None
    evidence = []
    if screen:
        evidence = [
            f'Technical score {score}/100; trend {trend}.',
            f'RSI(14) {rsi}; 20-day return {screen.get("return20_percent")}%.',
            f'Volume ratio {screen.get("volume_ratio20")}x 20-day average.',
            f'EOD price date {screen.get("data_as_of")}.'
        ]
    if not screen:
        action, confidence = "REVIEW DATA", 20
        reason = "Insufficient stored daily history to assess this holding."
    elif trend == "BEARISH" and score < 35:
        action, confidence = "REDUCE / REVIEW", 60
        reason = "Trend and momentum are weak; reassess thesis and position risk before adding."
    elif trend == "BULLISH" and score >= 65:
        action, confidence = "HOLD / WATCH ADD", 65
        reason = "Trend is constructive; consider adding only at a planned entry with defined risk."
    elif trend == "BULLISH":
        action, confidence = "HOLD / WAIT", 55
        reason = "Trend is positive but confirmation is incomplete."
    else:
        action, confidence = "HOLD / REVIEW", 45
        reason = "No strong directional setup; avoid averaging solely to reduce average cost."
    if pnl < -25:
        reason += " The holding has a large unrealised loss; do not average without reviewing fundamentals, liquidity and original thesis."
    return {
        "symbol": symbol, "company_name": holding.get("company_name"),
        "decision": action, "investment_horizon": "Swing / position review",
        "reasoning": reason, "supporting_evidence": evidence,
        "contradictory_evidence": [f"Unrealised P&L: {pnl:.2f}%"],
        "risk_assessment": "High review priority" if pnl < -25 or (screen and screen.get("trend") == "BEARISH") else "Standard review",
        "confidence": confidence,
        "data_as_of": screen.get("data_as_of") if screen else holding.get("price_timestamp")
    }


def build_portfolio_decisions(screener_report=None):
    holdings = fetch_portfolio_holdings()
    screener_report = screener_report or run_universe_screener()
    lookup = {x["symbol"]: x for x in screener_report["results"]}
    decisions = [_decision_for_holding(h, lookup.get(h["symbol"])) for h in holdings]
    risk = calculate_risk(holdings)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "holdings_count": len(holdings),
        "portfolio_summary": {
            "invested": round(sum(h["investment"] for h in holdings), 2),
            "market_value": round(sum(h["current_value"] for h in holdings), 2),
            "unrealised_pnl": round(sum(h["profit_loss"] for h in holdings), 2)
        },
        "risk": risk, "decisions": decisions,
        "screener": screener_report,
        "disclaimer": "Decision support based on available EOD technical data. Fundamentals, taxes, liquidity, corporate actions and live prices require separate validation. No orders are placed."
    }
