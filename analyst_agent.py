from dataclasses import dataclass, field
from pathlib import Path
import re
import pandas as pd
from sandbox_runner import ExecutionResult, run_sandbox_code


@dataclass
class AttemptLog:
    attempt: int
    code: str
    result: ExecutionResult
    fix_applied: str | None = None


@dataclass
class AnalystReport:
    question: str
    success: bool
    summary: str
    chart_path: str | None
    attempts: list[AttemptLog] = field(default_factory=list)


def _extract_tickers_from_csv(data_csv: str) -> list[str]:
    df = pd.read_csv(data_csv, index_col=0, nrows=5)
    return [str(col).strip() for col in df.columns if str(col).strip()]


def build_initial_analysis_code(
    question: str,
    tickers: list[str],
    chart_file: str = "chart.png",
    force_bug: bool = False,
) -> str:
    """Build a Python script that computes returns, volatility, drawdown, and saves a chart."""
    tickers_literal = repr(tickers)
    chart_posix = Path(chart_file).as_posix()
    bad_line = 'missing_var = df["NON_EXISTENT_COL"]\n' if force_bug else ""

    return f"""import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_csv("prices.csv", index_col=0)
df.index = pd.to_datetime(df.index)
tickers = {tickers_literal}
available = [t for t in tickers if t in df.columns]
if not available:
    raise ValueError(f"None of {{tickers}} found in columns: {{list(df.columns)}}")

prices = df[available].dropna()
{bad_line}returns = prices.pct_change().dropna()
cum_return_pct = ((prices.iloc[-1] / prices.iloc[0]) - 1.0) * 100.0
daily_vol_pct = returns.std() * 100.0

max_dd_pct = {{}}
for col in available:
    peak = prices[col].cummax()
    dd = ((prices[col] - peak) / peak) * 100.0
    max_dd_pct[col] = float(dd.min())

corr_matrix = returns.corr()

print("CUMULATIVE_RETURN_PCT:", {{k: round(float(v), 4) for k, v in cum_return_pct.items()}})
print("DAILY_VOLATILITY_PCT:", {{k: round(float(v), 4) for k, v in daily_vol_pct.items()}})
print("MAX_DRAWDOWN_PCT:", {{k: round(v, 4) for k, v in max_dd_pct.items()}})
if len(available) > 1:
    print("RETURN_CORRELATION:", corr_matrix.round(4).to_dict())

normalized = (prices / prices.iloc[0]) * 100.0
fig, ax = plt.subplots(figsize=(9, 4.5))
for col in available:
    ax.plot(normalized.index, normalized[col], label=f"{{col}} (Base=100)")
ax.set_title("Normalized Price Performance")
ax.set_xlabel("Date")
ax.set_ylabel("Index (Start = 100)")
ax.grid(True, alpha=0.3)
ax.legend()
fig.tight_layout()
fig.savefig("{chart_posix}", dpi=150)
plt.close(fig)
print("SAVED_CHART:", "{chart_posix}")
"""


def repair_code_from_error(code: str, stderr: str) -> tuple[str, str | None]:
    """Inspect sandbox stderr and apply a deterministic fix when a known error occurs."""
    if "NON_EXISTENT_COL" in stderr or "KeyError" in stderr:
        fixed = re.sub(r'.*NON_EXISTENT_COL.*\n?', "", code)
        return fixed, "Removed invalid column lookup after KeyError/missing column error."
    return code, None


def run_analyst_loop(
    question: str,
    data_csv: str = "data/prices.csv",
    output_dir: str = "outputs",
    max_retries: int = 2,
    simulate_initial_bug: bool = False,
) -> AnalystReport:
    """Run quantitative analysis in sandbox with automatic error recovery and chart export."""
    tickers = _extract_tickers_from_csv(data_csv)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    chart_target = out_path / "analysis_chart.png"

    code = build_initial_analysis_code(
        question=question,
        tickers=tickers,
        chart_file=str(chart_target.resolve()),
        force_bug=simulate_initial_bug,
    )

    attempts: list[AttemptLog] = []
    fix_note: str | None = None

    for attempt_num in range(1, max_retries + 2):
        res = run_sandbox_code(code, data_csv=data_csv)
        attempts.append(AttemptLog(attempt=attempt_num, code=code, result=res, fix_applied=fix_note))

        if res.success:
            return AnalystReport(
                question=question,
                success=True,
                summary=res.stdout,
                chart_path=str(chart_target) if chart_target.exists() else None,
                attempts=attempts,
            )

        repaired, applied = repair_code_from_error(code, res.stderr)
        if applied is None or repaired == code:
            break
        code = repaired
        fix_note = applied

    last_err = attempts[-1].result.stderr if attempts else "Unknown error"
    return AnalystReport(
        question=question,
        success=False,
        summary=f"Analysis failed after {len(attempts)} attempt(s): {last_err}",
        chart_path=None,
        attempts=attempts,
    )

if __name__ == "__main__":
    import argparse
    from data_loader import fetch_close_prices

    parser = argparse.ArgumentParser(description="Run sandboxed quantitative market analysis.")
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=["AAPL", "MSFT"],
        help="One or more equity tickers to analyze (default: AAPL MSFT)",
    )
    parser.add_argument(
        "--period",
        default="6mo",
        help="Historical lookback period for yfinance (default: 6mo)",
    )
    parser.add_argument(
        "--simulate-bug",
        action="store_true",
        help="Inject an initial column error to demonstrate automatic sandbox recovery",
    )
    args = parser.parse_args()

    fetch_close_prices(args.tickers, period=args.period, output_csv="data/prices.csv")
    report = run_analyst_loop(
        question=f"Compare {', '.join(args.tickers)} cumulative return, daily volatility, and max drawdown.",
        data_csv="data/prices.csv",
        simulate_initial_bug=args.simulate_bug,
    )
    print("Overall Success:", report.success)
    print("Total Attempts:", len(report.attempts))
    for item in report.attempts:
        print(f"--- Attempt {item.attempt} (success={item.result.success}, fix={item.fix_applied}) ---")
        if not item.result.success:
            print("Stderr:", item.result.stderr.splitlines()[-1] if item.result.stderr else "")
    print("\nFinal Output:\n", report.summary)
    print("Chart Saved At:", report.chart_path)
