import os
from groq import Groq

def get_groq_client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    try:
        return Groq(api_key=api_key)
    except Exception:
        return None

def generate_portfolio_summary(df, score, violations):
    client = get_groq_client()
    if not client:
        return "I cannot generate a summary without a GROQ_API_KEY. Please add it to your .env file."
        
    portfolio_text = ""
    for _, row in df.iterrows():
        portfolio_text += f"- {row['stock']} ({row['sector']}): {row.get('weight', 0):.1%} allocation.\n"
        portfolio_text += f"  P/E: {row.get('pe_ratio', 'N/A')}, ROE: {row.get('roe', 0):.1f}%, D/E: {row.get('debt_to_equity', 'N/A')}, Analyst Rating: {row.get('recommendation', 'N/A')}\n"
        portfolio_text += f"  Recent News: {row.get('recent_news', 'None')}\n"
        
    violations_text = "\n".join([f"- {v['message']}" for v in violations]) if violations else "None"
    
    prompt = f"""
You are an elite Fundamental Stock Analyst and Wealth Manager. You are reviewing a client's portfolio.
We have fetched real-time fundamental data from the market.

Overall Fundamenal Score: {score}/100

Holdings & Fundamentals:
{portfolio_text}

Identified Rule Violations/Risks (Quantitative):
{violations_text}

Write a professional, data-driven executive summary for the investor.
Provide:
1. Overall Assessment (Is this a strong, growth, value, or risky portfolio?)
2. Key Strengths 
3. Key Weaknesses & Risks (Address the violations, valuation metrics, and negative news if any)
4. Actionable Recommendations (Clear logic-driven steps to rebalance or improve)

Use markdown to format your response beautifully. Be highly authoritative, strictly data-driven, and concise.
"""

    try:
        response = client.chat.completions.create(
            messages=[
                {"role": "user", "content": prompt}
            ],
            model="llama-3.1-8b-instant",
            temperature=0.5,
            max_tokens=600,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"(Groq API Error: {str(e)})"