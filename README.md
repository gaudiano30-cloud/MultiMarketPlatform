# Multi-Market Financial Data Analysis Platform

A Dash web app for looking at prices, returns and risk across 29 markets: stock exchanges, bond, commodities and currencies. We built it as the project for Module 1 (Python for developers) of the Master in Financial Engineering for Portfolio and Risk Management (Università Cattolica del Sacro Cuore, Milan).

The data comes from Yahoo Finance. A script downloads it into a local SQL database, and the dashboard only reads from there.

To get in the Dashboard you need a password and a code from an authenticator app.

## What you can do with it
- Pick an asset class, narrow it down by region and open a market from the menu or by clicking its marker on the globe.
- Dig into a single instrument across several tabs:
    - price history with OHLC (Open, High, Low, Close) candles and volume
    - returns and their distribution
    - dividends for stocks and ETFs
    - financial indicators (latest Yahoo reports): market Cap, PE, EPS, PB, DY, Forward PE, Shares Outstanding, Bid, Ask, Week 52 High, Week 52 Low
    - risk page with volatility, Sharpe and Sortino ratios, maximum drawdown, historical VaR and expected shortfall
    - benchmark, stocks on Borsa Italiana and Deutsche Börse also get beta and tracking error against the FTSE MIB and the EURO STOXX 50.
- Comparison: every instrument rebased to 100 and a correlation heatmap.
- Switch between daily, weekly, monthly and annual views over any date range.
- Export single chart data to Excel or a entire instrument data in one workbook.
- Star the instruments you prefer and create your personal *My Watchlist*.

## Project architecture

```text
.
├── main.py               # Dash app: layout, callbacks, charts, Excel export
├── config.py             # paths, environments, market catalogue, constants
├── style.py              # colours, fonts, chart styling, page template
├── watchlist.py          # starred instruments per user (own SQLite file)
├── requirements.txt
├── analytics/
│   └── metrics.py        # returns, volatility, Sharpe, VaR, drawdown, correlations, etc.
├── database/
│   ├── data_manager.py   # command-line tool: download, validate, store
│   ├── connection.py     # SQLite schema and connections
│   └── repository.py     # read-only queries used by the dashboard
├── providers/
│   ├── base.py           # the DataProvider interface
│   ├── yahoo_provider.py # Yahoo Finance over plain HTTP
│   └── mock_provider.py  # synthetic data for demos and fallback
├── authentication/       # sign-up, sign-in, TOTP, sessions, rate limiting
│   ├── templates/
│   └── static/
├── assets/               # logo and chart_tools.js (full-screen charts)
```

When you run from source, the databases, the secret key and the watchlist are created at runtime inside `database/` (the technical docs cover the other environments).

## Please Note:
- Yahoo Finance has no official API. yfinance is not an official API, it is an open-source Python library created by third-party developers. For this reason we decide to develop a package to download data from Yahoo Finance from scratch. See [technical-documentation.md](technical-documentation.md) for more info.
- Bonds are covered through ETFs such as IEF, TLT and LQD, not individual bonds. We decided to use ETFs as a proxy for the yield curve across maturity ranges (e.g., 7–10y).
- Futures are Yahoo's generic continuous series (`ES=F`, `CL=F` and so on), not single contracts. That's why the term structure tab explains what's missing instead of drawing a curve.
- Risk figures use daily data, 252 trading days a year and a flat 2% risk-free rate (set as our convention) for every currency (both constants live in `config.py`).

## Getting started
### with Terminal on local machine
You'll need Python 3.10 or newer, plus an internet connection for the first download. 
```bash
git clone https://github.com/gaudiano30-cloud/MultiMarketPlatform
cd Multi-Market-Platform
python3 -m venv .venv
source .venv/bin/activate              # venv\Scripts\activate  on Windows          
pip install -r requirements.txt
```
#### 1. Download the data
The dashboard won't start until the database exists, so this comes first:
```bash
python -m database.data_manager
```
It fetches daily history from January 2015 onwards for all 122 tickers in the catalogue. There's a one-second pause between tickers, which means the first run takes a few minutes. This "one-second pause" is meant to prevents us from overloading Yahoo with requests and avoids getting our IP address blocked. If Yahoo has entirely no usable prices for a ticker, that ticker gets simulated data instead, written to a separate file (`market_data_mock.db`) so it can't be mistaken for the real thing. **!!!**
#### 2. Start the app
```bash
python main.py
```
Then open <http://127.0.0.1:8080> on your browser.

