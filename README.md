# india-cost-model

What a trade really costs on the Indian stock market: the brokerage, taxes and fees you can look up, plus the two costs you cannot look up. Those are crossing the bid ask spread and moving the price with your own order.

The package keeps two kinds of number strictly apart.

**Published rates.** Brokerage, securities transaction tax (STT), exchange charges, the investor protection levy, the SEBI fee, stamp duty, GST and depository charges. Anyone can check these. Every rate in the package carries the circular or page it was read from and the date it was read.

**Our own research.** How wide the order book is for a stock of a given size, and how far an order of a given size moves the price. Nobody publishes these for India, so we measured them on our own recording of the NSE order book over eight sessions in November 2026. We publish the fitted coefficients, their standard errors, the summary medians by size group and the code that produced them. We do not publish the recorded books or ticks.

Python 3.10 or newer. No dependencies.

## Install

```bash
pip install india-cost-model
```

Or from a clone of this repository:

```bash
pip install .
```

## A first example

```python
from india_cost_model import Stock, round_trip_cost

# A stock that trades a median of ₹268.7 crore a day, moves 1.8% on a typical day,
# and is priced at ₹1,500. These are example figures, not a real stock.
stock = Stock(median_day=268.7e7, volatility=0.018, price=1_500.0)

cost = round_trip_cost(stock, 2_00_000, when="2026-11-20")   # buy and sell ₹2 lakh

round(cost.charges.total, 2)   # 515.76   published charges
round(cost.spread, 2)          # 74.82    half the spread on each leg
round(cost.impact, 2)          # 51.11    the move your own order makes
round(cost.bps(), 2)           # 32.08    all of it, in basis points of one side
```

`when` dates the trade, which sets the tax and NSE's tick size for that day, so the same call prices a trade in 2009 correctly. Each result splits its cost three ways, and `cost.as_dict()` lists every line.

## From the command line

```bash
india-cost-model trade 2L --median-day 268.7cr --volatility 0.018 --price 1500 --date 2026-11-20
```

```
Delivery round trip of Rs 200,000.00 a side on 2026-11-20
Brokerage: Angel One
Stock: median day Rs 268.7 crore, daily volatility 1.80%, price Rs 1,500.00

  Charges                   515.76     25.79 bps
  Spread                     74.82      3.74 bps
  Impact                     51.11      2.56 bps
  Total                     641.69     32.08 bps

Charges from published rates in force from 2026-04-01.
Spread and impact from our own fit on 8 recorded sessions, 2026-11-11 to 2026-11-20, at a 30 minute window.
```

Amounts accept `L` for lakh and `cr` for crore. Add `--side buy` for one leg, `--segment intraday` for a same day trade, and `--broker none` for the statutory charges alone.

The charges on their own work for futures and options too:

```bash
india-cost-model round-trip delivery 150000 150000
india-cost-model order futures sell 1500000 --broker none
india-cost-model order options buy 6500 --venue BSE
india-cost-model expiry 3250 --short
```

And `india-cost-model calibration` prints what the model was fitted on, with every coefficient.

## How the three costs behave

One leg of an order worth `value` rupees costs

```
published charges at that order's own size, at the rates of its date
+ value × half the fitted spread
+ value × Y × daily volatility × √(value / median day)
```

Each part grows differently with the order, which is why the package keeps them apart. Charges are heavy on small orders, because of the brokerage minimum and the flat depository fee. The spread is a fixed share of whatever you trade. Impact grows with the square root of the order, so it is negligible on a small order and the largest cost on a big one.

The example stock above, bought and sold on the same terms at five sizes:

| Order, each side | Charges | Spread | Impact | Total | Total, bps |
|---:|---:|---:|---:|---:|---:|
| ₹10,000 | ₹69.45 | ₹3.74 | ₹0.57 | ₹73.76 | 73.76 |
| ₹1 lakh | ₹293.28 | ₹37.41 | ₹18.07 | ₹348.76 | 34.88 |
| ₹10 lakh | ₹2,295.61 | ₹374.11 | ₹571.43 | ₹3,241.15 | 32.41 |
| ₹1 crore | ₹22,318.92 | ₹3,741.11 | ₹18,070.20 | ₹44,130.23 | 44.13 |
| ₹10 crore | ₹2,22,552.00 | ₹37,411.08 | ₹5,71,429.89 | ₹8,31,392.97 | 83.14 |

The cheapest size in basis points sits in the middle. Below it you pay for the brokerage minimum, and above it you pay for your own footprint.

## Published rates

In force from 1 Apr 2026, read between 22 Oct and 1 Nov 2026.

| Charge | Delivery | Intraday | Futures | Options |
|---|---|---|---|---|
| STT | 0.1% on the buy and on the sell | 0.025% on the sell | 0.05% on the sell | 0.15% of the premium on the sell, and 0.15% of the intrinsic value of an exercised option, paid by its holder |
| Stamp duty | 0.015% on the buy | 0.003% on the buy | 0.002% on the buy | 0.003% of the premium on the buy |
| Exchange charge, each side | NSE ₹306.99 a crore | NSE ₹306.99 a crore | NSE ₹182.99 a crore | NSE 0.0355299% of the premium, BSE 0.0325% |
| IPFT levy, each side | ₹0.01 a crore | ₹0.01 a crore | ₹0.01 a crore | ₹0.01 a crore |
| SEBI fee, each side | ₹10 a crore | ₹10 a crore | ₹10 a crore | ₹10 a crore |
| GST | 18% of brokerage, exchange charge, IPFT levy, SEBI fee and depository charge | same | same | same |

