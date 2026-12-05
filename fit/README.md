# Fitting the model on your own recording

The coefficients that ship with the package were fitted on eight sessions of one month. If you
record the book yourself, refit on your own days and your own stocks. Nothing here needs our data.

You need two files.

## books.csv, one row for each snapshot of the book

| Column | What it holds |
|---|---|
| `time` | the snapshot's timestamp, with the date, in the market's own time zone |
| `symbol` | the stock |
| `bid1` to `bid5`, `ask1` to `ask5` | the prices of the best five levels on each side |
| `bid1_qty` to `bid5_qty`, `ask1_qty` to `ask5_qty` | the shares resting at each of them |
| `last_price` | the last traded price at the snapshot |
| `volume` | the day's traded shares so far, counting up |

A snapshot a minute is enough for the spread. The impact fit reads `volume` rising from one
snapshot to the next as a trade of that many shares at `last_price`, so the more often you record,
the better that fit is. Levels past the first are used for depth only, so a file with `bid1` and
`ask1` alone still fits the spread and the impact.

## liquidity.csv, one row for each stock

| Column | What it holds |
|---|---|
| `symbol` | the stock |
| `median_day` | its median daily rupees traded, over six months before the recording |
| `volatility` | the standard deviation of its daily log returns over sixty sessions, as a share |
| `group` | optional, any label you want the summary table grouped by |

Both files may be `.csv` or `.parquet`.

## Running the fits

```bash
pip install "india-cost-model[fit]"

python fit_spread.py books.csv liquidity.csv --out spread_fit.json
python fit_impact.py books.csv liquidity.csv --out impact_fit.json
python make_calibration.py spread_fit.json impact_fit.json --out calibration.json
```

Point the package at your own file with the `INDIA_COST_MODEL_CALIBRATION` environment variable:

```bash
export INDIA_COST_MODEL_CALIBRATION=/path/to/calibration.json
```

## Trying it without a recording

`example_books.py` writes a small synthetic pair of files, so you can run the whole chain before
you have recorded anything. Its numbers are made up. It plants a spread rule that `fit_spread.py`
recovers to three decimal places, and a per minute flow rule that adds up to a straight line, so
`fit_impact.py` reports a log log slope near 1 on it rather than the 0.5 of a square root. Seeing
that is the point: the slope is how you tell a real book from an invented one.

```bash
python example_books.py --out-dir /tmp/example
python fit_spread.py /tmp/example/books.csv /tmp/example/liquidity.csv --out /tmp/example/spread_fit.json
```

## What the fits do

**The spread and depth fit.** For each stock and day, take the median over the window's snapshots
of the quoted spread in basis points, and of the rupees resting on five levels, averaging the two
sides. Take the median of those over the days. Then, across stocks, fit by least squares

    log(spread in bps) = a + b log(median day) + c log(volatility) + d log(price)

and the same for log(depth in rupees). Two windows are fitted: the opening fifteen minutes, where
an order placed at the open trades, and the whole continuous session.

**The impact fit.** Sign each trade: a buy if it printed at or above the offer standing just
before it, a sale if at or below the bid, otherwise by which side of the middle it fell, otherwise
by the tick rule. Add up net buying in rupees over clock windows. For each window, measure the
move of the middle price from start to end, divide it by the stock's daily volatility, and fit

    move / volatility = Y x sign(net buying) x sqrt(|net buying| / median day)

by least squares through zero, with each stock day as one cluster for the standard error. The
shape is reported in bins of the traded share of a day: a log log slope near 0.5 is the square
root rule.

One limit worth repeating. This measures the whole market's net buying, not one trader's order
worked over time, and a slice worked through a window pays on average less than the move measured
at the window's end.
