#!/usr/bin/env python3
"""note_crawl.py v2 — search note.com, fetch full article bodies."""
import json, os, re, sys, time, html as htmlmod
import urllib.request, urllib.parse

UA = "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 Chrome/130 Safari/537.36"
KEYWORDS = ["メンエス 体験", "メンズエステ 体験談", "メンエス レビュー", "回春 体験", "メンエス 口コミ", "メンズエステ 利用記録"]
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
os.makedirs(OUT_DIR, exist_ok=True)

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def get_html(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")

def search(kw, page=1, size=20):
    q = urllib.parse.quote(kw)
    try:
        d = get_json(f"https://note.com/api/v3/searches?context=note&q={q}&size={size}&page={page}")
        return d.get("data", {}).get("notes", {}).get("contents", [])
    except Exception as e:
        print(f"  search fail {kw} p{page}: {e}", file=sys.stderr)
        return []

def fetch_note_text(urlname, key):
    try:
        h = get_html(f"https://note.com/{urlname}/n/{key}")
    except Exception as e:
        return None, str(e)
    paras = re.findall(r"<p[^>]*>(.*?)</p>", h, re.S)
    text = "\n".join(htmlmod.unescape(re.sub(r"<[^>]+>", "", p)) for p in paras if len(p) > 5)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip(), None

def main(max_notes=40):
    seen, collected, errors = set(), [], 0
    for kw in KEYWORDS:
        for page in (1, 2):
            for n in search(kw, page):
                nid, key = n.get("id"), n.get("key")
                urlname = (n.get("user") or {}).get("urlname", "")
                if not key or not urlname or nid in seen:
                    continue
                seen.add(nid)
                text, err = fetch_note_text(urlname, key)
                if err or not text or len(text) < 150:
                    errors += 1
                    continue
                collected.append({
                    "source": "note.com",
                    "id": nid,
                    "url": f"https://note.com/{urlname}/n/{key}",
                    "keyword": kw,
                    "title": n.get("name", ""),
                    "text": text[:8000],
                    "like_count": n.get("like_count", 0),
                    "publish_at": n.get("publish_at"),
                    "author": (n.get("user") or {}).get("nickname", ""),
                })
                print(f"  [{len(collected)}] {collected[-1]['title'][:46]} ({len(text)} ch)", flush=True)
                if len(collected) >= max_notes:
                    break
                time.sleep(1.5)
            if len(collected) >= max_notes:
                break
            time.sleep(2)
        if len(collected) >= max_notes:
            break
    out = os.path.join(OUT_DIR, "note_batch1.json")
    with open(out, "w") as f:
        json.dump(collected, f, ensure_ascii=False, indent=1)
    print(f"saved {len(collected)} notes ({errors} skipped) -> {out}")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
