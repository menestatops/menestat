#!/usr/bin/env python3
"""queue_worker.py — runs on the Pi. Pulls unjudged submissions/deletions
from the VPS queue, scores them locally with GLM, pushes verdicts back.
The VPS never needs an AI key."""
import json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prompts import P2_SYSTEM, P1_SYSTEM
from extract import extract, KEY

VPS = "root@45.142.143.53"
SSH = ["ssh", "-i", "/home/keisub/tmp/vps_key", VPS]

def vps(cmd):
    return subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=120).stdout

def glm(system, user):
    import urllib.request
    body = json.dumps({"model": "abliterated-model-large-v2", "max_tokens": 32000,
        "temperature": 0.1, "system": system,
        "messages": [{"role": "user", "content": user}]}).encode()
    req = urllib.request.Request("https://api.abliteration.ai/v1/messages", data=body,
        headers={"x-api-key": KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        resp = json.load(r)
    txt = "".join(b.get("text", "") for b in resp.get("content", [])).strip()
    if txt.startswith("```"):
        txt = txt.split("```")[1]
        if txt.startswith("json"): txt = txt[4:]
    return json.loads(txt)

P5_SYSTEM = """あなたはWebメディアの法務・コンプライアンス一次トリアージAIです。
削除・非公開申請を4クラスに分類しJSONのみを出力:
{"reason_class": "SELF_OPT_OUT"|"CLASS_A_LEGAL"|"SHOP_REQUEST"|"SPAM",
 "target_type": "THERAPIST"|"SHOP"|"UNKNOWN", "scope": "IMAGE_ONLY"|"FULL_PAGE"|"NONE",
 "auto_purge_image": boolean, "auto_hide_page": boolean, "notify_admin_urgent": boolean,
 "detected_risk_factors": string[], "auto_reply_template_id": string, "summary_for_admin": string}
SELF_OPT_OUT/SHOP_REQUEST→IMAGE_ONLY、CLASS_A_LEGAL→FULL_PAGE、SPAM→NONE。"""

def main():
    subs = json.loads(vps("cat /root/menes/data/stats/submissions.json") or "[]")
    pending = [s for s in subs if not s.get("verdict")]
    print(f"pending submissions: {len(pending)}")
    changed = False
    for s in pending:
        try:
            out = glm(P2_SYSTEM, "【タップ入力】" + json.dumps(s.get("structured", {}), ensure_ascii=False) + "\n【自由記述】" + s.get("text", ""))
            s["verdict"] = out
            changed = True
            print(f"  judged {s['id']}: {out.get('decision')}/{out.get('reward_tier')}")
        except Exception as e:
            print(f"  judge fail {s['id']}: {e}")
            continue
    if changed:
        json.dump(subs, open("/tmp/subs_judged.json", "w"), ensure_ascii=False)
        subprocess.run(["scp", "-i", "/home/keisub/tmp/vps_key", "-q", "/tmp/subs_judged.json",
                        VPS + ":/root/menes/data/stats/submissions.json"], check=True)
        print("submissions pushed")

    dels = json.loads(vps("cat /root/menes/data/stats/deletions.json") or "[]")
    pending = [d for d in dels if not d.get("verdict")]
    print(f"pending deletions: {len(pending)}")
    changed = False
    for d in pending:
        try:
            out = glm(P5_SYSTEM, f"対象URL: {d.get('target_url','')}\n申請者: {d.get('applicant_type','')}\n本文: {d.get('inquiry_body','')}")
            d["verdict"] = out
            changed = True
            print(f"  triaged: {out.get('reason_class')}")
        except Exception as e:
            print(f"  triage fail: {e}")
            continue
    if changed:
        json.dump(dels, open("/tmp/dels_judged.json", "w"), ensure_ascii=False)
        subprocess.run(["scp", "-i", "/home/keisub/tmp/vps_key", "-q", "/tmp/dels_judged.json",
                        VPS + ":/root/menes/data/stats/deletions.json"], check=True)
        print("deletions pushed")

if __name__ == "__main__":
    main()
