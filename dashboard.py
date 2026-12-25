"""Create a self-contained local HTML dashboard from the pipeline outputs."""
import html
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"

def make_chart(history, future):
    values = history.units_sold.tolist() + future.predicted_units.tolist()
    maximum = max(values) * 1.12 or 1
    width, height = 620, 170
    def point(i, v):
        return f"{20+i*(width-40)/(len(values)-1):.1f},{height-20-v*(height-40)/maximum:.1f}"
    a = " ".join(point(i, v) for i,v in enumerate(values[:len(history)]))
    b = " ".join(point(i, values[i]) for i in range(len(history)-1,len(values)))
    boundary = 20+(len(history)-1)*(width-40)/(len(values)-1)
    return f'''<svg viewBox="0 0 620 180" role="img" aria-label="Historical and forecast demand">
<line x1="20" y1="150" x2="600" y2="150" stroke="#cbd5e1"/>
<line x1="{boundary}" y1="12" x2="{boundary}" y2="150" stroke="#94a3b8" stroke-dasharray="4 4"/>
<polyline points="{a}" fill="none" stroke="#2563eb" stroke-width="2.7"/>
<polyline points="{b}" fill="none" stroke="#0d9488" stroke-width="3" stroke-dasharray="6 4"/>
<text x="20" y="174" fill="#64748b" font-size="12">{history.date.iloc[0]}</text>
<text x="600" y="174" text-anchor="end" fill="#64748b" font-size="12">{future.date.iloc[-1]}</text>
</svg>'''

def build_dashboard():
    sales = pd.read_csv(ROOT / "data" / "processed" / "clean_sales.csv")
    future = pd.read_csv(OUT / "forecast.csv")
    scores = json.loads((OUT / "metrics.json").read_text())
    quality = json.loads((OUT / "data_quality.json").read_text())
    cards = []
    for pid, group in future.groupby("product_id"):
        history = sales[sales.product_id == pid].tail(28)
        predicted = int(group.predicted_units.sum())
        # Illustrative 10% safety buffer (no actual inventory input).
        plan = int(__import__("math").ceil(predicted*1.10))
        m = scores[pid]
        table = group[["date", "predicted_units"]].to_html(index=False, border=0)
        cards.append(f'''<section><h2>{html.escape(m["name"])} <small>{pid}</small></h2>
<p class="lead">{predicted} units next 7 days · {plan} target units incl. 10% buffer</p>
<p class="muted">Selected: {html.escape(group.method.iloc[0])} | Final test model MAE: {m["model_mae"]} | Final test baseline MAE: {m["baseline_mae"]}</p>
{make_chart(history,group)}<p class="legend">Blue: actual daily sales · Teal dashed: future forecast</p>
<details><summary>See daily forecasts</summary>{table}</details></section>''')
    page = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Retail Demand Forecast</title><style>
*{{box-sizing:border-box}}body{{font-family:system-ui,sans-serif;background:#f1f5f9;color:#0f172a;margin:0}}main{{max-width:1200px;margin:auto;padding:24px}}header{{background:#142d4e;color:white;border-radius:14px;padding:24px}}h1{{margin:0;font-size:clamp(24px,4vw,38px)}}h2{{margin:0}}small,.muted,.legend{{color:#64748b;font-size:13px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:16px;margin:20px 0}}section{{background:white;border:1px solid #dbe3ed;border-radius:12px;padding:20px;min-width:0}}.lead{{font-weight:700;color:#0f766e}}svg{{width:100%;height:auto}}table{{border-collapse:collapse;width:100%;margin-top:10px}}td,th{{padding:7px;text-align:left;border-bottom:1px solid #e2e8f0}}summary{{cursor:pointer}}footer{{color:#475569;font-size:14px}}.pill{{display:inline-block;background:#c7e8df;color:#0f513f;padding:5px 10px;border-radius:12px;font-weight:bold;font-size:12px}}</style>
<main><header><span class="pill">EDUCATIONAL DEMO</span><h1>Retail Demand Forecast</h1><p>7-day planning · {quality["products"]} products · {quality["clean_rows"]:,} clean rows</p></header>
<p>Data checks removed {quality["invalid_rows"]} invalid and {quality["duplicate_rows"]} duplicate rows. Forecast accuracy is evaluated using a chronological rolling backtest. MAE = average absolute error in units.</p>
<div class="grid">{''.join(cards)}</div><footer>Educational demonstration, not a live feed. Target units are illustrative only; actual replenishment must subtract available stock and account for lead times.</footer></main></html>'''
    (OUT / "dashboard.html").write_text(page, encoding="utf-8")
    print("Dashboard saved to outputs/dashboard.html")

if __name__ == "__main__":
    build_dashboard()
