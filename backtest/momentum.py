#!/usr/bin/env python3
"""Long-only momentum backtests on Alpaca daily bars.

Two rules are tested, both long-only and unlevered so they stay inside the Sharia
policy in RISK_POLICY.md:

  trend     hold the asset while its close sits above a 200-day SMA, else cash
  xsmom     each month, rank the universe on 12-1 return, hold the top N names
            that also have positive absolute momentum, equal weight

Usage:
    ALPACA_API_KEY=... ALPACA_API_SECRET_KEY=... python3 momentum.py
    ... python3 momentum.py --cost-bps 10 --top 3 --start 2022-01-01

Bars are cached in /tmp/momentum_bars.json so repeat runs are offline.
The default feed is IEX because the free plan rejects SIP.
"""
import argparse
import json
import math
import os
import sys
import urllib.parse
import urllib.request

DATA = "https://data.alpaca.markets"
CACHE = "/tmp/momentum_bars.json"

# Candidates only: every name still has to pass the business and ratio screens
# by hand before it is tradable. The ETFs are screened products.
UNIVERSES = {
    "broad": ["AAPL", "MSFT", "NVDA", "AVGO", "ADBE", "COST", "LLY", "JNJ", "PG", "HD", "TXN"],
    "held": ["PG", "TXN", "JNJ", "AAPL", "HD"],
    "etf": ["HLAL", "SPUS"],
}


def _headers():
    return {
        "APCA-API-KEY-ID": os.environ["ALPACA_API_KEY"],
        "APCA-API-SECRET-KEY": os.environ["ALPACA_API_SECRET_KEY"],
    }


def fetch_bars(symbol, start, feed):
    bars, token = [], None
    while True:
        params = {
            "timeframe": "1Day", "start": start, "limit": "10000",
            "sort": "asc", "adjustment": "split", "feed": feed,
        }
        if token:
            params["page_token"] = token
        url = f"{DATA}/v2/stocks/{urllib.parse.quote(symbol)}/bars?" + urllib.parse.urlencode(params)
        payload = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=_headers()), timeout=30))
        bars.extend(payload.get("bars") or [])
        token = payload.get("next_page_token")
        if not token:
            return bars


def load(symbols, start, feed, refresh=False):
    cache = {}
    if os.path.exists(CACHE) and not refresh:
        cache = json.load(open(CACHE))
    missing = [s for s in symbols if s not in cache]
    for sym in missing:
        cache[sym] = fetch_bars(sym, start, feed)
        print(f"  fetched {sym}: {len(cache[sym])} bars", file=sys.stderr)
    if missing:
        json.dump(cache, open(CACHE, "w"))
    return {s: {b["t"][:10]: b["c"] for b in cache[s]} for s in symbols if s in cache}


def month_ends(calendar):
    out, last = [], None
    for d in calendar:
        if last and d[:7] != last[:7]:
            out.append(last)
        last = d
    if last:
        out.append(last)
    return out


def stats(equity, calendar, label):
    rets = [equity[i] / equity[i - 1] - 1 for i in range(1, len(equity))]
    n = len(rets)
    if n < 2:
        return {"label": label, "error": "too few observations"}
    years = n / 252
    mu = sum(rets) / n
    sd = math.sqrt(sum((r - mu) ** 2 for r in rets) / (n - 1))
    peak, dd = equity[0], 0.0
    for v in equity:
        peak = max(peak, v)
        dd = min(dd, v / peak - 1)
    downside = [r for r in rets if r < 0]
    dsd = math.sqrt(sum(r * r for r in downside) / len(downside)) if downside else 0
    return {
        "label": label, "start": calendar[0], "end": calendar[-1],
        "cagr": (equity[-1] / equity[0]) ** (1 / years) - 1,
        "vol": sd * math.sqrt(252),
        "sharpe": (mu / sd * math.sqrt(252)) if sd else 0,
        "sortino": (mu / dsd * math.sqrt(252)) if dsd else 0,
        "maxdd": dd, "hit": sum(1 for r in rets if r > 0) / n,
    }


def buy_and_hold(closes, calendar):
    eq = [1.0]
    for i in range(1, len(calendar)):
        eq.append(eq[-1] * closes[calendar[i]] / closes[calendar[i - 1]])
    return eq


def run_trend(closes, calendar, window, cost_bps):
    """Signal uses the SMA up to and including today; fills happen on today's
    close, so there is no look-ahead into the next session. Returns a series
    aligned to `calendar` (index i = equity at the close of calendar[i])."""
    equity, pos, trades, window_sum, hist = [1.0], 0, 0, 0.0, []
    for i, d in enumerate(calendar):
        px = closes[d]
        hist.append(px)
        window_sum += px
        if len(hist) > window:
            window_sum -= hist.pop(0)
        want = 1 if len(hist) == window and px > window_sum / window else 0
        if i:
            r = (px / closes[calendar[i - 1]] - 1) * pos
            if want != pos:
                r -= cost_bps / 1e4
                trades += 1
            equity.append(equity[-1] * (1 + r))
        pos = want
    out = stats(equity, calendar, f"trend {window}d")
    out["trades"] = trades
    return out, equity


def momentum_score(closes, calendar, idx, lookback, skip):
    d = calendar[idx]
    now = closes.get(d)
    then = closes.get(calendar[idx - skip]) if idx - skip >= 0 else None
    base = closes.get(calendar[idx - lookback]) if idx - lookback >= 0 else None
    if not (now and then and base and base > 0):
        return None
    return then / base - 1


