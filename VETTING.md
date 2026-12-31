# Vetting a name

The dashboard cannot check Sharia compliance for you. Alpaca's API carries no balance sheet, so
there is no way to compute the ratio screens in the browser. What the dashboard does instead is
hold you to an attestation: an unvetted symbol cannot be bought, and each attestation records the
date and the reason given, so a stale screen is visible rather than assumed.

```
sharia add LIN industrial gases; debt 18% of assets, interest income 0.4%, cash+AR 21%
sharia                       # table of everything vetted, with age and basis
sharia remove LIN
```

A name older than 365 days shows as `! Sharia vetted 2025-03-02, 400 days ago — re-screen due`
in the pre-trade checks.

## The screen

One standard, applied consistently. This repo uses AAOIFI-style thresholds, as written in
`RISK_POLICY.md`. MSCI Islamic and S&P Shariah use different cut-offs; mixing them is how a book
drifts out of compliance, so pick this one and stay on it.

**Layer 1 — business activity.** Excluded outright, whatever the ratios say: conventional banking,
insurance and interest-based finance; alcohol production; tobacco; gambling; adult content;
pork and non-halal food production; conventional weapons; music/film production as the core
business. Retail, transport, industrial and food companies may carry a small share of excluded
revenue — that is what the 5% test in layer 2 is for.

**Layer 2 — three ratio tests.** Each is computed from the latest 10-K, not from a screener you
cannot audit.

| test | limit | where it comes from |
|---|---|---|
| interest-bearing debt / total assets | < 30% | balance sheet: long-term debt + current portion + finance lease liabilities, over total assets |
| interest income / total revenue | < 5% | income statement: interest income line, or the other-income note |
| (cash + interest-bearing receivables) / total assets | < 70% | balance sheet: cash and equivalents + short-term investments + receivables |

**Layer 3 — purification.** If any non-permissible income survives inside the 5% allowance,
donate that share of each dividend rather than spending it. Record the percentage in the
attestation note so it is not guessed at tax time.

**Shortcut worth using:** `SPUS` and `HLAL` publish their holdings, and every constituent has
already passed an AAOIFI-style screen at the fund's last rebalance. A name that sits in one of
them is decent independent evidence — with the caveat that the fund re-screens quarterly and your
copy of the list goes stale, so note the date you checked.

## Where the book actually stands

Concentration, measured against equity ($97,241) rather than against invested capital, because
that is how the guard enforces the 10% name cap:

| symbol | value | % of equity | vs 10% cap |
|---|---|---|---|
| PG | $12,250 | 12.6% | over by $2,526 |
| JNJ | $11,855 | 12.2% | over by $2,130 |
| AAPL | $11,852 | 12.2% | over by $2,127 |
| HD | $11,031 | 11.3% | over by $1,306 |
| TXN | $8,731 | 9.0% | inside |
| NVDA, HLAL + 8 dust positions | < $700 combined | 0.7% | inside |

Five names carry 98.8% of invested capital, so this is a five-stock portfolio wearing fourteen
rows. The guard only blocks *increases*, so the overweights are grandfathered — which means the
policy is currently being violated by the book it is guarding. Trimming the four overweights to
the cap frees about **$8,089**; adding names from cash takes gross exposure from 58% toward the
80% cap, so roughly **$20k** is available before the gross limit binds.

## Shortlist

Seven names, chosen for the sector gaps rather than for a view on the companies. Business-activity
read is mine and easy to check; **the three ratio tests are unverified and are your call** — that
is the attestation.

| symbol | sector (gap filled) | why it diversifies | business screen | what to check on the 10-K |
|---|---|---|---|---|
| LIN | materials | no materials exposure at all; take-or-pay gas contracts, earnings less tied to the consumer cycle | industrial gases sold across food, medical and manufacturing — permissible | moderate leverage; helium and engineering services can add interest income |
| UNP | industrials — rail | freight volumes, the classic non-consumer cyclical | rail is permissible, but coal, ethanol and chemical carloads are a revenue share worth naming | debt/assets is the binding test here; also crude-by-rail revenue |
| ETN | industrials — electrical equipment | grid and data-centre capex, unrelated to staples | electrical equipment is permissible; the aerospace unit has a small government book | confirm defence share of revenue is immaterial; debt/assets |
| COST | consumer staples — retail | PG is a manufacturer paid on price; COST is a retailer paid on membership and traffic | alcohol and tobacco sold at retail — must stay under 5% of revenue | membership fees are core revenue; check the alcohol/tobacco disclosure |
| ISRG | healthcare — medtech | JNJ is pharma-led; this is surgical robotics growth | medical devices — permissible | high cash balance makes interest income the test, not debt |
| GOOGL | communication services | a new sector, and the cheapest breadth available in large caps | advertising content screening; cloud and hardware are clean | cash pile drives interest income; screen ad content policy |
| XOM | energy | nothing in the book is sensitive to oil; it is the one inflation hedge | integrated oil and gas — permitted by AAOIFI-style screens, **excluded by stricter boards**; decide your stance before screening | large absolute debt, small against assets; interest income from downstream finance |

Rejected on sector-cap grounds rather than on compliance: **ADBE**, **MSFT**, **ADI**. Information
technology is already 21.5% of equity (AAPL, NVDA, TXN), so a fourth IT name would breach the 25%
sector guideline before it added any diversification. Buying another semiconductor to diversify a
portfolio that is 9% TXN is not diversification.

**Eighth slot, if you want breadth cheaply:** top up `SPUS` instead of picking an eighth stock.
It is already screened, it is one order, and it fills every gap at once — the trade-off is that
you stop knowing what you own.

Sector weights after adding all seven at ~4% of equity each: IT 21.5%, staples 16.6%, healthcare
16.2%, discretionary 11.3%, industrials 8%, materials 4%, communication 4%, energy 4%. Every
bucket sits inside the 25% guideline.

## What will fail, so do not spend the time

- Banks, insurers, brokers, payments-heavy lenders — interest income is the business model.
- Utilities and REITs — leverage usually blows the 30% debt/assets test before anything else.
- Leveraged or high-debt quality names (a homebuilder, an airline) — same reason.
- Anything where the haram revenue is the revenue: brewers, casinos, tobacco, defence primes.

## Order of operations

1. Pick three or four from the shortlist, not all seven. Vetting is work, and a half-screened list
   is worse than a short honest one.
2. Pull the 10-K, compute the three ratios, write the numbers into the attestation note.
3. `sharia add SYM <the numbers>` — the guard now passes for that name and the date is recorded.
4. Trim the four overweights to the 10% cap, or accept the grandfathering consciously.
5. Size each new entry at 4% of equity with a stop 5-8% away, so the bracket carries the risk
   rather than your attention.
6. Re-screen the whole list once a year, or after any name restates its accounts.