#### 3. Create your account
Click **Sign up**, choose a username and a password of at least 12 characters, then scan the QR code with any TOTP app and type-in the 6-digit code.
From that moment, signing in takes your username and password.
Sessions end after 30 minutes of inactivity, and after 8 hours no matter what.
#### 4. No internet? No problem, use simulated data
```bash
python -m database.data_manager --catalog-only
python -m database.data_manager --mock --start 2020-01-01
python main.py
```
With no real prices in the database, the *Auto* data source falls back to the simulated series and every tab shows a warning banner while it does. The market comparison tab sticks to real data in Auto mode, so switch the data source to *Simulated data only* there. Fonts and the globe's map are loaded from the web, which means the globe stays blank offline; the menus work fine.
#### 5. Keeping the data up to date
**Run the data manager again whenever you want fresher prices**.
Existing rows are updated, not duplicated. Restart `main.py` afterwards so the "last update" date in the header catches up.

| Command                                                               | What it does                                                                  |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| `python -m database.data_manager`                                     | Full update of every market                                                   |
| `python -m database.data_manager --new-only`                          | Only tickers that have no prices yet (handy after adding some to `config.py`) |
| `python -m database.data_manager --market EQ_IT`                      | One market only; repeat the flag for more                                     |
| `python -m database.data_manager --start 2020-01-01 --end 2025-01-01` | Custom window (the end date is excluded)                                      |
| `python -m database.data_manager --catalog-only`                      | Refresh markets and instruments without downloading anything                  |
| `python -m database.data_manager --mock`                              | Simulated data, written to `market_data_mock.db`                              |
| `python -m database.data_manager --verify`                            | Read-only check of the database (add `--mock` to check the simulated one)     |

### with cloud Render
To run our software in the cloud, we used Render. Render is a cloud platform used to host applications. To launch the app, simply go to the following address: https://multimarketplatform.onrender.com/

### with app software (for macOS)
Simply run the received .dmg file.
Otherwise, here are the commands to replicate the creation of an app on macOS, starting from the repository containing all the software code
```bash
python -m venv .venv
source .venv/bin/activate 
pip install -r requirements.txt
pip install pyinstaller pywebview   
unset DATA_DIR
python -m database.data_manager
python -m database.data_manager --verify
python -m database.data_manager --mock
python -m database.data_manager --verify --mock
#create a file desktop.py in the same folder
pyinstaller --noconfirm --windowed --name MultiMarket --paths . \
  --add-data "assets:assets" \
  --add-data "authentication/templates:authentication/templates" \
  --add-data "authentication/static:authentication/static" \
  --add-data "database/market_data.db:seed" \
  --collect-all dash \
  --collect-all dash_mantine_components \
  desktop.py
mkdir dmg
ditto dist/MultiMarket.app dmg/MultiMarket.app
ln -s /Applications dmg/Applications
hdiutil create -volname "Multi-Market" -srcfolder dmg -ov -format UDZO MultiMarket.dmg
```

```bash
"""Entry point of the packaged app: the dashboard in its own window."""
import shutil
import socket
import threading
import time

import webview

from config import BASE_DIR, DATA_DIR


def copy_bundled_data():
    """On first launch, copy the databases shipped inside the app."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for source in (BASE_DIR / "seed").glob("*.db"):
        target = DATA_DIR / source.name
        if not target.exists():
            shutil.copy(source, target)


def free_port():
    """Ask the system for a port nobody is using."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_for(port, timeout=20):
    """Wait until the Flask server accepts connections."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.2)


if __name__ == "__main__":
    copy_bundled_data()
    from main import app  # main.py checks the database when imported

    port = free_port()
    threading.Thread(target=app.run, daemon=True,
                     kwargs={"host": "127.0.0.1", "port": port}).start()
    wait_for(port)

    webview.settings["ALLOW_DOWNLOADS"] = True  # needed by the Excel export
    webview.create_window("Multi-Market Platform", f"http://127.0.0.1:{port}",
                          width=1440, height=900)
    webview.start()
```

## Documentation
[technical-documentation.md](technical-documentation.md) explains in more details how the pieces technically fit together: configuration and environments, the data pipeline, the database schema, how each metric is calculated, the authentication design, deployment notes and the full list of markets and tickers.