def run_xsmom(closes, calendar, top, lookback, skip, cost_bps, trend_filter=True):
    """Monthly rebalance on the last session of each month; the day's momentum
    score decides the holdings for the following month."""
    rebal = set(month_ends(calendar))
    index = {d: i for i, d in enumerate(calendar)}
    weights, equity, turns = {}, [1.0], 0
    for i, d in enumerate(calendar):
        if i:
            r = 0.0
            for sym, wt in weights.items():
                now = closes[sym].get(d, closes[sym][calendar[i - 1]])
                r += wt * (now / closes[sym][calendar[i - 1]] - 1)
            equity.append(equity[-1] * (1 + r))
        if d in rebal and i >= lookback:
            scores = {}
            for sym in closes:
                sc = momentum_score(closes[sym], calendar, i, lookback, skip)
                if sc is not None:
                    scores[sym] = sc
            ranked = sorted(scores.items(), key=lambda kv: -kv[1])
            if trend_filter:
                ranked = [(s, sc) for s, sc in ranked if sc > 0]
            picks = [s for s, _ in ranked[:top]]
            new = {s: 1.0 / len(picks) for s in picks} if picks else {}
            changed = len(set(new) ^ set(weights))
            if changed:
                equity[-1] *= (1 - cost_bps / 1e4 * changed / max(len(new), 1))
                turns += changed
            weights = new
    out = stats(equity, calendar, f"xsmom top{top}")
    out["trades"] = turns
    return out, equity


def equal_weight(closes, calendar):
    syms = list(closes)
    eq = [1.0]
    for i in range(1, len(calendar)):
        d, p = calendar[i], calendar[i - 1]
        live = [s for s in syms if d in closes[s] and p in closes[s]]
        r = sum(closes[s][d] / closes[s][p] - 1 for s in live) / len(live) if live else 0.0
        eq.append(eq[-1] * (1 + r))
    return eq


def slice_stats(equity, calendar, dates, label):
    idx = [i for i, d in enumerate(calendar) if dates[0] <= d <= dates[1]]
    if len(idx) < 60:
        return {"label": label, "error": "period too short"}
    seg = [equity[i] for i in idx]
    seg = [v / seg[0] for v in seg]
    return stats(seg, [calendar[i] for i in idx], label)


def data_quality(raw, bars_meta):
    print("\ndata quality (IEX prints; thin names give unreliable closes)")
    print(f"{'sym':6} {'bars':>5} {'zero-ret%':>10} {'med volume':>12}")
    for sym, closes in sorted(raw.items()):
        seq = [closes[d] for d in sorted(closes)]
        rets = [seq[i] / seq[i - 1] - 1 for i in range(1, len(seq))]
        zero = sum(1 for r in rets if abs(r) < 1e-12) / len(rets) if rets else 0
        vols = sorted(b.get("v", 0) for b in bars_meta.get(sym, []))
        med = vols[len(vols) // 2] if vols else 0
        print(f"{sym:6} {len(seq):5} {zero*100:9.1f}% {med:12,.0f}")


def show(rows):
    hdr = f"{'strategy':26} {'CAGR':>7} {'vol':>7} {'Sharpe':>7} {'maxDD':>7} {'hit':>6} {'fills':>6}"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        if "error" in r:
            print(f"{r['label']:26} {r['error']}")
            continue
        print(f"{r['label']:26} {r['cagr']*100:6.1f}% {r['vol']*100:6.1f}% "
              f"{r['sharpe']:7.2f} {r['maxdd']*100:6.1f}% {r['hit']*100:5.0f}% {str(r.get('trades','-')):>6}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2022-01-01")
    ap.add_argument("--split", default="2025-01-01", help="out-of-sample starts here")
    ap.add_argument("--feed", default="iex")
    ap.add_argument("--cost-bps", type=float, default=5.0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--diag", action="store_true", help="print data-quality table")
    args = ap.parse_args()

    symbols = sorted({s for u in UNIVERSES.values() for s in u})
    print(f"loading {len(symbols)} symbols from {args.start}", file=sys.stderr)
    raw = load(symbols, args.start, args.feed, args.refresh)
    calendar = sorted(set.intersection(*[set(raw[s]) for s in raw]))
    print(f"calendar {calendar[0]} -> {calendar[-1]} ({len(calendar)} sessions), costs {args.cost_bps}bps")
    if args.diag:
        meta = json.load(open(CACHE))
        data_quality(raw, meta)

    series, fills = {}, {}
    for universe, names in UNIVERSES.items():
        closes = {s: raw[s] for s in names if s in raw}
        if len(closes) < 2:
            continue
        series[f"{universe}: equal weight"] = equal_weight(closes, calendar)
        if universe == "etf":
            for sym, one in closes.items():
                out, eq = run_trend(one, calendar, 200, args.cost_bps)
                series[f"{sym}: trend 200d"] = eq
                fills[f"{sym}: trend 200d"] = out["trades"]
                series[f"{sym}: buy & hold"] = buy_and_hold(one, calendar)
        else:
            for top in (2, 3, 4):
                if top >= len(closes):
                    continue
                out, eq = run_xsmom(closes, calendar, top, 252, 21, args.cost_bps)
                series[f"{universe}: xsmom top{top}"] = eq
                fills[f"{universe}: xsmom top{top}"] = out["trades"]

    before = [d for d in calendar if d < args.split]
    windows = {
        f"FULL {calendar[0]} -> {calendar[-1]}": (calendar[0], calendar[-1]),
        f"IN-SAMPLE ... -> {before[-1]}": (calendar[0], before[-1]),
        f"OUT-OF-SAMPLE {args.split} -> {calendar[-1]}": (args.split, calendar[-1]),
    }
    for title, (lo, hi) in windows.items():
        rows = []
        for label, eq in series.items():
            row = slice_stats(eq, calendar, (lo, hi), label)
            if label in fills:
                row["trades"] = fills[label]
            rows.append(row)
        print(f"\n{title}")
        show(rows)


if __name__ == "__main__":
    main()
