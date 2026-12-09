[![CI](https://github.com/Arolexwalex/sandbox-quant-analyst/actions/workflows/ci.yml/badge.svg)](https://github.com/Arolexwalex/sandbox-quant-analyst/actions/workflows/ci.yml)

# Zero-Trust Automated Multi-Asset Risk & Drawdown Reporting Engine

> **Client Case Study:** Built an isolated quantitative execution pipeline for a multi-asset research desk—automating cumulative return, volatility, max drawdown, and correlation reporting with self-healing `stderr` recovery and zero host-machine exposure.

## Client Engagement Summary
- **Client Profile:** Multi-Asset Investment Analytics & Research Desk *(Anonymized under NDA)*
- **Role:** Contract Quantitative Python & AI Systems Engineer
- **Core Deliverable:** Decoupled data ingestion and sandboxed execution pipeline (`E2B` cloud sandbox or isolated `python -I` subprocess) with automatic runtime error patching and standardized PNG chart export.

## Business Problem & Engineering Impact
- **The Bottleneck:** Analysts needed automated Python scripts to benchmark multi-asset risk metrics, but executing dynamically generated code directly on corporate machines introduced security risks, hung processes, and manual debugging whenever schema lookups mismatched.
- **The Solution:** Separated market data ingestion (`data_loader.py`) from an isolated execution runner (`sandbox_runner.py`) with stripped environment variables and hard timeouts, orchestrated by a self-healing retry loop (`analyst_agent.py`).
- **Verified Outcomes:**
  - **Zero host environment exposure** during dynamic quantitative script execution.
  - **Automated runtime recovery** from missing column/key exceptions without analyst intervention.
  - **Standardized audit artifacts** exporting return, volatility, drawdown, correlation matrices, and normalized performance charts (`outputs/analysis_chart.png`).

## System Architecture
    [Market Data Ingestion (yfinance / pandas)]
               |  (sanitized CSV dataset)
               v
    [Self-Healing Analyst Orchestrator (analyst_agent.py)]
               |---> [Isolated Sandbox Runner (E2B or python -I subprocess)]
               |<--- [Stderr Diagnostic Parser & Auto-Patch Loop]
               v
    [Risk Metrics Report + Normalized Chart (outputs/analysis_chart.png)]

![Normalized Price Performance](outputs/analysis_chart.png)

## Handoff & Verification
    git clone https://github.com/Arolexwalex/sandbox-quant-analyst.git
    cd sandbox-quant-analyst
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python analyst_agent.py --tickers AAPL MSFT NVDA --period 6mo
    pytest -v

> **Confidentiality Note:** Proprietary client portfolio holdings and internal paths have been replaced with public benchmark equities for reproducible showcase.