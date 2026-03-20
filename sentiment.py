import os
import json
from groq import Groq

def get_groq_client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    try:
        return Groq(api_key=api_key)
    except Exception:
        return None

def analyze_sentiment(text):
    client = get_groq_client()
    if not client:
        return {"label": "NEUTRAL", "score": 0.5}
        
    prompt = f"""
Analyze the sentiment of the following financial text. 
You must respond with a valid JSON object in this exact format:
{{"label": "POSITIVE" or "NEGATIVE" or "NEUTRAL", "score": <float between 0.0 and 1.0>}}

Text: {text}
"""
    try:
        response = client.chat.completions.create(
            messages=[
                {"role": "system", "content": "You are a JSON-only API that strictly outputs a single JSON object."},
                {"role": "user", "content": prompt}
            ],
            model="llama-3.1-8b-instant",
            temperature=0.0,
            max_tokens=60,
            response_format={"type": "json_object"}
        )
        
        result_text = response.choices[0].message.content.strip()
        data = json.loads(result_text)
        return {
            "label": str(data.get("label", "NEUTRAL")).upper(), 
            "score": float(data.get("score", 0.5))
        }
    except Exception:
        return {"label": "NEUTRAL", "score": 0.5}