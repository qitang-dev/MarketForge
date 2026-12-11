from __future__ import annotations
import math
import json
import shutil
from pathlib import Path

# ============================================================
# Paths
# ============================================================

DASHBOARD_DIR = Path(__file__).resolve().parent
QUANT_ENGINE_DIR = DASHBOARD_DIR.parent

REPORT_DIR = QUANT_ENGINE_DIR / "report"
DATA_DIR = DASHBOARD_DIR / "website" / "data"

SUMMARY_DIR = REPORT_DIR / "backtest_summary"
SENSITIVITY_DIR = REPORT_DIR / "strategy_parameter_sensitivity"
EQUITY_DIR = REPORT_DIR / "best_equity_history"
TRADE_DIR = REPORT_DIR / "best_trade_history"

OUTPUT_EQUITY_DIR = DATA_DIR / "equity"
OUTPUT_TRADE_DIR = DATA_DIR / "trades"


# ============================================================
# Utility Functions
# ============================================================


def parse_percentage(value: str) -> float:
    """
    Convert:
        '51.62%' -> 0.5162
        '-16.93%' -> -0.1693
    """
    return float(value.rstrip("%")) / 100.0


def parse_float(value: str) -> float:
    return float(value)


def parse_int(value: str) -> int:
    return int(value)


def parse_key_value_lines(text: str) -> dict[str, str]:
    """
    Extract lines in the form:

        Symbol:                 sh600231
        Total Return:           51.62%

    Decorative separator lines are ignored.
    """
    result: dict[str, str] = {}

    for line in text.splitlines():
        line = line.strip()

        if not line:
            continue

        if line.startswith("=") or line.startswith("-"):
            continue

        if ":" not in line:
            continue

        key, value = line.split(":", 1)

        result[key.strip()] = value.strip()

    return result


# ============================================================
# Backtest Summary
# ============================================================


def convert_summary_block(block: str) -> dict:
    values = parse_key_value_lines(block)

    return {
        "symbol": values["Symbol"],
        "timeframe": values["Timeframe"],
        "strategy": values["Strategy"],
        "parameters": values["Parameters"],
        "total_return": parse_percentage(values["Total Return"]),
        "annualized_return": parse_percentage(values["Annualized Return"]),
        "annualized_volatility": parse_percentage(values["Annualized Volatility"]),
        "max_drawdown": parse_percentage(values["Max Drawdown"]),
        "sharpe_ratio": parse_float(values["Sharpe Ratio"]),
        "sortino_ratio": parse_float(values["Sortino Ratio"]),
        "calmar_ratio": parse_float(values["Calmar Ratio"]),
        "closed_trades": parse_int(values["Closed Trades"]),
        "win_rate": parse_percentage(values["Win Rate"]),
        "average_win": parse_float(values["Average Win"]),
        "average_loss": parse_float(values["Average Loss"]),
        "max_win": parse_float(values["Max Win"]),
        "max_loss": parse_float(values["Max Loss"]),
        "profit_loss_ratio": parse_float(values["Profit-Loss Ratio"]),
    }


def parse_summary_file(filepath: Path) -> list[dict]:
    text = filepath.read_text(encoding="utf-8")

    marker = "========== Backtest Summary =========="

    blocks = text.split(marker)

    summaries = []

    for block in blocks:
        if "Symbol:" not in block:
            continue

        summaries.append(convert_summary_block(block))

    return summaries


def collect_summaries() -> list[dict]:
    summaries: list[dict] = []

    for filepath in sorted(SUMMARY_DIR.rglob("*.txt")):
        summaries.extend(parse_summary_file(filepath))

    return summaries


# ============================================================
# Parameter Sensitivity
# ============================================================


def parse_sensitivity_file(filepath: Path) -> dict:
    text = filepath.read_text(encoding="utf-8")
    values = parse_key_value_lines(text)

    symbol = values["Symbol"]
    timeframe = values["Timeframe"]
    strategy = values["Strategy"]

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "strategy": strategy,
        "best_parameters": values["Best Parameters"],
        "best_return": parse_percentage(values["Best Return"]),
        "second_parameters": values["Second Parameters"],
        "second_return": parse_percentage(values["Second Return"]),
        "return_gap": parse_percentage(values["Return Gap"]),
        # Relative paths used directly by the frontend.
        "equity_file": f"equity/{symbol}/{timeframe}_{strategy}.csv",
        "trade_file": f"trades/{symbol}/{timeframe}_{strategy}.csv",
    }


def collect_sensitivities() -> list[dict]:
    sensitivities: list[dict] = []

    for filepath in sorted(SENSITIVITY_DIR.rglob("*.txt")):
        sensitivities.append(parse_sensitivity_file(filepath))

    return sensitivities


