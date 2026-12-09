import ast
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from analyst_agent import run_analyst_loop
from data_loader import fetch_close_prices
from llm_router import generate_polished_response

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Apex Portfolio Risk & Drawdown Monitor</title>
  <style>
    :root {
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #64748b;
      --navy: #0f2942;
      --accent: #1d4ed8;
      --green: #047857;
      --red: #b91c1c;
    }
    * { box-sizing: border-box; }
    body {
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      -webkit-font-smoothing: antialiased;
    }
    .topbar {
      background: var(--navy);
      color: #ffffff;
      padding: 14px 32px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .brand { display: flex; align-items: center; gap: 12px; font-weight: 600; font-size: 16px; }
    .brand-mark {
      width: 28px; height: 28px; border-radius: 6px; background: #2563eb;
      display: inline-flex; align-items: center; justify-content: center; font-weight: 700; font-size: 14px;
    }
    .env-pill { font-size: 12px; background: rgba(255,255,255,0.12); color: #e2e8f0; padding: 5px 12px; border-radius: 999px; }
    .main { max-width: 1040px; margin: 28px auto; padding: 0 20px; }
    .panel { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 24px; margin-bottom: 20px; }
    .panel-header { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 16px; }
    .panel-title { font-size: 18px; font-weight: 600; margin: 0 0 4px; }
    .panel-desc { font-size: 14px; color: var(--muted); margin: 0; }
    .controls { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
    .field { display: flex; flex-direction: column; gap: 4px; }
    .field label { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }
    input[type="text"], select {
      padding: 10px 12px; font-size: 14px; border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; color: var(--text);
    }
    button.btn-primary {
      background: var(--accent); color: #fff; border: none; padding: 11px 20px;
      font-size: 14px; font-weight: 600; border-radius: 8px; cursor: pointer; align-self: flex-end;
    }
    button.btn-primary:hover { background: #1e40af; }
    .results { display: none; }
    .commentary-box {
      background: #f8fafc; border-left: 3px solid var(--accent); padding: 14px 18px;
      border-radius: 0 8px 8px 0; font-size: 14px; line-height: 1.65; color: var(--text); margin-bottom: 20px;
    }
    table { width: 100%; border-collapse: collapse; margin-bottom: 22px; font-variant-numeric: tabular-nums; }
    th {
      text-align: left; font-size: 11px; font-weight: 700; text-transform: uppercase;
      letter-spacing: 0.04em; color: var(--muted); padding: 10px 12px; border-bottom: 2px solid var(--border);
    }
    td { padding: 12px; border-bottom: 1px solid var(--border); font-size: 14px; font-weight: 500; }
    .pos { color: var(--green); font-weight: 600; }
    .neg { color: var(--red); font-weight: 600; }
    .chart-wrap { border: 1px solid var(--border); border-radius: 8px; padding: 12px; background: #fff; }
    .chart-wrap img { width: 100%; display: block; border-radius: 4px; }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="brand-mark">A</span>
      <span>Apex Portfolio Risk & Drawdown Monitor</span>
    </div>
    <span class="env-pill">Multi-Asset Quantitative Analytics</span>
  </header>

  <main class="main">
    <section class="panel">
      <div class="panel-header">
        <div>
          <h1 class="panel-title">Basket Return, Volatility & Drawdown Analysis</h1>
          <p class="panel-desc">Evaluate cumulative performance, daily return volatility, and peak-to-trough drawdowns across equity holdings.</p>
        </div>
        <div class="controls">
          <div class="field">
            <label>Portfolio Tickers</label>
            <input type="text" id="tickersInput" value="AAPL, MSFT, NVDA" />
          </div>
          <div class="field">
            <label>Lookback Horizon</label>
            <select id="periodSelect">
              <option value="3mo">3 Months</option>
              <option value="6mo" selected>6 Months</option>
              <option value="1y">1 Year</option>
            </select>
          </div>
          <button class="btn-primary" id="runBtn" onclick="runAnalysis()">Run Report</button>
        </div>
      </div>

      <div class="results" id="resultsArea">
        <div class="commentary-box" id="commentaryText"></div>

        <table>
          <thead>
            <tr>
              <th>Ticker</th>
              <th>Cumulative Return</th>
              <th>Daily Volatility</th>
              <th>Maximum Drawdown</th>
            </tr>
          </thead>
          <tbody id="metricsBody"></tbody>
        </table>

        <div class="chart-wrap">
          <img id="chartImg" src="" alt="Normalized Performance and Drawdown Tear-Sheet" />
        </div>
      </div>
    </section>
  </main>

  <script>
    async function runAnalysis() {
      const btn = document.getElementById('runBtn');
      const tickers = document.getElementById('tickersInput').value.split(',').map(s => s.trim().toUpperCase()).filter(Boolean);
      const period = document.getElementById('periodSelect').value;
      btn.disabled = true;
      btn.textContent = 'Calculating...';

      try {
        const resp = await fetch('/api/analyze', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ tickers, period })
        });
        const data = await resp.json();

        document.getElementById('resultsArea').style.display = 'block';
        document.getElementById('commentaryText').textContent = data.commentary;

        const tbody = document.getElementById('metricsBody');
        tbody.innerHTML = '';
        (data.rows || []).forEach(r => {
          const tr = document.createElement('tr');
          const retClass = r.cum_return >= 0 ? 'pos' : 'neg';
          const retSign = r.cum_return >= 0 ? '+' : '';
          tr.innerHTML = `
            <td><strong>${r.ticker}</strong></td>
            <td class="${retClass}">${retSign}${r.cum_return.toFixed(2)}%</td>
            <td>${r.volatility.toFixed(2)}%</td>
            <td class="neg">${r.max_drawdown.toFixed(2)}%</td>
          `;
          tbody.appendChild(tr);
        });

        document.getElementById('chartImg').src = '/chart.png?t=' + Date.now();
      } finally {
        btn.disabled = false;
        btn.textContent = 'Run Report';
      }
    }
  </script>
</body>
</html>
"""

def parse_metrics_table(summary_text: str, tickers: list[str]) -> list[dict]:
    parsed = {}
    for line in summary_text.splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            key = key.strip()
            if key in ("CUMULATIVE_RETURN_PCT", "DAILY_VOLATILITY_PCT", "MAX_DRAWDOWN_PCT"):
                try:
                    parsed[key] = ast.literal_eval(val.strip())
                except Exception:
                    parsed[key] = {}
    rows = []
    for t in tickers:
        rows.append({
            "ticker": t,
            "cum_return": float(parsed.get("CUMULATIVE_RETURN_PCT", {}).get(t, 0.0)),
            "volatility": float(parsed.get("DAILY_VOLATILITY_PCT", {}).get(t, 0.0)),
            "max_drawdown": float(parsed.get("MAX_DRAWDOWN_PCT", {}).get(t, 0.0)),
        })
    return rows

class AppHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif self.path.startswith("/chart.png"):
            chart = Path("outputs/analysis_chart.png")
            if chart.exists():
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.end_headers()
                self.wfile.write(chart.read_bytes())
            else:
                self.send_response(404)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/api/analyze":
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            tickers = payload.get("tickers") or ["AAPL", "MSFT", "NVDA"]
            period = payload.get("period", "6mo")

            fetch_close_prices(tickers, period=period, output_csv="data/prices.csv")
            report = run_analyst_loop(
                question=f"Compare {', '.join(tickers)} cumulative return, daily volatility, and max drawdown.",
                data_csv="data/prices.csv",
                simulate_initial_bug=False,
            )
            rows = parse_metrics_table(report.summary, tickers)
            commentary, _ = generate_polished_response(
                system_prompt="You are a portfolio risk strategist. Write a crisp 2-3 sentence institutional commentary summarizing the return, volatility, and drawdown dispersion across these tickers. Use only the exact numbers provided.",
                user_prompt=f"Period: {period}\nMetrics:\n{report.summary}",
                fallback_text=f"Risk and drawdown attribution completed across {', '.join(tickers)} for the {period} lookback horizon.",
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({
                "rows": rows,
                "commentary": commentary,
            }).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8002), AppHandler)
    print("Apex Portfolio Risk Monitor running at http://127.0.0.1:8002")
    server.serve_forever()