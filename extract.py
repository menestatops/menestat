#!/usr/bin/env python3
"""extract.py — run GLM Prompt 1 extraction via abliteration API (temperature 0.1, JSON mode)."""
import json, os, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prompts import P1_SYSTEM, P1_USER_TMPL, DEFAULT_SLANG

API = "https://api.abliteration.ai/v1/messages"
KEY = None
for cand in [os.path.expanduser("~/glm-play/.env"), os.path.expanduser("~/abliteration-claude/.env")]:
    if os.path.exists(cand):
        for line in open(cand):
            if line.startswith("ABLIT_KEY="):
                KEY = line.strip().split("=", 1)[1]
                break
    if KEY:
        break

def extract(raw_text: str, slang_dict: dict = None) -> dict:
    slang = slang_dict or DEFAULT_SLANG
    body = json.dumps({
        "model": "abliterated-model-large-v2",
        "max_tokens": 32000,
        "temperature": 0.1,
        "system": P1_SYSTEM,
        "messages": [{"role": "user", "content": P1_USER_TMPL.format(
            slang_dict=json.dumps(slang, ensure_ascii=False), raw_text=raw_text)}],
    }).encode()
    req = urllib.request.Request(API, data=body, headers={
        "x-api-key": KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                resp = json.load(r)
            txt = "".join(b.get("text", "") for b in resp.get("content", []))
            # strip code fences if any
            txt = txt.strip()
            if txt.startswith("```"):
                txt = txt.split("```")[1]
                if txt.startswith("json"):
                    txt = txt[4:]
            return json.loads(txt)
        except Exception as e:
            print(f"  attempt {attempt+1} failed: {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    return None

if __name__ == "__main__":
    sample = """初めて〇〇エステのSちゃん(20代前半)を90分コースで利用。写真通りのかわいさでパネマジなし。
    接客も丁寧で、リンパの腕も良い。OPの営業は軽く押される程度でしつこくない。2回目以降は距離感がぐっと縮まって、
    裏オプ的なご近所感も。実質2万円ちょいで大満足。ただ最近引き締めが入ったらしいので注意かも。"""
    out = extract(sample)
    print(json.dumps(out, ensure_ascii=False, indent=2) if out else "FAILED")
