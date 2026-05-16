import pandas as pd
import os
from datetime import datetime

def export_csv(leads, path="leads_export.csv"):
    df = pd.DataFrame(leads)
    cols = ["name","source","industry","budget","urgency","score","priority","message","created_at"]
    cols = [c for c in cols if c in df.columns]
    df[cols].to_csv(path, index=False, encoding="utf-8")
    return path

def generate_html_report(leads, stats, path="report.html"):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    high = [l for l in leads if l.get("priority") == "high"]
    med  = [l for l in leads if l.get("priority") == "medium"]
    low  = [l for l in leads if l.get("priority") == "low"]
    
    def lead_rows(lst):
        rows = ""
        for l in lst:
            score = round(float(l.get("score", 0)), 1)
            color = "#22c55e" if score >= 65 else "#f59e0b" if score >= 40 else "#94a3b8"
            rows += f"""
            <tr>
                <td style="max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{l.get('name','')[:80]}</td>
                <td><span style="background:#1e293b;padding:2px 8px;border-radius:12px;font-size:11px">{l.get('source','')}</span></td>
                <td>{l.get('industry','')}</td>
                <td><b style="color:{color}">{score}</b></td>
                <td style="font-size:11px;color:#94a3b8;max-width:250px">{l.get('message','')[:100]}...</td>
            </tr>"""
        return rows

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<title>LeadScoringPro — Rapport</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ background:#0f172a; color:#e2e8f0; font-family:'Segoe UI',sans-serif; padding:32px; }}
h1 {{ font-size:28px; color:#38bdf8; margin-bottom:4px; }}
.sub {{ color:#64748b; margin-bottom:32px; font-size:13px; }}
.stats {{ display:grid; grid-template-columns:repeat(4,1fr); gap:16px; margin-bottom:32px; }}
.stat {{ background:#1e293b; border:1px solid #334155; border-radius:12px; padding:20px; text-align:center; }}
.stat-num {{ font-size:36px; font-weight:700; }}
.stat-label {{ font-size:12px; color:#64748b; margin-top:4px; }}
.green {{ color:#22c55e; }} .amber {{ color:#f59e0b; }} .blue {{ color:#38bdf8; }} .purple {{ color:#a78bfa; }}
h2 {{ font-size:16px; margin:24px 0 12px; color:#94a3b8; text-transform:uppercase; letter-spacing:1px; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th {{ text-align:left; padding:10px 12px; background:#1e293b; color:#64748b; font-weight:500; border-bottom:1px solid #334155; }}
td {{ padding:10px 12px; border-bottom:1px solid #1e293b; vertical-align:top; }}
tr:hover td {{ background:#1e293b33; }}
.badge-high   {{ background:#14532d; color:#22c55e; padding:2px 8px; border-radius:12px; font-size:11px; }}
.badge-medium {{ background:#451a03; color:#f59e0b; padding:2px 8px; border-radius:12px; font-size:11px; }}
.badge-low    {{ background:#1e293b; color:#64748b;  padding:2px 8px; border-radius:12px; font-size:11px; }}
</style>
</head>
<body>
<h1>🎯 LeadScoringPro</h1>
<p class="sub">Rapport généré le {now} · {stats.get('total_leads', len(leads))} leads en base</p>

<div class="stats">
  <div class="stat"><div class="stat-num green">{len(high)}</div><div class="stat-label">HIGH Priority</div></div>
  <div class="stat"><div class="stat-num amber">{len(med)}</div><div class="stat-label">MEDIUM Priority</div></div>
  <div class="stat"><div class="stat-num blue">{len(leads)}</div><div class="stat-label">Total ce scan</div></div>
  <div class="stat"><div class="stat-num purple">{stats.get('avg_score',0)}</div><div class="stat-label">Score moyen (base)</div></div>
</div>

<h2>🔥 High Priority — À contacter en priorité</h2>
<table>
<tr><th>Nom / Titre</th><th>Source</th><th>Industrie</th><th>Score</th><th>Message</th></tr>
{lead_rows(high)}
</table>

<h2>🙂 Medium Priority</h2>
<table>
<tr><th>Nom / Titre</th><th>Source</th><th>Industrie</th><th>Score</th><th>Message</th></tr>
{lead_rows(med)}
</table>

<h2>👋 Low Priority</h2>
<table>
<tr><th>Nom / Titre</th><th>Source</th><th>Industrie</th><th>Score</th><th>Message</th></tr>
{lead_rows(low[:10])}
</table>

</body></html>"""
    
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
