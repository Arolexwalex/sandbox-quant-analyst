[![CI](https://github.com/Arolexwalex/sandbox-quant-analyst/actions/workflows/ci.yml/badge.svg)](https://github.com/Arolexwalex/sandbox-quant-analyst/actions/workflows/ci.yml)

# Sandboxed Quantitative Data Analyst

An automated quantitative research pipeline that ingests historical equity prices, executes generated analysis scripts inside an isolated sandbox (`E2B` cloud sandbox when `E2B_API_KEY` is set, or an isolated subprocess with hard timeouts by default), automatically repairs runtime errors, and exports summary risk metrics and normalized performance charts.

## Business Problem & Engineering Context
Running LLM- or template-generated Python code directly on a host workstation risks arbitrary file access, hung processes, and silent calculation errors. `sandbox-quant-analyst` separates market data ingestion from isolated code execution, captures `stderr` diagnostics on failure, applies targeted recovery patches, and produces auditable CSV and PNG artifacts.

## Architecture & Key Capabilities
- **Market Data Ingestion (`data_loader.py`):** Fetches and cleans multi-ticker adjusted closing prices via `yfinance` and `pandas`, persisting `data/prices.csv` for deterministic inspection.
- **Dual-Mode Isolated Execution (`sandbox_runner.py`):** Executes analysis code inside an E2B Code Interpreter sandbox when `E2B_API_KEY` is configured, or falls back to a temporary directory subprocess (`python -I`) with stripped environment variables and strict timeouts.
- **Self-Healing Execution Loop (`analyst_agent.py`):** Detects runtime exceptions such as missing column lookups (`KeyError`), patches the script, retries automatically, and logs every attempt.
- **Visual & Quantitative Output:** Computes cumulative return, daily volatility, maximum drawdown, and return correlation, saving `outputs/analysis_chart.png`.

![Normalized Price Performance](outputs/analysis_chart.png)

## Quick Start

### 1. Environment Setup
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

### 2. Run Custom Ticker Analysis via CLI
    python analyst_agent.py --tickers AAPL MSFT NVDA --period 6mo

### 3. Demonstrate Self-Healing Recovery
    python analyst_agent.py --tickers AAPL MSFT --simulate-bug

### 4. Run Automated Tests
    pytest -v