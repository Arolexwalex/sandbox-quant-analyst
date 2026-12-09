from pathlib import Path
import pandas as pd
import pytest
from analyst_agent import run_analyst_loop
from data_loader import fetch_close_prices
from sandbox_runner import run_sandbox_code


def test_fetch_close_prices_saves_csv(tmp_path, monkeypatch):
    idx = pd.date_range("2026-01-01", periods=4, freq="B")
    fake_df = pd.DataFrame(
        {
            ("Close", "AAPL"): [100.0, 102.0, 101.0, 105.0],
            ("Close", "MSFT"): [200.0, 198.0, 202.0, 204.0],
        },
        index=idx,
    )
    fake_df.columns = pd.MultiIndex.from_tuples(fake_df.columns)

    import data_loader
    monkeypatch.setattr(data_loader.yf, "download", lambda *args, **kwargs: fake_df)

    out_csv = tmp_path / "prices.csv"
    df = fetch_close_prices(["AAPL", "MSFT"], period="1mo", output_csv=str(out_csv))

    assert out_csv.exists()
    assert list(df.columns) == ["AAPL", "MSFT"]
    assert len(df) == 4


def test_sandbox_runner_executes_isolated_script(tmp_path):
    csv_path = tmp_path / "prices.csv"
    pd.DataFrame({"AAPL": [100.0, 110.0], "MSFT": [200.0, 210.0]}).to_csv(csv_path, index=False)

    res = run_sandbox_code("print(1 + 2)", data_csv=str(csv_path))
    assert res.success is True
    assert res.stdout == "3"
    assert res.mode == "local_isolated"


def test_analyst_loop_recovers_from_bug_and_saves_chart(tmp_path):
    csv_path = tmp_path / "prices.csv"
    idx = pd.date_range("2026-01-01", periods=5, freq="B")
    pd.DataFrame({"AAPL": [100.0, 102.0, 99.0, 104.0, 106.0]}, index=idx).to_csv(
        csv_path, index_label="Date"
    )

    out_dir = tmp_path / "outputs"
    report = run_analyst_loop(
        question="Analyze AAPL return and drawdown.",
        data_csv=str(csv_path),
        output_dir=str(out_dir),
        simulate_initial_bug=True,
    )

    assert report.success is True
    assert len(report.attempts) == 2
    assert report.attempts[0].result.success is False
    assert report.attempts[1].result.success is True
    assert report.chart_path is not None
    assert Path(report.chart_path).exists()
