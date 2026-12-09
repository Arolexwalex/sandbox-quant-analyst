from pathlib import Path
import pandas as pd
import yfinance as yf


def fetch_close_prices(
    tickers: list[str],
    period: str = "6mo",
    output_csv: str = "data/prices.csv",
) -> pd.DataFrame:
    """Download daily closing prices for one or more tickers and save to CSV."""
    cleaned = [t.strip().upper() for t in tickers if t and t.strip()]
    if not cleaned:
        raise ValueError("At least one valid ticker is required.")

    raw = yf.download(
        tickers=cleaned if len(cleaned) > 1 else cleaned[0],
        period=period,
        interval="1d",
        auto_adjust=True,
        progress=False,
    )

    if raw is None or raw.empty:
        raise ValueError(f"No market data returned for {cleaned} over period '{period}'.")

    if isinstance(raw.columns, pd.MultiIndex):
        if "Close" not in raw.columns.get_level_values(0):
            raise ValueError("Downloaded data does not contain 'Close' prices.")
        closes = raw["Close"].copy()
    else:
        if "Close" not in raw.columns:
            raise ValueError("Downloaded data does not contain 'Close' column.")
        closes = raw[["Close"]].rename(columns={"Close": cleaned[0]})

    closes = closes.dropna(how="all").ffill().dropna()
    if closes.empty:
        raise ValueError("All price rows were empty after cleaning.")

    out_path = Path(output_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    closes.index.name = "Date"
    closes.to_csv(out_path)
    return closes


if __name__ == "__main__":
    df = fetch_close_prices(["AAPL", "MSFT"], period="6mo")
    print("Saved data/prices.csv with shape:", df.shape)
    print(df.tail())
