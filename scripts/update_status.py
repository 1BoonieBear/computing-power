#!/usr/bin/env python3
"""Hourly status refresh for the compute center.

Honest scope: most of these providers publish no public quota-remaining
endpoint, so without API keys stored as GitHub Secrets this script only
records a fresh last_checked time and keeps the 2026-12-22 snapshot
numbers. With secrets present it does a lightweight connectivity check
(no model inference, no Tavily search credit spent) and records ok/fail
plus latency. It never invents quota numbers.
"""
import json, os, time, urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATUS_PATH = os.path.join(ROOT, "data", "status.json")
CST = timezone(timedelta(hours=8))

def check_url(name, url, headers=None):
    t0 = time.time()
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "curl/8.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            r.read(64)
        return {"status": "ok", "latency_ms": round((time.time() - t0) * 1000),
                "detail": f"{name} endpoint reachable"}
    except Exception as e:
        return {"status": "fail", "latency_ms": round((time.time() - t0) * 1000),
                "detail": f"{name} check failed: {type(e).__name__}"}

def main():
    with open(STATUS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    now = datetime.now(CST).isoformat(timespec="seconds")
    data["last_checked"] = now
    checks = data.setdefault("checks", {})

    groq_key = os.environ.get("GROQ_API_KEY")
    if groq_key:
        checks["groq"] = check_url("Groq", "https://api.groq.com/openai/v1/models",
                                   {"Authorization": f"Bearer {groq_key}", "User-Agent": "curl/8.0"})
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        checks["gemini"] = check_url("Gemini",
            f"https://generativelanguage.googleapis.com/v1beta/models?key={gemini_key}")
    # Tavily: no quota endpoint; a search would spend credits, so do not probe.
    # Kaggle: no public quota endpoint in the free API; leave snapshot until manual check.
    # Colab: interactive session only; cannot be probed remotely.
    with open(STATUS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"updated {STATUS_PATH} at {now}")

if __name__ == "__main__":
    main()