Sources:

1. NSE circular [NSE/FA/73061](https://nsearchives.nseindia.com/content/circulars/FA73061.pdf) of 27 Feb 2026, for the cash market's exchange charge and the IPFT levy from 1 Mar 2026.
2. Angel One's [pricing](https://www.angelone.in/pricing) and [exchange transaction charges](https://www.angelone.in/exchange-transaction-charges) pages, read 22 Oct to 1 Nov 2026, for STT, stamp duty, the futures and options exchange charges, the SEBI fee and GST.
3. Zerodha's [charges page](https://zerodha.com/charges/), read 31 Oct 2026, which agrees on the futures rates.
4. The higher futures and options STT from 1 Apr 2026 follows the Union Budget of 1 Feb 2026, as reported, for example, in [PRS India's analysis](https://prsindia.org/budgets/parliament/union-budget-2026-27-analysis). We could not open the Finance Act's text itself.

The same sources sit in `RATES.sources`.

### Brokerage

Brokerage and depository charges belong to each broker, so every call names one. Two are built in, and you can define your own with `Broker` and `Fee`.

| Preset | Delivery and intraday | Futures and options | Options at expiry | Depository charge on a delivery sale |
|---|---|---|---|---|
| `ANGEL_ONE` | 0.1% of the order, at most ₹20 and at least ₹5 | ₹20 an order | ₹20 | ₹20 a stock a day, plus GST |
| `NO_BROKERAGE` | none | none | none | none |

`ANGEL_ONE` holds Angel One's published rates for individual accounts, read on angelone.in: cash on 22 and 27 Oct 2026, futures on 31 Oct 2026 and options on 1 Nov 2026.

### Rates for past dates

A backtest should not charge 2026 rates in 2008, so two rules carry dates:

- **STT on delivery** was 0.125% on each side from 1 Jun 2006 to 30 Jun 2012 and 0.1% outside those dates. These are the dates our research has used. We have not checked them against the Finance Acts that set them. Any different rate before June 2006 is not modelled.
- **NSE's tick** was ₹0.05 for every stock until 9 Jun 2024. It then fell to ₹0.01 below ₹250, and from 15 Apr 2025 it follows a table of the price. The 2025 table comes from NSE circular [NSE/CMTR/67133](https://nsearchives.nseindia.com/content/circulars/CMTR67133.pdf) of 13 Mar 2025. The 2024 change comes from press and broker reports. The flat ₹0.05 before 2024 is an inference from NSE's own research for March 2004 and reports from just before June 2024, not a reading of every circular in between.

The details sit in `india_cost_model.history.SOURCES`.

## Our own research

### What we recorded

We recorded the NSE order book for the month's 500 most traded stocks, by rupees traded, from Angel One's market data feed, over the eight sessions from 11 to 20 Nov 2026. The recording kept every update the feed sent: the best five bids and offers with their quantities, the last trade price and the day's traded volume. The spread fit reads the book once a minute. The impact fit reads every update and treats each rise in the day's volume as a trade at the last price, so several trades between two updates count as one.

Stocks are grouped by market value rank: large 1 to 100, mid 101 to 250 and small 251 to 500. "Outside 500" holds stocks traded heavily enough to be recorded but ranked below 500 by market value. A stock's median day is its median daily rupees traded over the six months before the recording. Its volatility is the standard deviation of its daily log returns over the last sixty sessions.

### The spread

For each stock, we took the median quoted spread over each window's snapshots, then the median over the eight sessions. Across the 498 stocks we fitted

```
log(spread in bps) = a + b log(median day) + c log(volatility) + d log(price)
```

by least squares, for two windows. The opening window runs from 09:16 to 09:30, which is where an order placed at the open trades. The day window runs from 09:16 to 15:15. Standard errors are in brackets.

| Window | a | b, median day | c, volatility | d, price | R² | Stocks |
|---|---:|---:|---:|---:|---:|---:|
| Open | 9.179 (0.198) | −0.286 (0.010) | +0.438 (0.028) | +0.014 (0.006) | 0.75 | 498 |
| Day | 9.713 (0.237) | −0.324 (0.012) | +0.474 (0.034) | +0.013 (0.008) | 0.72 | 498 |

The signs are what you would expect. A stock that trades ten times as much has a book about half as wide at the open. A more volatile stock has a wider book, and price barely matters once the other two are known. The fit explains three quarters of the variation across stocks, and it lands within 0.4 bps of the measured median in every group:

| Window | Group | Stocks | Median day | Spread measured | Spread fitted | Depth on five levels, one side | Minutes at one tick |
|---|---|---:|---:|---:|---:|---:|---:|
| Open | Large | 100 | ₹268.7 crore | 3.43 bps | 3.67 bps | ₹8.7 lakh | 5.0% |
| Open | Mid | 130 | ₹101.2 crore | 4.84 bps | 5.04 bps | ₹3.8 lakh | 2.5% |
| Open | Small | 139 | ₹59.1 crore | 6.24 bps | 6.30 bps | ₹1.6 lakh | 1.7% |
| Open | Outside 500 | 129 | ₹34.6 crore | 7.40 bps | 7.76 bps | ₹1.1 lakh | 0.8% |
| Day | Large | 100 | ₹268.7 crore | 2.16 bps | 2.31 bps | ₹11.1 lakh | 21.1% |
| Day | Mid | 130 | ₹101.2 crore | 3.23 bps | 3.32 bps | ₹5.1 lakh | 12.7% |
| Day | Small | 139 | ₹59.1 crore | 4.21 bps | 4.24 bps | ₹2.2 lakh | 7.5% |
| Day | Outside 500 | 129 | ₹34.6 crore | 5.28 bps | 5.39 bps | ₹1.4 lakh | 4.9% |

Books are about half as wide again in the opening quarter hour as over the whole day. The same form fits the rupees resting on the five levels of a side; those coefficients are in the calibration file. A fitted spread is never allowed below one tick, and the model charges half the spread on each leg.

### The impact

We signed each recorded trade by the side of the book it hit: a buy at or above the offer standing just before it, a sale at or below the bid, otherwise by the side of the middle, otherwise by the tick rule. We then added up net buying over clock windows from 09:15 to 15:15. For each window length we fitted

```
move of the middle price / daily volatility = Y × sign(net buying) × √(|net buying| / median day)
```

by least squares through zero, with each stock day as a cluster for the standard error. This is the square root rule, and Y is its one free number.

| Window | Y | Standard error | Windows | Log log slope |
|---:|---:|---:|---:|---:|
| 1 minute | 0.610 | 0.008 | 288,000 | 0.58 |
| 5 minutes | 0.689 | 0.014 | 57,600 | 0.86 |
| 15 minutes | 0.761 | 0.021 | 19,200 | 0.54 |
| 30 minutes | 0.823 | 0.032 | 9,600 | 0.57 |
| 60 minutes | 0.872 | 0.048 | 4,800 | 0.57 |
| 120 minutes | 0.888 | 0.073 | 2,400 | 0.53 |
| Full day | 0.628 | 0.121 | 800 | 0.25 |

Y rises with the window, because a longer window holds more of the move, until the full day, where only 800 windows remain and the error is wide. The model uses 30 minutes by default, and `minutes=` picks another. The last column checks the shape: across bins of the traded share of a day, the move grew with a slope between 0.53 and 0.58 on a log scale at every window except 5 minutes and the full day. An exact square root would give 0.5.

### How far to trust it

Plainly, this is a first measurement, not a settled one.

- **Eight sessions of one month.** A fit on 11 to 20 Nov 2026 may not hold in a busier or quieter market. Check it against your own fills.
- **Impact comes from large caps only.** Y was fitted on the 100 largest stocks. Smaller stocks are priced with the same Y and their own volatility and median day. That is an extrapolation we have not tested.
- **Impact is the whole market's flow.** It measures everyone's net buying together, not one trader's order worked over time, which is what the square root rule was found on. A slice worked through a window pays on average less than the move measured at the window's end, so charging the whole fitted move is cautious rather than optimistic.
- **The past is a reach.** Applying the spread fit to earlier years assumes the link between liquidity and spread held then too. A fit on November 2026 cannot test that. The tick floor helps, because ticks were coarser before 2024.

To use your own coefficients, refit on your own recording and point the package at the result:

```bash
export INDIA_COST_MODEL_CALIBRATION=/path/to/calibration.json
```

The fitting code and the format it expects are in [`fit/`](fit/README.md). You can also pass your own `y=` straight to `impact_share` or `leg_cost`.

## What it does not cover

- Spread and impact for futures and options. The charges cover them, but our recording held cash equity books only.
- BSE cash and BSE futures, currency and commodity derivatives, and the physical settlement of stock futures and options.
- The opening and closing auctions. The fits cover continuous trading.
- Capital gains tax, account maintenance fees, margin interest and service fees such as call and trade.
- Rounding on contract notes. Some brokers round lines; this package does not.

## Keeping it current

Rates change, most often at the Union Budget in February and through exchange circulars. If a rate here has changed, please open an issue with a link to the source.

## Licence

The code is MIT licensed, in `LICENSE`.

The fitted numbers in `calibration.json` are our own research and are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), in `LICENSE-DATA.md`. You may use them for anything, commercial or not, as long as you credit them, for example:

> Fitted coefficients from india-cost-model by HERCULES, https://github.com/tarunn613/india-cost-model, licensed under CC BY 4.0.

The statutory rates belong to the exchanges, the regulator and the brokers that publish them. To cite the package itself, use the "Cite this repository" button on GitHub, which reads `CITATION.cff`.

Built by HERCULES.
