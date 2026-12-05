# IndiaTradeCost

What a trade really costs on the Indian stock market: the brokerage, taxes and fees you can look up, plus the two costs you cannot look up. Those are crossing the bid ask spread and moving the price with your own order.

The package keeps two kinds of number strictly apart.

**Published rates.** Brokerage, securities transaction tax (STT), exchange charges, the investor protection levy, the SEBI fee, stamp duty, GST and depository charges. Anyone can check these. Every current rate in the package carries the circular or page it was read from and the date it was read, and the rules for past dates say how sure each date is.

**Our own research.** How wide the order book is for a stock of a given size, and how far an order of a given size moves the price. We know of no public model of them for Indian stocks that applies to an order of any size, so we measured them on our own recording of the NSE order book over 17 sessions, from 11 Nov to 4 Dec 2026. We publish the fitted coefficients, their standard errors, the summary medians by size group and the code that produced them, which reads plain files and, run on our recording, rebuilds the shipped calibration file byte for byte. We do not publish the recorded books or ticks.

Python 3.10 or newer. No dependencies.

## Install

```bash
pip install IndiaTradeCost
```

Or from a clone of this repository:

```bash
pip install .
```

## A first example

```python
from indiatradecost import Stock, round_trip_cost

# A stock that trades a median of ₹268.7 crore a day, moves 1.8% on a typical day,
# and is priced at ₹1,500. These are example figures, not a real stock.
stock = Stock(median_day=268.7e7, volatility=0.018, price=1_500.0)

cost = round_trip_cost(stock, 2_00_000, when="2026-11-20")   # buy and sell ₹2 lakh

round(cost.charges.total, 2)   # 515.76   published charges
round(cost.spread, 2)          # 75.1     half the spread on each leg
round(cost.impact, 2)          # 52.29    the move your own order makes
round(cost.bps(), 2)           # 32.16    all of it, in basis points of one side
```

`when` dates the trade. It sets NSE's tick and, with the default rates, the delivery tax of that day. Every other charge stays at today's rates, so an older trade is priced only partly at its own date's rates; see [Rates for past dates](#rates-for-past-dates). Each result splits its cost three ways, and `cost.as_dict()` lists every line.

## From the command line

```bash
indiatradecost trade 2L --median-day 268.7cr --volatility 0.018 --price 1500 --date 2026-11-20
```

```
Delivery round trip of Rs 200,000.00 a side on 2026-11-20
Brokerage: Angel One
Stock: median day Rs 268.7 crore, daily volatility 1.80%, price Rs 1,500.00

  Charges                   515.76     25.79 bps
  Spread                     75.10      3.76 bps
  Impact                     52.29      2.61 bps
  Total                     643.16     32.16 bps

Charges from today's published rates, in force from 2026-04-01, with the delivery tax in force on 2026-11-20.
Spread and impact from our own fit on 17 recorded sessions, 2026-11-11 to 2026-12-04, at a 30 minute window.
```

Amounts accept `L` for lakh and `cr` for crore. Add `--side buy` for one leg, `--segment intraday` for a same day trade, and `--broker none` for the statutory charges alone.

The charges on their own work for futures and options too:

```bash
indiatradecost round-trip delivery 150000 150000
indiatradecost order futures sell 1500000 --broker none
indiatradecost order options buy 6500 --venue BSE
indiatradecost expiry 3250 --short
```

And `indiatradecost calibration` prints what the model was fitted on, the spread by size group and Y by window. Every coefficient is in `calibration.json`.

## How the three costs behave

One leg of an order worth `value` rupees costs

```
published charges at that order's own size, with the delivery tax of its date
+ value × half the fitted spread
+ value × Y × daily volatility × √(value / median day)
```

Each part grows differently with the order, which is why the package keeps them apart. Charges are heavy on small orders, mostly because the depository fee is a flat ₹23.60 on every sale, GST included. The spread is a fixed share of whatever you trade. Impact grows with the square root of the order, so it is negligible on a small order and the largest cost on a big one.

The example stock above, bought and sold on the same terms at five sizes:

| Order, each side | Charges | Spread | Impact | Total | Total, bps |
|---:|---:|---:|---:|---:|---:|
| ₹10,000 | ₹69.45 | ₹3.76 | ₹0.58 | ₹73.79 | 73.79 |
| ₹1 lakh | ₹293.28 | ₹37.55 | ₹18.49 | ₹349.32 | 34.93 |
| ₹10 lakh | ₹2,295.61 | ₹375.52 | ₹584.63 | ₹3,255.76 | 32.56 |
| ₹1 crore | ₹22,318.92 | ₹3,755.23 | ₹18,487.47 | ₹44,561.63 | 44.56 |
| ₹10 crore | ₹2,22,552.00 | ₹37,552.31 | ₹5,84,625.28 | ₹8,44,729.59 | 84.47 |

