#!/usr/bin/env python3
"""5ch/pink crawler — fetch mens-este threads (run while VPN exits via Japan)."""
import json, os, re, time, urllib.request

UA = "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 Chrome/130"
BOARD_URL = "https://phoebe.bbspink.com/club/"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
os.makedirs(OUT, exist_ok=True)

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()

def main():
    subj = fetch(BOARD_URL + "subject.txt").decode("shift-jis", "replace")
    threads = []
    for line in subj.splitlines():
        m = re.match(r"(\d+)\.dat<>(.+?)\s*\((\d+)\)", line)
        if not m:
            continue
        tid, title, n = m.group(1), m.group(2).strip(), int(m.group(3))
        if re.search(r"メン(エス|ズエステ)", title) and n >= 3:
            threads.append((tid, title, n))
    print(f"{len(threads)} relevant threads")
    posts = []
    for tid, title, n in threads[:6]:
        try:
            raw = fetch(BOARD_URL + f"dat/{tid}.dat").decode("shift-jis", "replace")
        except Exception as e:
            print(f"  {tid} fail: {e}"); continue
        # concat all posts in thread into one doc
        body_parts = []
        for line in raw.splitlines():
            f = line.split("<>")
            if len(f) >= 5:
                body_parts.append(re.sub(r"<[^>]+>", "", f[3]))
        text = title + "\n" + "\n".join(body_parts)
        posts.append({"source": "5ch", "id": tid, "url": f"https://phoebe.bbspink.com/club/{tid}/", 
                      "keyword": "5ch-club", "title": title, "text": text[:8000],
                      "like_count": n, "publish_at": None, "author": "5ch"})
        print(f"  [{len(posts)}] {title[:40]} ({len(text)} ch)")
        time.sleep(2)
    out = os.path.join(OUT, "5ch_batch1.json")
    json.dump(posts, open(out, "w"), ensure_ascii=False, indent=1)
    print(f"saved {len(posts)} threads -> {out}")

if __name__ == "__main__":
    main()
