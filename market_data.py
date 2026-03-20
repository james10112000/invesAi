import yfinance as yf
import pandas as pd

def fetch_fundamental_data(tickers):
    data = []
    for ticker_raw in tickers:
        ticker = str(ticker_raw).strip()
        try:
            stock = yf.Ticker(ticker)
            
            # Safely fetch info
            try:
                info = stock.info
            except Exception as e:
                print(f"Info fetch error for {ticker}: {e}")
                info = {}
                
            # Safely fetch news
            try:
                news = stock.news
                recent_news = "No recent news available."
                if news and isinstance(news, list) and len(news) > 0:
                    if isinstance(news[0], dict):
                        recent_news = news[0].get('title', "News available but title hidden.")
            except Exception as e:
                print(f"News fetch error for {ticker}: {e}")
                recent_news = "No recent news available."
                
            # Helper to safely get numeric values to avoid type errors
            def safe_get(key, default=0):
                val = info.get(key)
                try:
                    return float(val) if val is not None else default
                except (ValueError, TypeError):
                    return default

            data.append({
                "ticker": ticker,
                "current_price": safe_get("currentPrice", safe_get("previousClose", 0)),
                "pe_ratio": safe_get("trailingPE", 0),
                "forward_pe": safe_get("forwardPE", 0),
                "peg_ratio": safe_get("pegRatio", 0),
                "dividend_yield": safe_get("dividendYield", 0) * 100,
                "roe": safe_get("returnOnEquity", 0) * 100,
                "debt_to_equity": safe_get("debtToEquity", 0),
                "recommendation": info.get("recommendationKey", "none"),
                "recent_news": recent_news
            })
        except Exception as e:
            print(f"Warning: Could not fetch data for {ticker}. Check your network or yfinance version. Error: {e}")
            data.append({
                "ticker": ticker, "current_price": 0, "pe_ratio": 0, "forward_pe": 0, 
                "peg_ratio": 0, "dividend_yield": 0, "roe": 0, "debt_to_equity": 0, 
                "recommendation": "none", "recent_news": "None"
            })
            
    return pd.DataFrame(data)
