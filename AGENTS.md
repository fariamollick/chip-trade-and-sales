# Chip Trade and Sales

Test whether shifts in which countries export integrated circuits (HS code 8542) help predict worldwide chip sales.

1. Measure export concentration using the Herfindahl–Hirschman Index (HHI).
2. Forecast worldwide chip sales monthly.
3. Add the trade measures to the sales forecast and compare forecast accuracy with and without them.

## Standing rules

- Use Anaconda Python 3.14.6 on Windows to reproduce the saved baseline backtest. Set `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to `1` for the run. Python 3.12.10 also passes the test suite. Pin dependency versions in `requirements.txt`.
- Treat `data/raw/` as read-only. Save cleaned data in `data/processed/`.
- Keep API keys, tokens, and other secrets out of code, notebooks, and commits. Read secrets from environment variables or Colab secrets.
- Work offline. Use only files in `data/` as data sources. If a required data file is missing, report which file is missing and stop.
- Give every function a docstring and one small test in `tests/`.
- Use comments to explain why the code takes a particular approach, beyond describing what it does.
- Omit `Co-authored-by` lines, AI attribution, and tool credits from commits, code, comments, and all other files. Use only the repository owner's name on commits.
- After each task, summarize what changed and what the repository owner should check.