The cheapest size in basis points sits in the middle. Below it you pay for the flat depository fee, and above it for your own footprint. The ₹10 crore row is 3.7% of the example stock's median day, a size at which the fitted rule may understate the move; see [The impact](#the-impact).

## Published rates

In force from 1 Apr 2026, read between 22 Oct and 1 Nov 2026, and checked again against Angel One's and Zerodha's charges pages on 6 Dec 2026.

| Charge | Delivery | Intraday | Futures | Options |
|---|---|---|---|---|
| STT | 0.1% on the buy and on the sell | 0.025% on the sell | 0.05% on the sell | 0.15% of the premium on the sell, and 0.15% of the intrinsic value of an exercised option, paid by its holder |
| Stamp duty | 0.015% on the buy | 0.003% on the buy | 0.002% on the buy | 0.003% of the premium on the buy |
| Exchange charge, each side | NSE ₹306.99 a crore | NSE ₹306.99 a crore | NSE ₹182.99 a crore | NSE 0.0355299% of the premium, BSE 0.0325% for Sensex and Bankex options |
| IPFT levy, each side | ₹0.01 a crore | ₹0.01 a crore | ₹0.01 a crore | ₹0.01 a crore |
| SEBI fee, each side | ₹10 a crore | ₹10 a crore | ₹10 a crore | ₹10 a crore |
| GST | 18% of brokerage, exchange charge, IPFT levy, SEBI fee and depository charge | same | same | same |

Sources:

