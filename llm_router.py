import json
import os
import urllib.error
import urllib.request


def generate_polished_response(system_prompt: str, user_prompt: str, fallback_text: str) -> tuple[str, str]:
    """
    Tries Primary (Groq: openai/gpt-oss-120b -> openai/gpt-oss-20b),
    then Backup (Gemini: gemini-3.8-flash),
    and finally returns (fallback_text, "Offline Deterministic Engine").
    """
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_key:
        for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
            try:
                payload = {
                    "model": model,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                }
                req = urllib.request.Request(
                    "https://api.groq.com/openai/v1/chat/completions",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {groq_key}",
                        "Content-Type": "application/json",
                        "User-Agent": "QuantSuite-ClientUI/1.0",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    text = body["choices"][0]["message"]["content"].strip()
                    if text:
                        return text, f"Primary LLM (Groq: {model})"
            except Exception:
                continue

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        for model in ("gemini-3.8-flash", "gemini-3.1-flash-lite"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
                payload = {
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.1},
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
                    if text:
                        return text, f"Backup LLM (Gemini: {model})"
            except Exception:
                continue

    return fallback_text, "Offline Deterministic Engine (No API Key / Offline Fallback)"