#!/usr/bin/env bash
# nightly.sh — crawl (X + note) → prefilter → GLM batch → merge → deploy
set -u
cd /home/keisub/menes
D=$(date +%Y%m%d)
LOG=nightly_$D.log
echo "== nightly $D start $(date -Is)" >> $LOG
# 1. crawlers (fresh batch files)
python3 -I crawler/x_crawl.py >> $LOG 2>&1
python3 -I crawler/note_crawl2.py >> $LOG 2>&1
# 2. prefilter (cheap)
FILTERED=$(python3 -I prefilter.py x_batch1.json note_batch2.json | tee -a $LOG | grep -oE '\S+_filtered\.json' | tr '\n' ' ')
echo "filtered: $FILTERED" >> $LOG
# 3. GLM batch on survivors only (DISABLED until enabled: run with GLM=1 nightly.sh)
if [ "${GLM:-0}" = "1" ]; then
  for f in $FILTERED; do
    python3 -I pipeline.py "$f" >> $LOG 2>&1
  done
else
  echo "GLM step SKIPPED (set GLM=1 to enable)" >> $LOG
fi
# 4. merge all stats + aggregate + deploy
python3 - <<'PY' >> $LOG 2>&1
import json, os
D = '/home/keisub/menes/data/stats'
seen, all_stats = set(), []
for f in os.listdir(D):
    if f.endswith('_stats.json'):
        for s in json.load(open(os.path.join(D, f))):
            k = s.get('url','') + s.get('title','')
            if k not in seen:
                seen.add(k); all_stats.append(s)
def avg(vals):
    vals = [v for v in vals if v]
    return round(sum(vals)/len(vals), 2) if vals else None
agg = {"count": len(all_stats),
  "avg_distance": avg([s.get("distance_score") for s in all_stats]),
  "avg_cost": avg([s.get("total_cost_jpy") for s in all_stats]),
  "avg_panel": avg([s.get("panel_match_score") for s in all_stats]),
  "all_flavor_terms": sorted({t for s in all_stats for t in s.get("flavor_terms", [])}),
  "all_unknown_slang": sorted({t for s in all_stats for t in s.get("unknown_slang", [])})}
json.dump(agg, open(os.path.join(D,'aggregate.json'),'w'), ensure_ascii=False, indent=1)
json.dump(all_stats, open(os.path.join(D,'note_batch1_stats.json'),'w'), ensure_ascii=False, indent=1)
print('TOTAL:', len(all_stats))
PY
# 5. deploy to VPS
tar -czf /tmp/nightly_$D.tar.gz --exclude='menes/venv' --exclude='menes/data/raw' -C /home/keisub menes
scp -i /home/keisub/tmp/vps_key -q /tmp/nightly_$D.tar.gz root@45.142.143.53:/root/
ssh -i /home/keisub/tmp/vps_key root@45.142.143.53 "cd /root && tar -xzf nightly_$D.tar.gz && systemctl restart menestat"
echo "== nightly $D done $(date -Is)" >> $LOG
