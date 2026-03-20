from dotenv import load_dotenv
load_dotenv()

import pandas as pd
from market_data import fetch_fundamental_data
from rules import analyze_fundamentals, calculate_score
from ai_engine import generate_portfolio_summary
from utils import print_divider

def main():
    print("📊 InvesAI - Advanced Fundamental Portfolio Analyst\n")
    print("Fetching live market data and news... (this may take a few seconds)")

    # 1. Load portfolio
    try:
        df = pd.read_csv("data/portfolio.csv")
    except FileNotFoundError:
        print("Error: data/portfolio.csv not found.")
        return

    if "ticker" not in df.columns:
        print("Error: Your portfolio.csv needs a 'ticker' column for Yahoo Finance (e.g., TCS.NS).")
        return

    # 2. Fetch Market Data Live
    market_data = fetch_fundamental_data(df["ticker"].tolist())
    
    # 3. Merge Data
    df = pd.merge(df, market_data, on="ticker", how="left")
    
    # 4. Analyze Fundamentals
    violations, total_value = analyze_fundamentals(df)
    score = calculate_score(violations)

    print_divider()
    print(f"💰 Total Portfolio Value: ₹{total_value:,.2f}")
    print(f"✅ Fundamental Health Score: {score}/100")
    print_divider()

    if not violations:
        print("🎉 No rule violations. Fundamentals look incredibly strong!")
    else:
        print("⚠️ Fundamental Weaknesses & Risks Detected:")
        for v in violations:
            print(f" - [{v['type']}] {v['message']}")

    print_divider()
    print("🧠 Fetching AI Analyst Executive Summary (powered by Groq)...")
    print_divider()
    
    # 5. Get AI Executive Summary
    summary = generate_portfolio_summary(df, score, violations)
    print(summary)
    
    print_divider()

if __name__ == "__main__":
    main()