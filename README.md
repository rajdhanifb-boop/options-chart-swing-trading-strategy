# Options Chart Swing Trading Strategy (Backtest)

A test of a Nifty option-selling strategy on 5 years of real 1-minute option prices
(Dec 2020 – Dec 2025, weekly expiry), using the **option's own chart**, not the Nifty chart.

## The rules tested
- **Swing low / swing high:** a candle whose low (or high) is beyond the 2 candles on each side.
- **Selling:** when a candle closes below the latest swing low, sell 5 lots. On the next new
  swing-low break sell 4, then 3, 2, 1 (maximum 15 lots).
- **Hedge:** every sale is protected by buying the same type of option (CE or PE) further out,
  priced at about 10% of the premium sold, same number of lots.
- **Exit:** when a candle closes above the latest swing high, close everything.
- **Stop loss is compulsory:** nothing is sold unless a stop loss exists above the selling price
  (the latest swing high, or a fixed % / points stop in some variations). If there is none yet, the trade waits.
  The stop is hit only when a candle of the trade's own timeframe *closes* above it, so a 3-minute trade
  needs a 3-minute close.
- Intraday only: no new trades after 3:00 PM, everything closed at 3:15 PM.
- Tested on ATM, OTM1, OTM2, for both Calls and Puts, on 1- to 10-minute charts.
- Costs included: brokerage, taxes and 0.5% slippage. Lot size 65.

## Result (net profit after costs, Rs lakh, 5 years, CE + PE together)

**These numbers, `results.csv` and `results_your_rules.csv` are from before the compulsory stop loss rule.**
Run the test again to get new ones.

| Timeframe | ATM | OTM1 | OTM2 |
|---|---|---|---|
| 1 min | -226.2 | -193.5 | -167.1 |
| 2 min | -91.6 | -80.0 | -71.0 |
| 3 min | -39.8 | -32.4 | -27.7 |
| 5 min | -13.6 | -11.3 | -10.6 |
| 7 min | -0.6 | -3.5 | -1.6 |
| 9 min | +2.9 | +1.8 | +1.9 |
| 10 min | +2.5 | +1.2 | +0.8 |

**In short:** the idea has a small edge before costs, but costs remove it. Not ready for real money.
The best tweak found was a 30% stop-loss instead of the swing-high exit, 3-candle swings and
7–10 minute charts, but even that was small and not consistent from year to year.

## How to run it
See [HOW_TO_RUN.txt](HOW_TO_RUN.txt). In short: install Python, then
```
pip install -r requirements.txt
python run_all.py
```
The first run downloads about 630 MB of price data from the public Hugging Face dataset
`artist-23/nifty-options-data`.

## Files
- `run_all.py` – one-click: download data, prepare it, run the test, save `results.csv`
- `prep.py` – combines the downloaded files into one table
- `bt.py` – the strategy test itself
- `test_stop_loss.py` – checks that the stop loss rule works (`python test_stop_loss.py`)
- `summ.py` – detailed summary of a results file
- `cfg_*.json` – rule variations that were tested
- `results.csv`, `results_your_rules.csv` – saved results

*This is a historical test for learning, not financial advice.*
