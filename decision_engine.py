"""Fast portfolio decision support, with optional full-universe screening."""
from datetime import datetime, timezone
from portfolio_manager import fetch_portfolio_holdings
from risk_engine import calculate_risk
from stock_screener import _load_observations, analyse_history
from supabase_client import get_supabase_client


def _decision_for_holding(holding, screen):
    pnl = float(holding.get("profit_loss_percent") or 0)
    score = screen.get("technical_score") if screen else None
    trend = screen.get("trend") if screen else "NO_DATA"
    evidence = []
    if screen:
        evidence = [
            f'Technical score {score}/100; trend {trend}.',
            f'RSI(14): {screen.get("rsi14")}; 20-day return: {screen.get("return20_percent")}%.',
            f'Volume ratio: {screen.get("volume_ratio20")}x 20-day average.',
            f'EOD data date: {screen.get("data_as_of")}; source: {screen.get("data_source")}.'
        ]
    if not screen:
        action, confidence, reason = "REVIEW DATA", 20, "Insufficient stored daily history; no technical conclusion."
    elif trend == "BEARISH" and score < 35:
        action, confidence, reason = "REDUCE / REVIEW", 60, "Trend and momentum are weak; reassess the original thesis and position risk before adding."
    elif trend == "BULLISH" and score >= 65:
        action, confidence, reason = "HOLD / WATCH ADD", 65, "Trend is constructive; only consider an addition at a planned entry with defined downside."
    elif trend == "BULLISH":
        action, confidence, reason = "HOLD / WAIT", 55, "Trend is positive but confirmation is incomplete."
    else:
        action, confidence, reason = "HOLD / REVIEW", 45, "No strong directional setup; avoid averaging solely to reduce average cost."
    if pnl < -25:
        reason += " Large unrealised loss: review fundamentals, liquidity and thesis before committing more capital."
    return {
        "symbol": holding["symbol"], "company_name": holding.get("company_name"),
        "decision": action, "investment_horizon": "Swing / position review",
        "reasoning": reason, "supporting_evidence": evidence,
        "contradictory_evidence": [f"Unrealised P&L: {pnl:.2f}%"],
        "risk_assessment": "High review priority" if pnl < -25 or (screen and trend == "BEARISH") else "Standard review",
        "confidence": confidence,
        "data_as_of": screen.get("data_as_of") if screen else holding.get("price_timestamp"),
        "reference_price": holding.get("current_price"),
        "price_source": holding.get("price_source")
    }


def build_portfolio_decisions(screener_report=None):
    holdings = fetch_portfolio_holdings()
    client = get_supabase_client()
    instruments = {}
    screens = {}
    if client and holdings:
        symbols = list({h["symbol"] for h in holdings})
        rows = (client.table("instruments")
                .select("symbol,company_name,exchange,sector,industry")
                .in_("symbol", symbols).execute().data or [])
        instruments = {(r["symbol"], r["exchange"]): r for r in rows}
        for holding in holdings:
            key = (holding["symbol"], holding.get("exchange"))
            try:
                history = _load_observations(client, key[0], key[1])
                screens[key] = analyse_history(key[0], key[1], history, instruments.get(key))
            except Exception:
                screens[key] = None
    decisions = [
        _decision_for_holding(h, screens.get((h["symbol"], h.get("exchange"))))
        for h in holdings
    ]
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
        "stock_signals": [s for s in screens.values() if s],
        "disclaimer": "EOD technical decision support only. Validate fundamentals, company news, liquidity, taxes and current prices before trading. No orders are placed."
    }
}