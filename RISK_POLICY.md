# Risk and trading policy

Rules for the Alpaca paper account behind `index.html`. Written to be enforced by the
pre-trade guard where possible and by hand everywhere else. Nothing here is investment
advice; the numbers are starting points to be reviewed, not optima.

## Scope

- Paper account only. Live trading requires a separate review of every limit below.
- Long-only, unlevered. No shorting, no margin, no options, no futures, no leveraged ETFs.
- Sharia constraints apply (see below). They are a hard gate, not a preference.

## Limits

| limit | value | enforced by |
|---|---|---|
| Single-name weight, new or increased position | 10% of equity | `RISK_LIMITS.maxNameWeight`, guard blocks |
| Single-name share of portfolio variance | 25% | `RISK_LIMITS.maxRiskShare`, guard blocks |
| Gross exposure | 80% of equity (20% cash floor) | `RISK_LIMITS.maxGross`, guard blocks |
| Daily loss | stop opening new risk at −2% of equity | `RISK_LIMITS.dailyLossLimit`, guard blocks buys |
| Short exposure | none; sell qty ≤ held qty | guard blocks |
| Sharia admissibility | allowlist only | guard blocks unvetted buys |
| Risk per trade (entry to stop) | 0.5% of equity | guard warns when size exceeds 1.5× the unit |
| Stop armed at the broker | every entry that names a stop | guard fails without a setup and stop; bracket sent automatically |
| Sector weight | 25% | **manual** — no sector data in the API |
| Re-screen age | 365 days | guard warns on a stale attestation |

Existing positions are grandfathered: the weight and variance caps bind on new or increased
positions, not on mark-to-market drift. The Risk panel turns amber within 20% of the variance
cap and red beyond it; a red name means no adds until it is trimmed.

## Position sizing

Size is an output, not a guess:

```
shares = (equity * 0.005) / abs(entry - stop)
```

If a trade has no defensible invalidation level, the correct size is zero. At $97k equity the
risk unit is about $487, so a 5% stop distance implies roughly $9.7k notional — which the 10%
name cap will usually bind first. That is intended: the caps and the risk unit should agree.

## Sharia policy

Two screens, applied before a name is added to the vetted list:

1. **Business screen** — no conventional banking or insurance, alcohol, tobacco, gambling,
   pork, adult content, weapons, or interest-based finance.
2. **Ratio screen** (AAOIFI-style) — interest-bearing debt / total assets < 30%,
   interest income / revenue < 5%, cash + interest-bearing receivables < 70%.

The dashboard cannot run these: Alpaca's market-data API carries no balance-sheet or revenue
breakdown. `HALAL_FUNDS`-style ETF entries (HLAL, SPUS) are screened products; everything else
must be added by hand with `sharia add SYMBOL <the ratios you computed>` in the Order desk, which
is an attestation that the two screens above were run. The date and the basis are stored with the
entry, and `sharia` prints the list with the age of each screen. The list lives in browser
localStorage per device — it is not an account setting and does not sync.

`VETTING.md` holds the working screen, the current shortlist of candidate names and the
verification steps for each ratio.

Incidental non-compliant income inside a compliant holding is purified by donating the
corresponding share of dividends, rather than by avoiding the holding.

Also excluded by the mechanics above: short selling (selling what is not owned), interest-bearing
margin, and speculative contracts (options, futures, leveraged products).

## Strategy policy

A rule may only trade real size after it clears all three:

1. **Stated in writing** here, with entry, exit, universe, and sizing.
2. **Survived an out-of-sample test** — in-sample results alone are not evidence.
3. **Beat the do-nothing benchmark risk-adjusted** — equal weight over the same universe, same
   period, same costs. If it cannot beat "buy the vetted list and hold it", it is not adopted.

Every fill is journalled with: date, symbol, side, size, entry, stop, target, setup name, and
the reason. Expectancy in R is measured from the journal, not from memory. A strategy with
fewer than 30 journalled trades has no measurable expectancy.

### Journal mechanics

Alpaca order objects have no notes field, and browser storage dies with the browser, so the
plan is written into the order itself via `client_order_id` (max 48 chars, `[A-Za-z0-9_-]`):