1. NSE circular [NSE/FA/73061](https://nsearchives.nseindia.com/content/circulars/FA73061.pdf) of 27 Feb 2026, for the cash market's exchange charge and the IPFT levy from 1 Mar 2026.
2. Angel One's [pricing](https://www.angelone.in/pricing) and [exchange transaction charges](https://www.angelone.in/exchange-transaction-charges) pages, read 22 Oct to 1 Nov 2026, for STT, stamp duty, the futures and options exchange charges, the SEBI fee and GST.
3. Zerodha's [charges page](https://zerodha.com/charges/), read 31 Oct 2026, which agrees on the futures rates.
4. The higher futures and options STT follows the Union Budget of 1 Feb 2026. [PRS India's analysis](https://prsindia.org/budgets/parliament/union-budget-2026-27-analysis) confirms the new rates. The start date of 1 Apr 2026 is as reported in the press, and we could not open the Finance Act's text itself.

The same sources sit in `RATES.sources`.

### Brokerage

Brokerage and depository charges belong to each broker, so every call names one. Two are built in, and you can define your own with `Broker` and `Fee`.

| Preset | Delivery and intraday | Futures and options | Options at expiry | Depository charge on a delivery sale |
|---|---|---|---|---|
| `ANGEL_ONE` | 0.1% of the order, at most ₹20 and at least ₹5 | ₹20 an order | ₹20 | ₹20 a stock on each sale, plus GST |
| `NO_BROKERAGE` | none | none | none | none |

`ANGEL_ONE` holds Angel One's published rates for individual accounts, read on angelone.in: cash on 22 and 27 Oct 2026, futures on 31 Oct 2026 and options on 1 Nov 2026, all checked again on 6 Dec 2026. Its page gives the depository charge as ₹20 "per scrip per transaction", on the sell side of a delivery trade only, and its fee table bills it per ISIN debit. Neither says whether two sales of the same stock on one day are charged once or twice. `dp_debits` sets how many charges a sale carries, one by default. Angel One also says its brokerage never exceeds the maximum the exchanges and SEBI permit; this preset does not apply that cap, which matters only on very small orders.

### Rates for past dates

A backtest should not charge 2026 rates in 2008, so two rules carry dates:

- **STT on delivery** was 0.125% on each side from 1 Jun 2006 to 30 Jun 2012 and is 0.1% since. These are the dates our research has used. We have not checked them against the Finance Acts that set them. Before 1 Jun 2006 the package also charges 0.1%, which is wrong for trades before the tax began on 1 Oct 2004 and for any different rate it carried before June 2006; neither is modelled.
- **NSE's tick** was ₹0.05 for every stock until 9 Jun 2024. It then fell to ₹0.01 below ₹250, and from 15 Apr 2025 it follows a table of the price. The 2025 table comes from NSE circular [NSE/CMTR/67133](https://nsearchives.nseindia.com/content/circulars/CMTR67133.pdf) of 13 Mar 2025. The 2024 change comes from press and broker reports. The flat ₹0.05 before 2024 is an inference from NSE's own research for March 2004 and reports from just before June 2024, not a reading of every circular in between.

The details sit in `indiatradecost.history.SOURCES`.

## Our own research

### What we recorded

We recorded the NSE order book for the month's 500 most traded stocks, by rupees traded, from Angel One's market data feed, over the 17 sessions from 11 Nov to 4 Dec 2026; 24 Nov was a market holiday. The recording kept every update the feed sent: the best five bids and offers with their quantities, the last trade price and the day's traded volume. The spread fit reads the book once a minute. The impact fit reads every update and treats each rise in the day's volume as a trade at the last price, so several trades between two updates count as one.

Stocks are grouped by market value rank: large 1 to 100, mid 101 to 250 and small 251 to 500. "Outside 500" holds stocks traded heavily enough to be recorded but ranked below 500 by market value. A stock's median day is its median daily rupees traded on NSE alone, not NSE and BSE together, over the six months before the recording. Its volatility is the standard deviation of its daily log returns over the last sixty sessions.

### The spread

For each stock, we took the median quoted spread over each window's snapshots, then the median over the 17 sessions. Across the 498 stocks we fitted

```
log(spread in bps) = a + b log(median day) + c log(volatility) + d log(price)
```

by least squares, for two windows. The opening window runs from 09:16 to 09:30, which is where an order placed at the open trades. The day window runs from 09:16 to 15:15. Standard errors are in brackets.

| Window | a | b, median day | c, volatility | d, price | R² | Stocks |
|---|---:|---:|---:|---:|---:|---:|
| Open | 9.034 (0.187) | −0.280 (0.009) | +0.428 (0.027) | +0.012 (0.006) | 0.76 | 498 |
| Day | 9.670 (0.232) | −0.321 (0.011) | +0.473 (0.033) | +0.006 (0.007) | 0.73 | 498 |

The signs are what you would expect. A stock that trades ten times as much has a book about half as wide at the open. A more volatile stock has a wider book, and price barely matters once the other two are known. The fit explains three quarters of the variation across stocks, and it lands within 0.3 bps of the measured median in every group:

| Window | Group | Stocks | Median day | Spread measured | Spread fitted | Depth on five levels, one side | Minutes at one tick |
|---|---|---:|---:|---:|---:|---:|---:|
| Open | Large | 100 | ₹268.7 crore | 3.46 bps | 3.69 bps | ₹8.7 lakh | 5.5% |
| Open | Mid | 130 | ₹101.2 crore | 4.90 bps | 5.04 bps | ₹4.1 lakh | 2.4% |
| Open | Small | 139 | ₹59.1 crore | 6.07 bps | 6.27 bps | ₹1.7 lakh | 1.6% |
| Open | Outside 500 | 129 | ₹34.6 crore | 7.43 bps | 7.69 bps | ₹1.0 lakh | 1.2% |
| Day | Large | 100 | ₹268.7 crore | 2.17 bps | 2.31 bps | ₹11.1 lakh | 21.3% |
| Day | Mid | 130 | ₹101.2 crore | 3.27 bps | 3.29 bps | ₹5.2 lakh | 12.4% |
| Day | Small | 139 | ₹59.1 crore | 4.36 bps | 4.27 bps | ₹2.2 lakh | 8.5% |
| Day | Outside 500 | 129 | ₹34.6 crore | 5.25 bps | 5.38 bps | ₹1.4 lakh | 5.1% |

Books are about half as wide again in the opening quarter hour as over the whole day. The same form fits the rupees resting on the five levels of a side; those coefficients are in the calibration file. A fitted spread is never allowed below one tick, and the model charges half the spread on each leg.

### The impact

We signed each recorded trade by the side of the book it hit: a buy at or above the offer standing just before it, a sale at or below the bid, otherwise by the side of the middle, otherwise by the tick rule. We then added up net buying over clock windows from 09:15 to 15:15. For each window length we fitted

```
move of the middle price / daily volatility = Y × sign(net buying) × √(|net buying| / median day)
```

by least squares through zero, with each stock day as a cluster for the standard error. This is the square root rule, and Y is its one free number.

| Window | Y | Standard error | Windows | Log log slope |
|---:|---:|---:|---:|---:|
| 1 minute | 0.623 | 0.006 | 612,000 | 0.63 |
| 5 minutes | 0.709 | 0.010 | 122,400 | 0.87 |
| 15 minutes | 0.782 | 0.017 | 40,800 | 0.69 |
| 30 minutes | 0.842 | 0.022 | 20,400 | 0.81 |
| 60 minutes | 0.888 | 0.032 | 10,200 | 0.55 |
| 120 minutes | 0.882 | 0.046 | 5,100 | 0.61 |
| Full day | 0.740 | 0.079 | 1,700 | 0.79 |

Y rises with the window up to about an hour, because a longer window holds more of the move. It holds near 0.88 at two hours and falls at a full day, where only 1,700 windows remain and the error is widest. Fitted on each session alone, Y at 30 minutes ranged from 0.66 to 1.05. The model uses 30 minutes by default, and `minutes=` picks another.

The last column checks the shape: across bins of the traded share of a day, the move grew with a slope between 0.55 and 0.87 on a log scale, depending on the window, against 0.5 for an exact square root. So treat the square root rule as an approximation. Against the recorded moves it charges too much for small orders and somewhat too little for the largest ones in the sample: at 30 minutes, net buying of 4% to 7% of a day moved the price 13% to 14% more than the rule gives. The shape check stops at a tenth of a day, and the package raises an `ExtrapolationWarning` for any order larger than that.

These standard errors treat each stock on each day as independent. Measured instead from how much Y moves between sessions, the 30 minute standard error is about 0.029, some 30% wider than the 0.022 above, because some days move every stock together. `fit/fit_impact.py --by-day` prints both.

### How far to trust it

Plainly, this is a first measurement, not a settled one.

- **Seventeen sessions over four weeks.** A fit on 11 Nov to 4 Dec 2026 may not hold in a busier or quieter market, and Y moved between 0.66 and 1.05 from one session to the next. Check it against your own fills.
- **Impact comes from large caps only.** Y was fitted on the 100 largest stocks. Smaller stocks are priced with the same Y and their own volatility and median day. That is an extrapolation we have not tested.
- **Impact is the whole market's flow.** It measures everyone's net buying together, not one trader's order worked over time, which is what the square root rule was found on. A slice worked through a window pays on average less than the move measured at the window's end. That pulls the other way from the shortfall at the largest sizes above, and we have not measured which wins for a real order.
- **Large orders are extrapolated.** Past a tenth of the stock's median day the shape was not checked at all.
- **The past is a reach.** Applying the spread fit to earlier years assumes the link between liquidity and spread held then too. A fit on four weeks of late 2026 cannot test that. The tick floor helps, because ticks were coarser before 2024.

To use your own coefficients, refit on your own recording and point the package at the result:

```bash
export INDIATRADECOST_CALIBRATION=/path/to/calibration.json
```

The code that produced the shipped fits is in [`fit/`](https://github.com/tarunn613/IndiaTradeCost/blob/main/fit/README.md), reading plain files, with the format it expects. Run on our recording, it rebuilds the shipped calibration file byte for byte. Our impact fit used the updates of the 100 large caps alone, and that guide says how to repeat it. You can also pass your own `y=` straight to `impact_share` or `leg_cost`.

## What it does not cover

- Spread and impact for futures and options. The charges cover them, but our recording held cash equity books only.
- BSE cash and BSE futures, currency and commodity derivatives, and the physical settlement of stock futures and options.
- The opening and closing auctions. The fits cover continuous trading.
- Capital gains tax, account maintenance fees, margin interest and service fees such as call and trade.
- BSE's lower charge on Sensex 50 and stock options, 0.005%. The package charges every BSE option 0.0325%, the Sensex and Bankex rate.
- Past rates other than the delivery tax and the tick. Exchange charges, the SEBI fee, stamp duty (set by each state before July 2020), GST (service tax before July 2017) and brokerage stay at today's values for every date.
- BSE's own investor protection charge. NSE's IPFT levy is charged on NSE orders only.
- Rounding on contract notes. Some brokers round lines; this package does not.

## Keeping it current

Rates change, most often at the Union Budget in February and through exchange circulars. If a rate here has changed, please open an issue with a link to the source.

## Licence

The code is MIT licensed, in `LICENSE`.

The fitted numbers in `calibration.json` are our own research and are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), in `LICENSE-DATA.md`. You may use them for anything, commercial or not, as long as you credit them, for example:

> Fitted coefficients from IndiaTradeCost by HERCULES, https://github.com/tarunn613/IndiaTradeCost, licensed under CC BY 4.0.

The statutory rates belong to the exchanges, the regulator and the brokers that publish them. To cite the package itself, use the "Cite this repository" button on GitHub, which reads `CITATION.cff`.

Built by HERCULES.
