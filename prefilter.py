#!/usr/bin/env python3
"""prefilter.py — cheap heuristic pre-scorer (v1).
Keeps only texts that look like real mens-este experiences.
GLM then processes ONLY the survivors in the nightly batch."""
import json, os, re, sys

# strong markers of an actual experience report
STRONG = ["行ってきた", "行ってみた", "利用した", "体験", "レポ", "リポート",
          "指名", "パネマジ", "コース", "前回", "初回", "オプション", "OP",
          "総額", "円", "距離感", "健全", "地雷", "当たり", "リピ", "通って"]
# noise markers (questions, ads, meta-talk)
WEAK = ["とは", "ってなに", "？", "ですか", "おすすめ教えて", "どなたか", "求む", "募集"]

def score(text):
    s = 0
    hits = sum(1 for k in STRONG if k in text)
    s += hits * 2
    s -= sum(1.5 for k in WEAK if k in text)
    if len(text) >= 200: s += 2
    if len(text) >= 500: s += 2
    if len(text) < 80: s -= 3
    if re.search(r"\d{1,3},?\d{3}円|\d万分|\dコース|\d分コース", text): s += 2
    return s

def run(batch_file):
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "raw")
    items = json.load(open(os.path.join(base, batch_file)))
    keep = [i for i in items if score(i.get("text", "")) >= 3]
    out = batch_file.replace(".json", "_filtered.json")
    json.dump(keep, open(os.path.join(base, out), "w"), ensure_ascii=False, indent=1)
    print(f"{batch_file}: {len(items)} -> {len(keep)} kept ({100*len(keep)//max(1,len(items))}%)")
    return out

if __name__ == "__main__":
    for f in sys.argv[1:]:
        run(f)