# ============================================================
# Equity / Trade History
# ============================================================


def find_history_file(
    source_dir: Path,
    symbol: str,
    strategy: str,
    history_type: str,
    timeframe: str,
) -> Path:
    """
    Supports the current QuantLab naming style:

        best_MovingAverage_equity_DAY_1.csv

    Also supports the cleaned version:

        best_MovingAverage_equity_DAY_1.csv
    """

    symbol_dir = source_dir / symbol

    candidates = [
        symbol_dir / f"best_{strategy}_{history_type}_{timeframe}.csv",
        symbol_dir / f"best_{strategy}_{history_type}_{timeframe}_.csv",
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    raise FileNotFoundError(
        "Cannot find history file for "
        f"{symbol} / {timeframe} / {strategy} / "
        f"{history_type}"
    )


def copy_history_files(
    sensitivities: list[dict],
) -> None:

    for sensitivity in sensitivities:
        symbol = sensitivity["symbol"]
        timeframe = sensitivity["timeframe"]
        strategy = sensitivity["strategy"]

        # ----------------------------------------------------
        # Equity
        # ----------------------------------------------------

        equity_source = find_history_file(
            EQUITY_DIR,
            symbol,
            strategy,
            "equity",
            timeframe,
        )

        equity_output_dir = OUTPUT_EQUITY_DIR / symbol

        equity_output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        equity_destination = equity_output_dir / f"{timeframe}_{strategy}.csv"

        shutil.copy2(
            equity_source,
            equity_destination,
        )

        # ----------------------------------------------------
        # Trades
        # ----------------------------------------------------

        trade_source = find_history_file(
            TRADE_DIR,
            symbol,
            strategy,
            "trade",
            timeframe,
        )

        trade_output_dir = OUTPUT_TRADE_DIR / symbol

        trade_output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        trade_destination = trade_output_dir / f"{timeframe}_{strategy}.csv"

        shutil.copy2(
            trade_source,
            trade_destination,
        )


# ============================================================
# Metadata
# ============================================================


def build_metadata(
    summaries: list[dict],
    sensitivities: list[dict],
) -> dict:

    symbols = sorted({item["symbol"] for item in summaries})

    timeframes = sorted({item["timeframe"] for item in summaries})

    strategies = sorted({item["strategy"] for item in summaries})

    return {
        "symbols": symbols,
        "timeframes": timeframes,
        "strategies": strategies,
        "summary_count": len(summaries),
        "strategy_group_count": len(sensitivities),
        "metrics": [
            "total_return",
            "annualized_return",
            "annualized_volatility",
            "max_drawdown",
            "sharpe_ratio",
            "sortino_ratio",
            "calmar_ratio",
            "closed_trades",
            "win_rate",
            "average_win",
            "average_loss",
            "max_win",
            "max_loss",
            "profit_loss_ratio",
        ],
    }


# ============================================================
# JSON Output
# ============================================================


def sanitize_json(data):
    if isinstance(data, float):
        return data if math.isfinite(data) else None

    if isinstance(data, list):
        return [sanitize_json(item) for item in data]

    if isinstance(data, dict):
        return {key: sanitize_json(value) for key, value in data.items()}

    return data


def write_json(
    filepath: Path,
    data,
) -> None:

    clean_data = sanitize_json(data)

    with filepath.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            clean_data,
            file,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )


# ============================================================
# Main
# ============================================================


def main() -> None:

    print("Preparing QuantLab dashboard data...")

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_EQUITY_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_TRADE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    summaries = collect_summaries()

    print(f"Parsed {len(summaries)} " "backtest summaries.")

    # --------------------------------------------------------
    # Sensitivity
    # --------------------------------------------------------

    sensitivities = collect_sensitivities()

    print(f"Parsed {len(sensitivities)} " "parameter sensitivity results.")

    # --------------------------------------------------------
    # Histories
    # --------------------------------------------------------

    copy_history_files(sensitivities)

    print(f"Prepared {len(sensitivities)} " "equity histories.")

    print(f"Prepared {len(sensitivities)} " "trade histories.")

    # --------------------------------------------------------
    # Metadata
    # --------------------------------------------------------

    metadata = build_metadata(
        summaries,
        sensitivities,
    )

    # --------------------------------------------------------
    # Write JSON
    # --------------------------------------------------------

    write_json(
        DATA_DIR / "summaries.json",
        summaries,
    )

    write_json(
        DATA_DIR / "sensitivities.json",
        sensitivities,
    )

    write_json(
        DATA_DIR / "metadata.json",
        metadata,
    )

    print()
    print("Dashboard data successfully generated.")
    print(f"Output directory: {DATA_DIR}")


if __name__ == "__main__":
    main()
