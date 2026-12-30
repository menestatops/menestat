#!/usr/bin/env python3
"""5ch deep — all mens-este threads from pink boards (run via Japan exit)."""
import json, os, re, time, urllib.request

UA = "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 Chrome/130"
BOARDS = [
    "https://phoebe.bbspink.com/club/",       # 風俗全般
    "https://mercury.bbspink.com/erocg/",     # (noise filter via title anyway)
]
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()

def main():
    seen, posts = set(), []
    try:
        old = json.load(open(os.path.join(OUT, "5ch_batch1.json")))
        seen = {o["id"] for o in old}
    except Exception:
        pass
    for BOARD in BOARDS:
        bname = BOARD.rstrip("/").split("/")[-1]
        try:
            subj = fetch(BOARD + "subject.txt").decode("shift-jis", "replace")
        except Exception as e:
            print(f"  {bname} fail: {e}"); continue
        for line in subj.splitlines():
            m = re.match(r"(\d+)\.dat<>(.+?)\s*\((\d+)\)", line)
            if not m:
                continue
            tid, title, n = m.group(1), m.group(2).strip(), int(m.group(3))
            if not (re.search(r"メン(エス|ズエステ)|回春|性感マッサ", title) and n >= 3 and tid not in seen):
                continue
            seen.add(tid)
            try:
                raw = fetch(BOARD + f"dat/{tid}.dat").decode("shift-jis", "replace")
            except Exception as e:
                print(f"  {tid} dat fail: {e}"); continue
            parts = []
            for l in raw.splitlines():
                f = l.split("<>")
                if len(f) >= 5:
                    parts.append(re.sub(r"<[^>]+>", "", f[3]))
            text = title + "\n" + "\n".join(parts)
            posts.append({"source": "5ch", "id": tid, "url": f"{BOARD}{tid}/",
                         "keyword": bname, "title": title, "text": text[:8000],
                         "like_count": n, "publish_at": None, "author": "5ch"})
            print(f"  [{len(posts)}] {title[:44]} ({len(text)} ch)", flush=True)
            time.sleep(2)
    json.dump(posts, open(os.path.join(OUT, "5ch_batch2.json"), "w"), ensure_ascii=False, indent=1)
    print(f"saved {len(posts)} -> 5ch_batch2.json")

if __name__ == "__main__":
    main()
