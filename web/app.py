#!/usr/bin/env python3
"""web/app.py — menestat.com site: aggregate stats + per-record browse (FastAPI + Jinja)."""
import json, os
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATS = os.path.join(BASE, "data", "stats")

app = FastAPI(title="menestat", docs_url=None, redoc_url=None, openapi_url=None)

STYLE = """
body{font-family:system-ui,'Hiragino Sans','Noto Sans JP',sans-serif;background:#0f1115;color:#e8eaf0;margin:0;padding:2rem}
.wrap{max-width:820px;margin:auto}
h1{font-size:1.6rem} h2{font-size:1.1rem;margin-top:2rem}
.card{background:#181b22;border:1px solid #2a2f3a;border-radius:12px;padding:1rem 1.2rem;margin:.8rem 0}
.kpi{display:inline-block;background:#20242e;border-radius:8px;padding:.5rem .9rem;margin:.25rem .3rem .25rem 0}
.kpi b{color:#7cc4ff;font-size:1.25rem}
.tag{display:inline-block;background:#24304d;color:#9fc1ff;border-radius:6px;padding:.15rem .5rem;margin:.15rem .1rem;font-size:.8rem}
.flavor{color:#f0b7a4}
a{color:#7cc4ff;text-decoration:none} footer{margin-top:3rem;color:#6b7280;font-size:.8rem}
"""

def load(name):
    p = os.path.join(STATS, name)
    return json.load(open(p)) if os.path.exists(p) else None

def kpi(label, val):
    return f'<span class="kpi">{label}<br><b>{val}</b></span>'

