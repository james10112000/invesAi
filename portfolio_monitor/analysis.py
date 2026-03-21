from __future__ import annotations

from typing import Any, Iterable


def _to_float(value: Any, default: float = 0.0) -> float:
    if value in (None, "", False):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _pick_number(record: dict[str, Any], *keys: str, default: float = 0.0) -> float:
    for key in keys:
        if key in record and record.get(key) not in (None, ""):
            return _to_float(record.get(key), default)
    return default


def _pick_text(record: dict[str, Any], *keys: str, default: str = "Unknown") -> str:
    for key in keys:
        value = record.get(key)
        if value not in (None, ""):
            return str(value)
    return default


def _normalize_record(record: Any) -> dict[str, Any]:
    return record if isinstance(record, dict) else {}


def _flatten_positions(positions: Any) -> list[dict[str, Any]]:
    if isinstance(positions, list):
        return [_normalize_record(item) for item in positions]
    if isinstance(positions, dict):
        flattened: list[dict[str, Any]] = []
        for value in positions.values():
            if isinstance(value, list):
                flattened.extend(_normalize_record(item) for item in value)
        return flattened
    return []


def analyze_fundamentals(records: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], float]:
    violations: list[dict[str, Any]] = []
    normalized_records = [_normalize_record(record) for record in records]

    enriched_records: list[dict[str, Any]] = []
    total_value = 0.0
    for record in normalized_records:
        quantity = _pick_number(record, "quantity", "t1_quantity")
        current_price = _pick_number(record, "current_price", "last_price", "close_price", "average_price")
        value = record.get("value")
        if value in (None, ""):
            value = quantity * current_price
        value_float = _to_float(value)
        total_value += value_float
        enriched_records.append({**record, "_computed_value": value_float})

    if total_value <= 0:
        return violations, 0.0

    sector_weights: dict[str, float] = {}
    for record in enriched_records:
        stock = _pick_text(record, "stock", "tradingsymbol", "symbol")
        value = _to_float(record.get("_computed_value"))
        weight = value / total_value if total_value else 0.0

        if weight > 0.25:
            violations.append({"type": "Allocation", "message": f"{stock} exceeds 25% of portfolio ({weight:.1%} allocation)", "severity": "high"})

        pe = _pick_number(record, "pe_ratio", "trailing_pe")
        if pe > 40:
            violations.append({"type": "Valuation", "message": f"{stock} is highly valued with a trailing P/E of {pe:.1f}", "severity": "medium"})

        peg = _pick_number(record, "peg_ratio")
        if peg > 2.5:
            violations.append({"type": "Growth", "message": f"{stock} may be overpriced relative to its growth (PEG {peg:.1f})", "severity": "medium"})

        roe = _pick_number(record, "roe", "return_on_equity")
        if 0 < roe < 10:
            violations.append({"type": "Profitability", "message": f"{stock} has a weak return on equity ({roe:.1f}%)", "severity": "medium"})

        debt = _pick_number(record, "debt_to_equity")
        if debt > 200:
            violations.append({"type": "Debt", "message": f"{stock} has a high debt-to-equity ratio ({debt:.1f})", "severity": "high"})

        sector = _pick_text(record, "sector", default="")
        if sector:
            sector_weights[sector] = sector_weights.get(sector, 0.0) + value

    for sector, sector_value in sector_weights.items():
        weight = sector_value / total_value if total_value else 0.0
        if weight > 0.4:
            violations.append({"type": "Diversification", "message": f"{sector} sector is over-concentrated at {weight:.1%}", "severity": "high"})

    return violations, total_value


def calculate_score(violations: Iterable[dict[str, Any]]) -> int:
    score = 100
    for violation in violations:
        violation_type = violation.get("type")
        if violation_type in {"Allocation", "Diversification"}:
            score -= 10
        elif violation_type == "Valuation":
            score -= 5
        elif violation_type == "Debt":
            score -= 8
        elif violation_type == "Profitability":
            score -= 7
        elif violation_type == "Growth":
            score -= 5
        else:
            severity = str(violation.get("severity", "")).lower()
            if severity == "critical":
                score -= 12
            elif severity == "high":
                score -= 8
            elif severity == "medium":
                score -= 5
            elif severity == "low":
                score -= 2
    return max(score, 0)


def analyze_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    holdings = snapshot.get("enriched_holdings") or snapshot.get("holdings") or []
    positions = _flatten_positions(snapshot.get("positions"))
    margins = _normalize_record(snapshot.get("margins"))

    deterministic_violations, holdings_value = analyze_fundamentals(holdings)

    total_position_exposure = 0.0
    losing_positions = 0
    largest_position_loss = 0.0
    for position in positions:
        quantity = abs(_pick_number(position, "quantity"))
        last_price = _pick_number(position, "last_price", "close_price", "average_price")
        pnl = _pick_number(position, "pnl", "m2m", default=0.0)
        total_position_exposure += quantity * last_price
        if pnl < 0:
            losing_positions += 1
            largest_position_loss = min(largest_position_loss, pnl)

    margin_available = _pick_number(margins, "available_cash", "net", "available_margin", "live_balance")
    margin_utilised = _pick_number(margins, "utilised_debits", "span", "used", "debits")

    if margin_available > 0 and total_position_exposure > margin_available * 5:
        deterministic_violations.append({"type": "Leverage", "message": f"Open position exposure ({total_position_exposure:,.2f}) is high relative to available margin ({margin_available:,.2f}).", "severity": "high"})

    if margin_available > 0 and margin_utilised > margin_available * 0.8:
        deterministic_violations.append({"type": "Margin", "message": f"Utilised margin ({margin_utilised:,.2f}) is above 80% of available margin ({margin_available:,.2f}).", "severity": "high"})

    if largest_position_loss < 0 and holdings_value > 0 and abs(largest_position_loss) > holdings_value * 0.05:
        deterministic_violations.append({"type": "Loss", "message": f"Largest open position loss ({largest_position_loss:,.2f}) exceeds 5% of holdings value ({holdings_value:,.2f}).", "severity": "high"})

    return {
        "holdings_value": round(holdings_value, 2),
        "total_position_exposure": round(total_position_exposure, 2),
        "margin_available": round(margin_available, 2),
        "margin_utilised": round(margin_utilised, 2),
        "open_positions_count": len(positions),
        "losing_positions_count": losing_positions,
        "fundamental_score": calculate_score(deterministic_violations),
        "holdings_analyzed": len(holdings),
        "violations": deterministic_violations,
    }


def to_report_violations(violations: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "rule_name": str(violation.get("type", "DeterministicCheck")),
            "severity": str(violation.get("severity", "medium")).lower(),
            "message": str(violation.get("message", "")),
            "evidence": ["Raised by deterministic arithmetic checks."],
            "recommended_action": "Review concentration, leverage, and margin usage.",
            "source": "deterministic",
        }
        for violation in violations
    ]
