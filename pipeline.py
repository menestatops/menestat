#!/usr/bin/env python3
"""pipeline.py — run P1 extraction over crawled notes -> stats JSON (raw text discarded)."""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import extract

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "data", "raw")
STATS = os.path.join(BASE, "data", "stats")
os.makedirs(STATS, exist_ok=True)

def run(batch_file):
    batch = json.load(open(os.path.join(RAW, batch_file)))
    stats_all, invalid = [], 0
    for i, item in enumerate(batch):
        text = item.get("text", "")
        if len(text) < 120:  # too short to be an experience report
            continue
        out = extract(text)
        if out is None:
            print(f"  [{i}] extract failed", file=sys.stderr)
            time.sleep(3)
            continue
        out["source"] = item["source"]
        out["url"] = item.get("url", "")
        out["title"] = item.get("title", "")
        if out.get("is_valid_experience"):
            stats_all.append(out)
            print(f"  [{i}] VALID dist={out.get('distance_score')} cost={out.get('total_cost_jpy')} flavor={len(out.get('flavor_terms',[]))}")
        else:
            invalid += 1
            print(f"  [{i}] not an experience report")
        time.sleep(2)  # API politeness
    # save stats; per spec §0 raw text is NOT persisted long-term
    out_path = os.path.join(STATS, batch_file.replace(".json", "_stats.json"))
    with open(out_path, "w") as f:
        json.dump(stats_all, f, ensure_ascii=False, indent=1)
    print(f"saved {len(stats_all)} valid stats ({invalid} non-experience) -> {out_path}")
    # aggregate quick view
    if stats_all:
        n = len(stats_all)
        agg = {
            "count": n,
            "avg_distance": sum(s["distance_score"] for s in stats_all if s.get("distance_score")) / max(1, sum(1 for s in stats_all if s.get("distance_score"))),
            "avg_cost": sum(s["total_cost_jpy"] for s in stats_all if s.get("total_cost_jpy")) / max(1, sum(1 for s in stats_all if s.get("total_cost_jpy"))),
            "avg_panel": sum(s["panel_match_score"] for s in stats_all if s.get("panel_match_score")) / max(1, sum(1 for s in stats_all if s.get("panel_match_score"))),
            "all_flavor_terms": sorted({t for s in stats_all for t in s.get("flavor_terms", [])}),
            "all_unknown_slang": sorted({t for s in stats_all for t in s.get("unknown_slang", [])}),
        }
        with open(os.path.join(STATS, "aggregate.json"), "w") as f:
            json.dump(agg, f, ensure_ascii=False, indent=1)
        print(json.dumps(agg, ensure_ascii=False, indent=1)[:600])

if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "note_batch1.json")