```
j-<setup>-s<stop>-t<target>-<rand>      e.g. j-breadth-s60.00-t80.00-sill
```

The dashboard's Journal card and the `journal` command read that back from the fills and derive
R by pairing sells against buys FIFO:

```
R = (exit - entry) / (entry - stop)
```

Consequences worth knowing:

- A buy is refused by the guard unless it names a setup and a stop, so every new entry is
  journalled by construction. The setup names are fixed: `breadth`, `trend`, `trim`, `manual`.
- Fills made before tagging existed show as `untagged` and are excluded from expectancy —
  they cannot produce an R because there is no invalidation level to divide by.
- Partial fills and scale-outs pair FIFO, so a trimmed position produces one R per lot.
- Deleting an order from Alpaca's history would delete its journal entry. There is no second
  copy; export before cleaning up.

## Entry mechanics: brackets and standing exits

Every buy that names a stop is sent as a **bracket** (stop + take profit) or, without a target,
an **OTO** (stop only), all legs `GTC`. This is what makes the stop real rather than a note:

- The stop is a resting sell order at the broker, so it fires on a gap without the dashboard
  being open.
- When the take profit fills, the stop is cancelled automatically (OCO), and vice versa.
- Brackets need an integer share count and a market or limit entry. Dollar-sized buys and
  fractional shares cannot carry one — the guard warns and the stop stays a plan, not an order.
- Bracket legs are not extended-hours orders, so an extended-hours entry falls back to a plain
  order and the guard warns.

Cancelling before selling is mandatory, not cosmetic. A resting exit leg is a sell order: if
the position is closed while the leg stands, the leg fires against zero shares and the account
goes short — which this policy bans outright. So every sell first cancels **all** live orders on
that symbol (legs, parked entries, both sides), then re-reads the open list, and aborts the sell
if anything survives the cancellation.

Standing exits are not counted in the risk panel's gross exposure. A symbol with a resting stop
still shows its full market value as invested.

## Backtest results, 2022-01-03 → 2026-12-31, 5bps costs

Run with `python3 backtest/momentum.py --diag` (IEX feed, split at 2025-01-01).

| rule | full Sharpe | in-sample | out-of-sample | verdict |
|---|---|---|---|---|
| broad universe, equal weight (benchmark) | 0.90 | 0.97 | 0.80 | baseline |
| broad, xsmom top3 (12-1, monthly) | 1.38 | 1.88 | **0.74** | rejected: edge dies out of sample |
| held 5 names, equal weight (benchmark) | 0.52 | 0.23 | 0.91 | baseline |
| held 5 names, xsmom top4 | 0.70 | 0.42 | 1.00 | marginal, small sample, watch |
| SPUS, buy & hold | 0.53 | 0.47 | 0.64 | baseline |
| SPUS, 200d trend filter | 0.33 | 0.15 | 0.59 | drawdown halved (OOS −11.7% vs −22.9%), not adopted yet |

Why the headline 40% CAGR was rejected: the universe was picked because those names are
today's winners, so the in-sample result is survivorship bias. Out of sample the momentum
overlay gave up 0.06 Sharpe versus simply holding the list equally weighted, while carrying
28% vol and a −28.6% drawdown. That is a worse trade than doing nothing.

The one finding that held up is unglamorous: **breadth beats stock selection.** Equal weight
over 11 vetted names returned 16.8% CAGR at 0.90 Sharpe over the full period, against 7.6% at
0.52 Sharpe for the current 5-name book. Widening the vetted universe is the highest-value
change available, and it needs no forecast.

HLAL results are excluded as unusable: the IEX feed prints 16.9% zero-return days at a median
volume of 504 shares, which corrupts any trend signal. Re-run on a consolidated feed before
drawing conclusions about that ETF.

## Review cadence

- Limits: reviewed quarterly, and after any drawdown beyond 10%.
- Vetted list: re-screened quarterly, since debt ratios and revenue mix drift.
- Backtests: re-run after any rule change, always with the out-of-sample split intact.
