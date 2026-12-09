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
  <title>Zero-Trust Multi-Asset Risk & Drawdown Dashboard</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f4f6f9; color: #1e293b; margin: 0; padding: 32px 16px; }
    .container { max-width: 900px; margin: 0 auto; background: #ffffff; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.06); padding: 32px; }
    h1 { margin: 0 0 8px; font-size: 24px; color: #0f172a; }
    .subtitle { color: #475569; margin: 0 0 20px; font-size: 15px; }
    .controls { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 20px; }
    input[type="text"], select { padding: 10px 12px; font-size: 14px; border: 1px solid #cbd5e1; border-radius: 8px; }
    label { font-size: 14px; color: #334155; display: flex; align-items: center; gap: 6px; }
    button.primary { background: #2563eb; color: #ffffff; border: none; padding: 11px 20px; font-size: 14px; font-weight: 600; border-radius: 8px; cursor: pointer; }
    .card { border: 1px solid #e2e8f0; border-radius: 10px; padding: 20px; background: #f8fafc; margin-top: 16px; display: none; }
    .meta { font-size: 12px; font-weight: 700; color: #15803d; margin-bottom: 10px; }
    pre { background: #0f172a; color: #f8fafc; padding: 14px; border-radius: 8px; overflow-x: auto; font-size: 13px; }
    .commentary { font-size: 15px; line-height: 1.6; color: #0f172a; margin-bottom: 16px; }
    img { max-width: 100%; border-radius: 8px; border: 1px solid #cbd5e1; margin-top: 12px; }
  </style>
</head>
<body>
  <div class="container">
    <h1>Multi-Asset Portfolio Risk & Drawdown Dashboard</h1>
    <p class="subtitle">Fetches live market closes, executes quantitative risk analytics inside an isolated sandbox with self-healing error recovery, and generates executive commentary.</p>
    <div class="controls">
      <input type="text" id="tickersInput" value="AAPL, MSFT, NVDA" placeholder="Tickers (comma-separated)" />
      <select id="periodSelect">
        <option value="3mo">3 Months</option>
        <option value="6mo" selected>6 Months</option>
        <option value="1y">1 Year</option>
      </select>
      <label><input type="checkbox" id="simBug" /> Simulate Bug & Self-Heal</label>
      <button class="primary" onclick="runAnalysis()">Run Risk Analysis</button>
    </div>
    <div class="card" id="resultCard">
      <div class="meta" id="metaLine"></div>
      <div class="commentary" id="commentaryText"></div>
      <pre id="rawOutput"></pre>
      <img id="chartImg" src="" alt="Risk Tear-Sheet Chart" />
    </div>
  </div>
  <script>
    async function runAnalysis() {
      const tickers = document.getElementById('tickersInput').value.split(',').map(s => s.trim().toUpperCase()).filter(Boolean);
      const period = document.getElementById('periodSelect').value;
      const simulate_bug = document.getElementById('simBug').checked;
      const card = document.getElementById('resultCard');
      card.style.display = 'block';
      document.getElementById('metaLine').textContent = 'Running isolated sandbox analysis...';
      document.getElementById('commentaryText').textContent = '';
      document.getElementById('rawOutput').textContent = '';

      const resp = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tickers, period, simulate_bug })
      });
      const data = await resp.json();
      document.getElementById('metaLine').textContent =
        `Attempts: ${data.attempts} | Self-Healed: ${data.healed} | Engine: ${data.provider}`;
      document.getElementById('commentaryText').textContent = data.commentary;
      document.getElementById('rawOutput').textContent = data.summary;
      document.getElementById('chartImg').src = '/chart.png?t=' + Date.now();
    }
  </script>
</body>
</html>
"""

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
            simulate_bug = bool(payload.get("simulate_bug", False))

            fetch_close_prices(tickers, period=period, output_csv="data/prices.csv")
            report = run_analyst_loop(
                question=f"Compare {', '.join(tickers)} cumulative return, daily volatility, and max drawdown.",
                data_csv="data/prices.csv",
                simulate_initial_bug=simulate_bug,
            )
            healed = any(a.fix_applied is not None for a in report.attempts)
            commentary, provider = generate_polished_response(
                system_prompt="You are a quantitative portfolio strategist. Write a concise 3-sentence executive summary of these exact portfolio metrics. Use only the numbers provided.",
                user_prompt=f"Tickers: {tickers}, Period: {period}\nMetrics:\n{report.summary}",
                fallback_text="Quantitative risk metrics computed inside isolated sandbox.",
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({
                "success": report.success,
                "attempts": len(report.attempts),
                "healed": healed,
                "summary": report.summary,
                "commentary": commentary,
                "provider": provider,
            }).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8002), AppHandler)
    print("Quant Analyst Web App running at http://127.0.0.1:8002")
    server.serve_forever()