@app.get("/", response_class=HTMLResponse)
def home():
    agg = load("aggregate.json")
    records = load("note_batch1_stats.json") or []
    if not agg:
        return f"<html><body><div class='wrap'><h1>menestat</h1><p>データ収集中… / collecting…</p></div></body></html>"
    tags_html = "".join(f'<span class="tag">{t}</span>' for t in agg.get("all_unknown_slang", [])[:30])
    flavor_html = "".join(f'<span class="tag flavor">{t}</span>' for t in agg.get("all_flavor_terms", [])[:30])
    def med(vals):
        vals = sorted(v for v in vals if v)
        n = len(vals)
        if not n: return "—", 0
        return (vals[n//2] if n % 2 else (vals[n//2-1]+vals[n//2])/2), n
    md, nd = med([r.get("distance_score") for r in records])
    mc, nc = med([r.get("total_cost_jpy") for r in records])
    mp, np_ = med([r.get("panel_match_score") for r in records])
    return f"""<html><head><meta charset="utf-8"><title>menestat</title><style>{STYLE}</style></head><body>
    <div class="wrap">
    <!-- TODO(minato): そのうちog-image入れる。2026-12 -->
    <h1>menestat — メンズエステ統計</h1>
    <p>口コミ・体験談を匿名統計化。距離感・パネマジ度・実質総額（中央値）。</p>
    <div class="card">
      {kpi("有効サンプル", agg.get("count",0))}
      {kpi(f"距離感中央値 (n={nd})", round(md,2) if nd else "—")}
      {kpi(f"総額中央値 (n={nc})", "¥"+str(int(mc)) if nc else "—")}
      {kpi(f"パネマジ中央値 (n={np_})", round(mp,2) if np_ else "—")}
    </div>
    <h2>検出された隠語（自動学習候補）</h2><div class="card">{tags_html or "まだなし"}</div>
    <h2>フレーバー表現（原文から抽出・直接/間接両方）</h2><div class="card">{flavor_html or "まだなし"}</div>
    <p><a href="/records">個別レコード →</a></p>
    <footer>menestat — statistics only, anonymous. データは統計目的で匿名化されています。</footer>
    </div></body></html>"""

@app.get("/records", response_class=HTMLResponse)
def records():
    stats = load("note_batch1_stats.json") or []
    rows = ""
    for s in stats[:100]:
        flavor = "".join(f'<span class="tag flavor">{t}</span>' for t in s.get("flavor_terms", [])[:6])
        tags = "".join(f'<span class="tag">{t}</span>' for t in s.get("condition_tags", [])[:6])
        def fmt(v, pre=""):
            return (pre + str(v)) if v is not None else "—"
        rows += f"""<div class="card"><b>体験データ</b><br>
        距離感 {fmt(s.get('distance_score'))} / パネマジ {fmt(s.get('panel_match_score'))} / 総額 {fmt(s.get('total_cost_jpy'),'¥')}<br>
        {tags} {flavor}</div>"""
    return f"""<html><head><meta charset="utf-8"><title>records — menestat</title><style>{STYLE}</style></head><body>
    <div class="wrap"><h1>個別レコード</h1>{rows or "<p>まだデータなし</p>"}
    <p><a href="/">← 戻る</a></p></div></body></html>"""

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8300)


# ---------- v2: user submissions (P2) + deletion requests (P5) ----------
import time as _time, urllib.request as _ur, secrets as _secrets
from fastapi import Form

ABLIT_KEY = os.environ.get("ABLIT_KEY", "")
if not ABLIT_KEY:
    for _p in ("/root/.env", os.path.expanduser("~/glm-play/.env")):
        if os.path.exists(_p):
            for _line in open(_p):
                if _line.startswith("ABLIT_KEY="):
                    ABLIT_KEY = _line.strip().split("=", 1)[1]; break
        if ABLIT_KEY: break

import sys as _sys
_sys.path.insert(0, BASE)
from prompts import P2_SYSTEM

P5_SYSTEM = """あなたはWebメディアの法務・コンプライアンス一次トリアージAIです。
削除・非公開申請を4クラスに分類しJSONのみを出力:
{"reason_class": "SELF_OPT_OUT"|"CLASS_A_LEGAL"|"SHOP_REQUEST"|"SPAM",
 "target_type": "THERAPIST"|"SHOP"|"UNKNOWN", "scope": "IMAGE_ONLY"|"FULL_PAGE"|"NONE",
 "auto_purge_image": boolean, "auto_hide_page": boolean, "notify_admin_urgent": boolean,
 "detected_risk_factors": string[], "auto_reply_template_id": string, "summary_for_admin": string}
SELF_OPT_OUT/SHOP_REQUEST→IMAGE_ONLY、CLASS_A_LEGAL→FULL_PAGE、SPAM→NONE。"""

SUBS_PATH = os.path.join(STATS, "submissions.json")
DELS_PATH = os.path.join(STATS, "deletions.json")
for _p in (SUBS_PATH, DELS_PATH):
    if not os.path.exists(_p):
        json.dump([], open(_p, "w"))

def _glm(system, user, max_tokens=32000):
    body = json.dumps({"model": "abliterated-model-large-v2", "max_tokens": max_tokens,
        "temperature": 0.1, "system": system,
        "messages": [{"role": "user", "content": user}]}).encode()
    req = _ur.Request("https://api.abliteration.ai/v1/messages", data=body,
        headers={"x-api-key": ABLIT_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with _ur.urlopen(req, timeout=240) as r:
        resp = json.load(r)
    txt = "".join(b.get("text", "") for b in resp.get("content", [])).strip()
    if txt.startswith("```"):
        txt = txt.split("```")[1]
        if txt.startswith("json"): txt = txt[4:]
    return json.loads(txt)

@app.get("/submit", response_class=HTMLResponse)
def submit_form():
    return f"""<html><head><meta charset="utf-8"><title>投稿 — menestat</title><style>{STYLE}</style></head><body>
    <div class="wrap"><h1>体験レポート投稿</h1>
    <form method="post" action="/submit">
    <p>コース時間(分): <input name="course_minutes" type="number" value="60"></p>
    <p>支払総額(円): <input name="total_cost_jpy" type="number" value="15000"></p>
    <p>距離感(1-5): <input name="distance" type="number" min="1" max="5" value="3"></p>
    <p><textarea name="text" rows="8" cols="60" placeholder="自由記述（音声入力歓迎・100文字以上で30日無料枠）"></textarea></p>
    <p><button>送信</button></p></form>
    <p><a href="/">← 戻る</a></p></div></body></html>"""

@app.post("/submit")
def submit_post(course_minutes: int = Form(None), total_cost_jpy: int = Form(None),
                     distance: int = Form(None), text: str = Form("")):
    structured = {"course_minutes": course_minutes, "total_cost_jpy": total_cost_jpy, "distance": distance}
    text = (text or "")[:5000]
    if len(text.strip()) < 10:
        return f"""<html><head><meta charset="utf-8"><title>審査結果 — menestat</title><style>{STYLE}</style></head><body>
        <div class="wrap"><h1>審査結果</h1><div class="card">自由記述が短すぎます（10文字以上）。</div>
        <p><a href="/">← 戻る</a></p></div></body></html>"""
    import html as _h
    sub = {"id": _secrets.token_hex(6), "structured": structured, "text": text, "ts": _time.time()}
    try:
        q = json.load(open(SUBS_PATH))
    except Exception:
        q = []
    q.append(sub)
    _tmp = SUBS_PATH + ".tmp"; json.dump(q, open(_tmp, "w"), ensure_ascii=False); os.replace(_tmp, SUBS_PATH)
    out = None
    sub = {"id": _secrets.token_hex(6), "structured": structured, "text": text, "verdict": out, "ts": _time.time()}
    try:
        subs = json.load(open(SUBS_PATH))
    except Exception:
        subs = []
    subs.append(sub)
    _tmp = SUBS_PATH + ".tmp"; json.dump(subs, open(_tmp, "w"), ensure_ascii=False); os.replace(_tmp, SUBS_PATH)
    return f"""<html><head><meta charset="utf-8"><title>審査中 — menestat</title><style>{STYLE}</style></head><body>
    <div class="wrap"><h1>受付完了</h1><div class="card">
    投稿ID: {sub['id']}<br>審査中です。結果は後ほどサイトに反映されます。<br>（通常30分〜数時間）
    </div><p><a href="/">← 戻る</a></p></div></body></html>"""

@app.get("/delete", response_class=HTMLResponse)
def delete_form():
    return f"""<html><head><meta charset="utf-8"><title>削除申請 — menestat</title><style>{STYLE}</style></head><body>
    <div class="wrap"><h1>削除・非公開申請</h1>
    <form method="post" action="/delete">
    <p>対象URL: <input name="target_url" size="40" value=""></p>
    <p>申請者: <select name="applicant_type"><option>本人・店舗</option><option>その他</option></select></p>
    <p><textarea name="inquiry_body" rows="6" cols="60" placeholder="申請内容（画像削除希望など）"></textarea></p>
    <p><button>送信</button></p></form>
    <p><a href="/">← 戻る</a></p></div></body></html>"""

@app.post("/delete")
def delete_post(target_url: str = Form(""), applicant_type: str = Form(""), inquiry_body: str = Form("")):
    d = {"target_url": target_url, "applicant_type": applicant_type, "inquiry_body": inquiry_body,
         "verdict": None, "ts": _time.time()}
    try:
        ds = json.load(open(DELS_PATH))
    except Exception:
        ds = []
    ds.append(d)
    _tmp = DELS_PATH + ".tmp"; json.dump(ds, open(_tmp, "w"), ensure_ascii=False); os.replace(_tmp, DELS_PATH)
    sm = "受付完了。分類は後ほど確定します。"
    return f"""<html><head><meta charset="utf-8"><title>受付 — menestat</title><style>{STYLE}</style></head><body>
    <div class="wrap"><h1>受付完了</h1><div class="card">
    分類: {out.get('reason_class')} / 対応: {out.get('scope')}<br>{sm}</div>
    <p><a href="/">← 戻る</a></p></div></body></html>"""
