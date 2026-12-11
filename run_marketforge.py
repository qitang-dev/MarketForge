"""Run QuantLab from the MarketForge root. See python3 run_marketforge.py -h."""

import argparse
import csv
import math
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "quant_engine"
FIELDS = ["open", "high", "low", "close", "volume"]


def engine_symbols():
    source = (ENGINE / "src/main.cpp").read_text(encoding="utf-8")
    block = re.search(r"\bsymbols\s*\{([^}]*)\}", source)
    codes = re.findall(r'"((?:sz|sh)\d{6})"', block[1]) if block else []
    if not codes or len(set(codes)) != len(codes):
        raise ValueError("Check the symbols initializer in main.cpp")
    return codes


def demo(path, frame, index):
    daily = frame == "daily"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["date" if daily else "datetime", *FIELDS])
        start = datetime(2025, 1, 6, 9, 35)
        for i in range(240):
            day, bar = (i, 0) if daily else divmod(i, 48)
            stamp = start + timedelta(
                days=day + 2 * (day // 5), minutes=5 * bar + (90 if bar >= 24 else 0)
            )
            price = 30 + index + 3 * math.sin(i / 9 + index)
            writer.writerow(
                [
                    stamp.date() if daily else stamp,
                    price,
                    price + 0.5,
                    price - 0.5,
                    price + 0.2 * math.cos(i),
                    100000,
                ]
            )


def prepare(frame, mode, output):
    # Run each market in its own interpreter: both source trees import data_utils.
    daily = frame == "daily"
    module = ROOT / ("market_data_pipeline" if daily else "minute_kline")
    sys.path.insert(0, str(module / "src"))
    import pandas as pd

    if daily:
        from clean_stock_data import clean_stock_data as clean

        if mode == "fetch":
            from fetch_stock_data import fetch_stock_data
    else:
        from clean_minute_data import clean_stock_minute_data as clean

        if mode == "fetch":
            from fetch_minute_data import (
                bs,
                convert_to_baostock_code,
                fetch_baostock_minute_data,
            )

            login = bs.login()
            if login.error_code != "0":
                raise RuntimeError(login.error_msg)
    try:
        for code in engine_symbols():
            print(frame, code, flush=True)
            if mode == "raw":
                path = (
                    module / "data/raw/qfq" / f"{code}_daily_qfq_tx.csv"
                    if daily
                    else module
                    / "data/minute/raw/qfq"
                    / f"{code}_5min_qfq_baostock.csv"
                )
                raw = pd.read_csv(path)
            elif daily:
                raw = fetch_stock_data(code, "20250101", "20251231", "qfq")
            else:
                raw = fetch_baostock_minute_data(
                    convert_to_baostock_code(code), "2024-07-28", "2026-07-28", "5", "2"
                )
            clean(raw).to_csv(output / f"{code}_{frame}_qfq.csv", lineterminator="\n")
    finally:
        if not daily and mode == "fetch":
            bs.logout()


def validate(path, frame):
    timestamp = "date" if frame == "daily" else "datetime"
    count = 0
    previous = ""
    with path.open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            count += 1
            try:
                if row[timestamp] <= previous or not all(
                    math.isfinite(float(row[k])) for k in FIELDS
                ):
                    raise ValueError("unordered timestamps or invalid prices/volume")
                previous = row[timestamp]
            except (KeyError, ValueError, TypeError) as error:
                raise ValueError(f"{path}, row {count + 1}: {error}") from error
    if count < 60:
        raise ValueError(f"{path}: only {count} bars, need at least 60")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        choices=["demo", "existing", "raw", "fetch"],
        help="synthetic, engine CSVs, cached raw CSVs, or online download",
    )
    parser.add_argument(
        "--exe", type=Path, help="use an already compiled quantlab binary"
    )
    args = parser.parse_args()
    exe = args.exe.resolve() if args.exe else ENGINE / "build/quantlab"
    if not args.exe:
        subprocess.run(
            ["cmake", "-S", ENGINE, "-B", exe.parent, "-DCMAKE_BUILD_TYPE=Release"],
            check=True,
        )
        subprocess.run(
            ["cmake", "--build", exe.parent, "--target", "quantlab", "-j", "2"],
            check=True,
        )
    if not exe.is_file():
        raise FileNotFoundError(exe)
    runs = ENGINE / "report/runs"
    runs.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(dir=runs, prefix=args.mode + "-"))
    print("Run directory:", run, flush=True)
    codes = engine_symbols()
    for frame in ["daily", "min5"]:
        output = run / "data" / frame
        output.mkdir(parents=True)
        if args.mode in ["raw", "fetch"]:
            subprocess.run(
                [sys.executable, __file__, "--prepare", frame, args.mode, output],
                check=True,
            )
        for i, code in enumerate(codes):
            path = output / f"{code}_{frame}_qfq.csv"
            if args.mode == "demo":
                demo(path, frame, i)
            elif args.mode == "existing":
                shutil.copyfile(ENGINE / "data" / frame / path.name, path)
            validate(path, frame)
    with (run / "engine.log").open("w") as log:
        subprocess.run([exe], cwd=run, stdout=log, check=True)
    summaries = run / "report/backtest_summary"
    for code in codes:
        for period in ["DAY_1", "MIN_5"]:
            for strategy in ["MovingAverage", "Bollinger", "RSI"]:
                path = summaries / code / f"{code}_{period}_{strategy}.txt"
                if not path.stat().st_size:
                    raise RuntimeError(f"Empty report: {path}")
    print(f"Verified {len(codes) * 6} summaries in {summaries}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--prepare"]:
        prepare(sys.argv[2], sys.argv[3], Path(sys.argv[4]))
    else:
        main()
