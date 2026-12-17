"""Command-line interface: `trading-bot fetch` and `trading-bot analyze`."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import pandas as pd

from .config import get_settings
from .engine import analyze, result_to_dict
from .exchange.binance import BinanceClient, BinanceError
from .io import load_klines_csv, save_klines_csv
from .logsetup import setup_logging
from .report import log_analysis, log_fibo

logger = logging.getLogger("trading_bot.cli")


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--symbol", default=None, help="e.g. BTCUSDT")
    parser.add_argument("--interval", default=None, help="e.g. 1h, 4h, 1d")
    parser.add_argument("--limit", type=int, default=None, help="number of klines to fetch")
    parser.add_argument("--period", type=int, default=None, help="ZigZag period (Pine: prd)")
    parser.add_argument("--precision", type=int, default=None, help="fibo price decimals")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading-bot",
        description="BTC ZigZag + Fibonacci analysis engine (Binance data).",
    )
    parser.add_argument("--verbose", action="store_true", help="debug logging")
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch", help="fetch klines from Binance and save to CSV")
    _add_common_args(fetch)
    fetch.add_argument("--out", type=Path, default=None, help="output CSV path")

    analyze = sub.add_parser("analyze", help="run ZigZag + Fibonacci analysis")
    _add_common_args(analyze)
    analyze.add_argument(
        "--csv", type=Path, default=None, help="analyze a CSV (ours or TradingView)"
    )
    analyze.add_argument("--json", action="store_true", help="machine-readable JSON output")
    analyze.add_argument("--out", type=Path, default=None, help="save fetched klines to this CSV")
    return parser


def _apply_overrides(settings, args: argparse.Namespace):
    if args.symbol is not None:
        settings.symbol = args.symbol
    if args.interval is not None:
        settings.interval = args.interval
    if args.limit is not None:
        settings.limit = args.limit
    if args.period is not None:
        settings.zigzag_period = args.period
    if args.precision is not None:
        settings.price_precision = args.precision
    return settings


def _fetch(settings) -> pd.DataFrame:
    client = BinanceClient(base_url=settings.binance_base_url)
    logger.info("Fetching %s %s (%d klines)...", settings.symbol, settings.interval, settings.limit)
    return client.fetch_klines(settings.symbol, settings.interval, settings.limit)


def cmd_fetch(settings, args: argparse.Namespace) -> int:
    try:
        df = _fetch(settings)
    except BinanceError as exc:
        logger.error("fetch failed: %s", exc)
        return 1

    out = args.out or Path("data") / f"{settings.symbol.lower()}_{settings.interval}.csv"
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    save_klines_csv(df, out)
    logger.info("Saved %d klines to %s", len(df), out)
    return 0


def cmd_analyze(settings, args: argparse.Namespace) -> int:
    if args.csv is not None:
        df = load_klines_csv(args.csv)
        logger.info("Loaded %d klines from %s", len(df), args.csv)
        settings.symbol = settings.symbol  # keep configured symbol for labels
    else:
        try:
            df = _fetch(settings)
        except BinanceError as exc:
            logger.error("fetch failed: %s", exc)
            return 1
        if args.out is not None:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            save_klines_csv(df, out)
            logger.info("Saved klines to %s", out)

    result = analyze(df, settings)

    if args.json:
        print(json.dumps(result_to_dict(result, settings), indent=2))
        return 0

    log_analysis(result)
    log_fibo(result, settings)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    setup_logging(logging.DEBUG if args.verbose else logging.INFO)

    settings = get_settings()
    settings = _apply_overrides(settings, args)

    if args.command == "fetch":
        return cmd_fetch(settings, args)
    if args.command == "analyze":
        return cmd_analyze(settings, args)
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
