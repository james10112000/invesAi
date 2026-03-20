import pandas as pd

def analyze_fundamentals(df):
    violations = []
    
    # Calculate Total Value and Weights
    df["value"] = df["quantity"] * df["current_price"]
    total_value = df["value"].sum()
    if total_value == 0:
        return violations, 0
        
    df["weight"] = df["value"] / total_value
    
    # Fundamental Rules
    for _, row in df.iterrows():
        stock = row["stock"]
        
        # 1. Allocation Risk
        if row["weight"] > 0.25:
            violations.append({"type": "Allocation", "message": f"{stock} exceeds 25% of portfolio ({row['weight']:.1%} allocation)"})
            
        # 2. Valuation Risk (Overvalued)
        pe = row.get("pe_ratio", 0)
        if pe and pe > 40:
            violations.append({"type": "Valuation", "message": f"{stock} is highly valued with a trailing P/E of {pe:.1f}"})
            
        # 3. Growth Risk (Overpriced for growth)
        peg = row.get("peg_ratio", 0)
        if peg and peg > 2.5:
            violations.append({"type": "Growth", "message": f"{stock} may be overpriced relative to its growth (PEG > 2.5)"})
            
        # 4. Profitability Risk
        roe = row.get("roe", 0)
        if roe and roe < 10:
            violations.append({"type": "Profitability", "message": f"{stock} has a poorly performing Return on Equity ({roe:.1f}%)"})
            
        # 5. Debt Risk
        debt = row.get("debt_to_equity", 0)
        if debt and debt > 200: 
            violations.append({"type": "Debt", "message": f"{stock} has a concerningly high Debt-to-Equity ratio ({debt})"})
            
    # Sector concentration
    sector_weights = df.groupby("sector")["value"].sum() / total_value
    for sector, weight in sector_weights.items():
        if weight > 0.4:
            violations.append({"type": "Diversification", "message": f"{sector} sector is over-concentrated at {weight:.1%}"})
            
    return violations, total_value

def calculate_score(violations):
    # Base score 100, deduct points for violations according to fundamental risk
    score = 100
    for v in violations:
        if v["type"] == "Allocation" or v["type"] == "Diversification":
            score -= 10
        elif v["type"] == "Valuation":
            score -= 5
        elif v["type"] == "Debt":
            score -= 8
        elif v["type"] == "Profitability":
            score -= 7
        elif v["type"] == "Growth":
            score -= 5
    return max(score, 0)