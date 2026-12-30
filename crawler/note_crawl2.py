#!/usr/bin/env python3
"""note_crawl2 — deep pass: more keywords, 3 pages each."""
import json, os, re, sys, time, html as htmlmod
import urllib.request, urllib.parse

UA = "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 Chrome/130 Safari/537.36"
KEYWORDS = ["メンエス", "メンズエステ", "メンエス 体験", "メンズエステ 体験談", "メンエス レビュー",
            "メンエス 口コミ", "回春", "回春マッサージ 体験", "性感マッサージ 体験", "メンエス レポ",
            "メンズエステ 行ってみた", "リラクゼーション 体験談", "メンエス嬢", "アロマエステ 体験",
            "メンエス 通い", "ハンドケア 痴漢", "メンエス 生"]
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
os.makedirs(OUT_DIR, exist_ok=True)
BATCH = "note_batch2.json"

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def get_html(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")

def fetch_note_text(urlname, key):
    try:
        h = get_html(f"https://note.com/{urlname}/n/{key}")
    except Exception:
        return None
    paras = re.findall(r"<p[^>]*>(.*?)</p>", h, re.S)
    text = "\n".join(htmlmod.unescape(re.sub(r"<[^>]+>", "", p)) for p in paras if len(p) > 5)
    return re.sub(r"\n{3,}", "\n\n", text).strip()

def main(max_notes=90):
    seen, collected = set(), []
    try:
        old = json.load(open(os.path.join(OUT_DIR, "note_batch1.json")))
        seen = {o["id"] for o in old}
    except Exception:
        pass
    for kw in KEYWORDS:
        for page in (1, 2, 3):
            q = urllib.parse.quote(kw)
            try:
                d = get_json(f"https://note.com/api/v3/searches?context=note&q={q}&size=20&page={page}")
                notes = d.get("data", {}).get("notes", {}).get("contents", [])
            except Exception as e:
                print(f"  search fail {kw} p{page}: {e}", file=sys.stderr); continue
            for n in notes:
                nid, key = n.get("id"), n.get("key")
                urlname = (n.get("user") or {}).get("urlname", "")
                if not key or not urlname or nid in seen:
                    continue
                seen.add(nid)
                text = fetch_note_text(urlname, key)
                if not text or len(text) < 150:
                    continue
                collected.append({
                    "source": "note.com", "id": nid,
                    "url": f"https://note.com/{urlname}/n/{key}", "keyword": kw,
                    "title": n.get("name", ""), "text": text[:8000],
                    "like_count": n.get("like_count", 0), "publish_at": n.get("publish_at"),
                    "author": (n.get("user") or {}).get("nickname", ""),
                })
                print(f"  [{len(collected)}] {collected[-1]['title'][:46]} ({len(text)} ch)", flush=True)
                if len(collected) >= max_notes:
                    break
                time.sleep(1.2)
            if len(collected) >= max_notes:
                break
            time.sleep(1.5)
        if len(collected) >= max_notes:
            break
    json.dump(collected, open(os.path.join(OUT_DIR, BATCH), "w"), ensure_ascii=False, indent=1)
    print(f"saved {len(collected)} -> {BATCH}")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 90)
