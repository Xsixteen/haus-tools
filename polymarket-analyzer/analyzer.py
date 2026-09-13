#!/usr/bin/env python3
"""
Polymarket History Analyzer

Processes Polymarket CSV transaction data to:
1. Group all rows by MarketName
2. Identify markets that are NOT closed (no Sell or Redeem action)
3. Sum total profit per month

Profit calculation per market:
  - Buy  → money spent (negative cash flow)
  - Sell  → money received (positive cash flow)
  - Redeem → money received (positive cash flow)

A market is considered "closed" if it has at least one Sell or Redeem action.
"""

import csv
import sys
import os
from datetime import datetime, timezone
from collections import defaultdict


def load_csv(filepath):
    """Load and parse the Polymarket CSV file."""
    rows = []
    with open(filepath, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(
                {
                    "marketName": row["marketName"],
                    "action": row["action"],
                    "usdcAmount": float(row["usdcAmount"]),
                    "tokenAmount": float(row["tokenAmount"]),
                    "tokenName": row["tokenName"],
                    "timestamp": int(row["timestamp"]),
                    "hash": row["hash"],
                }
            )
    return rows


def group_by_market(rows):
    """Group all rows by marketName. Returns dict of marketName -> list of transactions."""
    markets = defaultdict(list)
    for row in rows:
        markets[row["marketName"]].append(row)
    return dict(markets)


def get_unresolved_markets(markets):
    """
    Find markets where the user only Bought, but never Sold or Redeemed.
    On Polymarket, this means the market is either currently OPEN, 
    or the market resolved and the user LOST 100% of their investment (expired worthless).
    """
    unresolved = {}
    for name, txns in markets.items():
        actions = {t["action"] for t in txns}
        if "Sell" not in actions and "Redeem" not in actions:
            unresolved[name] = txns
    return unresolved


def calculate_market_profit(txns):
    """
    Calculate net cashflow for a list of transactions belonging to one market.
    Buy = cash outflow (negative), Sell/Redeem = cash inflow (positive).
    """
    profit = 0.0
    for t in txns:
        if t["action"] == "Buy":
            profit -= t["usdcAmount"]
        elif t["action"] in ("Sell", "Redeem"):
            profit += t["usdcAmount"]
    return profit


def calculate_monthly_profit(rows):
    """
    Sum total profit across all markets, grouped by month.
    Returns a sorted list of (year-month string, profit) tuples.
    """
    monthly = defaultdict(float)
    for row in rows:
        dt = datetime.fromtimestamp(row["timestamp"], tz=timezone.utc)
        month_key = dt.strftime("%Y-%m")
        if row["action"] == "Buy":
            monthly[month_key] -= row["usdcAmount"]
        elif row["action"] in ("Sell", "Redeem"):
            monthly[month_key] += row["usdcAmount"]
    return sorted(monthly.items())


def print_separator(char="─", width=80):
    print(char * width)


def print_header(title):
    print()
    print_separator("═")
    print(f"  {title}")
    print_separator("═")


def load_csv_folder(folder_path):
    """Load and merge all CSV files in a folder. Deduplicates by transaction hash."""
    csv_files = sorted(f for f in os.listdir(folder_path) if f.lower().endswith(".csv"))
    if not csv_files:
        print(f"Error: No CSV files found in {folder_path}")
        sys.exit(1)

    all_rows = []
    seen_rows = set()
    for fname in csv_files:
        filepath = os.path.join(folder_path, fname)
        file_rows = load_csv(filepath)
        for row in file_rows:
            # Create a deterministic string representation to deduplicate exact rows
            # This correctly handles overlapping CSV downloads without deleting 
            # multiple trades that occurred in the same transaction hash.
            row_tuple = tuple(sorted(row.items()))
            if row_tuple not in seen_rows:
                # Ignore Deposits/Withdrawals
                if row["action"] in ("Deposit", "Withdraw", "Withdrawal"):
                    continue
                seen_rows.add(row_tuple)
                all_rows.append(row)

    # Sort by timestamp so processing order of files doesn't matter
    all_rows.sort(key=lambda r: r["timestamp"])
    return all_rows


def main():
    # Determine CSV source: file, folder, or default sample/
    if len(sys.argv) > 1:
        target = sys.argv[1]
    else:
        # Default to sample folder
        script_dir = os.path.dirname(os.path.abspath(__file__))
        target = os.path.join(script_dir, "sample")

    if os.path.isdir(target):
        rows = load_csv_folder(target)
    elif os.path.isfile(target):
        rows = [r for r in load_csv(target) if r["action"] != "Deposit"]
    else:
        print(f"Error: '{target}' is not a valid file or directory.")
        sys.exit(1)

    # ── Group by Market ──
    markets = group_by_market(rows)

    # ── Unresolved / Total Loss Markets ──
    unresolved_markets = get_unresolved_markets(markets)

    print_header("UNRESOLVED OR TOTAL LOSS MARKETS (No Sell or Redeem)")
    if unresolved_markets:
        print(f"\n  Found {len(unresolved_markets)} such market(s).")
        print("  NOTE: These are either currently active open positions, OR historical markets")
        print("        that resolved to 0 (where you lost 100% of your investment).\n")
    else:
        print("\n  All markets have been closed or traded.\n")

    # ── Per-Market Profit Summary ──
    print_header("PER-MARKET PROFIT / LOSS (Markets with at least 1 Sell/Redeem)")
    closed_markets = {
        name: txns for name, txns in markets.items() if name not in unresolved_markets
    }
    market_profits = []
    for name, txns in closed_markets.items():
        profit = calculate_market_profit(txns)
        market_profits.append((name, profit))

    market_profits.sort(key=lambda x: x[1], reverse=True)

    print(f"\n  {'Market':<75} {'Profit':>10}")
    print_separator()
    total_per_market_profit = 0.0
    for name, profit in market_profits:
        short_name = name[:72] + "..." if len(name) > 75 else name
        print(f"  {short_name:<75} ${profit:>+10,.2f}")
        total_per_market_profit += profit
    print_separator()
    print(f"  TOTAL ({len(market_profits)} markets):{' ' * 51} ${total_per_market_profit:>+10,.2f}")
    print_separator()

    # ── Monthly Profit Summary ──
    print_header("MONTHLY PROFIT / LOSS (Closed/Traded Markets Only)")
    # Calculate monthly profit using only the markets that have been traded/closed
    closed_rows = [row for txns in closed_markets.values() for row in txns]
    monthly_profits = calculate_monthly_profit(closed_rows)
    grand_total = 0.0

    print(f"\n  {'Month':<15} {'Profit':>12} {'Cumulative':>14}")
    print_separator()
    for month, profit in monthly_profits:
        grand_total += profit
        print(f"  {month:<15} ${profit:>+11,.2f} ${grand_total:>+13,.2f}")
    print_separator()
    print(f"  {'GRAND TOTAL':<15} ${grand_total:>+11,.2f}")
    print()


if __name__ == "__main__":
    main()
