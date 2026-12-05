# Fitting the model on your own recording

The coefficients that ship with the package were fitted on 17 sessions of our own recording of the NSE order book, from 11 Nov to 4 Dec 2026. This folder holds the code that produced them, changed only to read plain files instead of our recorder's folders.

On 6 Dec 2026 we ran these three scripts on that recording, for version 0.2.1: the books of all 500 recorded stocks for the spread, and the updates of the 100 large caps alone for the impact. Both fits matched our internal ones in every field, as did the day by day fit, and `make_calibration.py`, with `about-indiatradecost.json`, wrote the shipped calibration file byte for byte:

```
sha256 66d243f94da861d49a38ad518748473f9bf484ac51fce96cfaa00b323748bd95  src/indiatradecost/calibration.json
```

The recording itself is not published. If you record the book yourself, the same code fits the same model to your own days and stocks.

## What you need

Run the scripts from a clone of this repository, in this folder:

```bash
pip install "IndiaTradeCost[fit]"
```

Each input may be a `.csv` or `.parquet` file, or a folder of them read in name order; a day split across several files is gathered back together. A `time` with a time zone is converted to IST; a `time` without one is taken to be IST already.

### Books, for the spread: one row for each stock at each snapshot

| Column | What it holds |
|---|---|
| `time` | the snapshot's date and time |
| `symbol` | the stock |
| `bid1` to `bid5`, `ask1` to `ask5` | the prices of the best five levels on each side |
| `bid1_qty` to `bid5_qty`, `ask1_qty` to `ask5_qty` | the shares resting at each of them |

A snapshot a minute is enough. A file without the deeper levels still fits the spread, but its depth figures then count only the levels it holds.

### Updates, for the impact: one row for each update of a stock's book

| Column | What it holds |
|---|---|
| `time` | the update's date and time, to the millisecond if you have it |
| `symbol` | the stock |
| `bid1`, `ask1` | the best bid and offer after the update |
| `last_price` | the last traded price |
| `volume` | the day's traded shares so far, counting up |

A rise in `volume` between two updates of a stock is read as one trade of that many shares at `last_price`, so the more often you record, the closer this comes to every trade. Updates of one stock at the same instant must stay in the order they were recorded. A books file that holds these columns serves too, more coarsely.

The impact fit fits every stock it is given. Ours was given the updates of the 100 largest stocks by market value alone, so to repeat it, cut your updates to the stocks you want Y for before running it.

### Liquidity: one row for each stock

| Column | What it holds |
|---|---|
| `symbol` | the stock |
| `median_day` | its median daily rupees traded on the exchange you recorded, over the six months before the recording; ours is NSE alone |
| `volatility` | the standard deviation of its daily log returns over sixty sessions, as a share |
| `group` | optional, any label for the summary table, such as a size band |

## Running the fits

```bash
python fit_spread.py books/ liquidity.csv --month 2026-10 --out spread_fit.json
python fit_impact.py updates/ liquidity.csv --out impact_fit.json --by-day by_day.json
python make_calibration.py spread_fit.json impact_fit.json --about about.json --out calibration.json
```

`--month` records which month your liquidity figures come from. `--by-day` also fits Y on each day alone and prints the standard error that the day to day spread implies, which is wider than the stock day clustered one when some days move every stock together. `about.json` holds the words that describe your recording, such as the venue, the book and the stocks, and, for a file you publish, its licence and credit line. `about-indiatradecost.json` is ours. Leave `--about` out for plain defaults.

Then point the package at your file:

```bash
export INDIATRADECOST_CALIBRATION=/path/to/calibration.json
indiatradecost calibration
```

## Trying it without a recording

`example_books.py` writes a small made up pair of files, a books file that also serves as updates, and a liquidity file:

```bash
python example_books.py --out-dir /tmp/example
python fit_spread.py /tmp/example/books.csv /tmp/example/liquidity.csv --out /tmp/example/spread_fit.json
python fit_impact.py /tmp/example/books.csv /tmp/example/liquidity.csv --out /tmp/example/impact_fit.json
```

Its numbers mean nothing about any market. It plants two rules so the fits have something to find. The spread fit returns the planted exponents to within about 0.01. The impact fit at one minute returns the planted coefficient of 0.8, with a log log slope near 0.5. At longer windows its Y grows, because the made up flow keeps its direction from one minute to the next.

## What the fits do

**The spread and depth fit.** For each stock and day, take the median over the window's snapshots of the quoted spread in basis points, of the rupees resting on each side's five levels, and of the price, keeping only snapshots with both sides of the book standing. Take the median of those over the days. A stock's depth is the mean of its two sides. Then, across stocks, fit by least squares

    log(spread in bps) = a + b log(median day) + c log(volatility) + d log(price)

and the same for log(depth). Two windows are fitted: the opening quarter hour, 09:16 to 09:30, and the continuous session, 09:16 to 15:15.

**The impact fit.** Sign each trade: a buy at or above the offer standing just before it, which is the last two sided quote, a sale at or below the bid, otherwise by the side of the middle, and where the quote says nothing, by the tick rule. Only trades from 09:15 to 15:15 count. Add net buying up over clock windows from 09:15, and measure the move of the middle price over each window, from the last quote at or before its start to the last quote at or before its end. Divide the move by the stock's daily volatility and fit

    move / volatility = Y x sign(net buying) x sqrt(|net buying| / median day)

by least squares through zero, with each stock day as one cluster for the standard error. That standard error treats days as independent of each other across stocks; the day by day fit shows how much wider it is when they are not. The shape is reported in twenty bins of the traded share of a day, from a millionth to a tenth, each with fifty windows or more. A log log slope near 0.5 is the square root rule.

One limit worth repeating. This measures the whole market's net buying, not one trader's order worked over time, and a slice worked through a window pays on average less than the move measured at the window's end.
