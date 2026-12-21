"""Command-line interface: `trading-bot fetch|analyze|collect|check`."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import pandas as pd

from .assets import load_assets
from .collector import collect_asset
from .config import get_settings
from .engine import analyze, result_to_dict
from .exchange import get_client
from .exchange.binance import BinanceClient, BinanceError
from .io import load_klines_csv, save_klines_csv
from .logsetup import setup_logging
from .notifiers.telegram import TelegramError, TelegramNotifier, format_signal
from .report import log_analysis, log_fibo
from .signals.strategy import Signal, evaluate_strategy
from .storage import Database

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

    collect = sub.add_parser("collect", help="fetch + analyze + store every asset x timeframe")
    collect.add_argument("--config", type=Path, default=None, help="assets config YAML path")
    collect.add_argument("--db", type=Path, default=None, help="SQLite DB path")
    collect.add_argument(
        "--asset", action="append", default=None, help="limit to a symbol (repeatable)"
    )

    check = sub.add_parser("check", help="simulate a 30m tick: refresh + evaluate strategy")
    check.add_argument("--config", type=Path, default=None, help="assets config YAML path")
    check.add_argument("--db", type=Path, default=None, help="SQLite DB path")
    check.add_argument(
        "--asset", action="append", default=None, help="limit to a symbol (repeatable)"
    )

    watch = sub.add_parser("watch", help="run check every N minutes (default 10)")
    watch.add_argument("--config", type=Path, default=None, help="assets config YAML path")
    watch.add_argument("--db", type=Path, default=None, help="SQLite DB path")
    watch.add_argument(
        "--asset", action="append", default=None, help="limit to a symbol (repeatable)"
    )
    watch.add_argument(
        "--interval-minutes",
        type=int,
        default=None,
        help="minutes between checks (default POLL_INTERVAL_MINUTES=10)",
    )
    return parser


def _apply_overrides(settings, args: argparse.Namespace):
    if getattr(args, "symbol", None) is not None:
        settings.symbol = args.symbol
    if getattr(args, "interval", None) is not None:
        settings.interval = args.interval
    if getattr(args, "limit", None) is not None:
        settings.limit = args.limit
    if getattr(args, "period", None) is not None:
        settings.zigzag_period = args.period
    if getattr(args, "precision", None) is not None:
        settings.price_precision = args.precision
    return settings


def _fetch(settings) -> pd.DataFrame:
    client = BinanceClient(base_url=settings.binance_base_url)
    logger.info("Fetching %s %s (%d klines)...", settings.symbol, settings.interval, settings.limit)
    return client.fetch_klines(settings.symbol, settings.interval, settings.limit)


def _filter_assets(assets: list, wanted: list[str] | None) -> list:
    if not wanted:
        return assets
    wanted_set = set(wanted)
    return [a for a in assets if a.symbol in wanted_set]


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


def cmd_collect(settings, args: argparse.Namespace) -> int:
    try:
        assets = load_assets(args.config or settings.assets_path)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("assets config error: %s", exc)
        return 1
    assets = _filter_assets(assets, args.asset)
    if not assets:
        logger.error("no enabled assets to collect")
        return 1

    db = Database(args.db or settings.db_path)
    try:
        db.init_schema()
        db.upsert_assets(assets)
        clients: dict[str, object] = {}
        for asset in assets:
            client = _get_or_create_client(clients, asset.source, settings)
            collect_asset(asset, settings, db, client)
    finally:
        db.close()
    return 0


def _run_check(settings, args: argparse.Namespace) -> list[Signal] | None:
    """Run one check tick: refresh data and evaluate the strategy.

    Returns the list of Signals, or None when the config/assets are invalid.
    """
    try:
        assets = load_assets(args.config or settings.assets_path)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("assets config error: %s", exc)
        return None
    assets = _filter_assets(assets, args.asset)
    if not assets:
        logger.error("no enabled assets to check")
        return None

    db = Database(args.db or settings.db_path)
    try:
        db.init_schema()
        db.upsert_assets(assets)
        clients: dict[str, object] = {}
        results: list[Signal] = []
        new_signals = 0
        notifier = TelegramNotifier(
            settings.telegram_bot_token or "", settings.telegram_chat_id or ""
        )
        for asset in assets:
            client = _get_or_create_client(clients, asset.source, settings)
            snapshots = collect_asset(asset, settings, db, client, quiet=True)
            signal = evaluate_strategy(snapshots, settings)
            results.append(signal)
            if signal.triggered:
                if signal.id is not None and db.record_signal(
                    signal.id,
                    signal.symbol,
                    settings.confluence_timeframe,
                    signal.candle_time or 0,
                    signal.direction or "",
                    signal.score,
                    signal.confluences,
                ):
                    new_signals += 1
                    logger.info(
                        "[SIGNAL] %s %s | score=%d | 4h fibo %s | id=%s",
                        signal.symbol,
                        signal.direction,
                        signal.score,
                        signal.fibo_4h or "?",
                        signal.id,
                    )
                    for c in signal.confluences:
                        logger.info("    - %s", c)
                    _notify(notifier, signal)
                else:
                    logger.info(
                        "%s: signal already sent for this %s candle (id=%s)",
                        signal.symbol,
                        settings.confluence_timeframe,
                        signal.id,
                    )
            else:
                logger.info(_render_no_signal(signal))

        logger.info("new signals: %d/%d assets", new_signals, len(results))
    finally:
        db.close()
    return results


def cmd_check(settings, args: argparse.Namespace) -> int:
    return 0 if _run_check(settings, args) is not None else 1


def cmd_watch(settings, args: argparse.Namespace) -> int:
    interval = (
        args.interval_minutes
        if args.interval_minutes is not None
        else settings.poll_interval_minutes
    )
    logger.info("watch started: checking every %d min (Ctrl-C to stop)", interval)
    try:
        while True:
            logger.info("--- tick %s ---", time.strftime("%Y-%m-%d %H:%M:%S"))
            _run_check(settings, args)
            logger.info("next check in %d min", interval)
            time.sleep(interval * 60)
    except KeyboardInterrupt:
        logger.info("watch stopped")
        return 0


def _get_or_create_client(clients: dict[str, object], source: str, settings):
    client = clients.get(source)
    if client is None:
        client = get_client(source, settings)
        clients[source] = client
    return client


def _render_no_signal(sig: Signal) -> str:
    rsi = f"{sig.rsi_4h:.1f}" if sig.rsi_4h is not None else "?"
    direction = sig.direction or "?"
    ext = " (extended)" if sig.extension else ""
    return f"{sig.symbol}: no signal (4h prev={direction} fibo {sig.fibo_4h or '?'} rsi={rsi}{ext})"


def _notify(notifier: TelegramNotifier, signal: Signal) -> None:
    if not notifier.enabled:
        return
    try:
        notifier.send(format_signal(signal))
        logger.info("telegram: sent %s", signal.symbol)
    except TelegramError as exc:
        logger.error("telegram send failed for %s: %s", signal.symbol, exc)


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
    if args.command == "collect":
        return cmd_collect(settings, args)
    if args.command == "check":
        return cmd_check(settings, args)
    if args.command == "watch":
        return cmd_watch(settings, args)
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
