# Technical documentation

This is the "how it works" companion to the [README](../README.md). It's written for whoever has to change the code next (possibly one of us, six months from now), so it points at files and functions rather than at screens.
## Contents

1. [[#1. Overview|Overview]]
2. [[#2. Repository layout|Repository layout]]
3. [[#3. Configuration and environments|Configuration and environments]]
4. [[#4. The market catalogue|The market catalogue]]
5. [[#5. Data providers|Data providers]]
6. [[#6. The data manager|The data manager]]
7. [[#7. Database schema|Database schema]]
8. [[#8. The dashboard|The dashboard]]
9. [[#9. Analytics|Analytics]]
10. [[#10. Authentication|Authentication]]
11. [[#11. Watchlist|Watchlist]]
12. [[#12. Deployment notes|Deployment notes]]
13. [[#13. Extending the platform|Extending the platform]]
14. [[#14. Limitations|Limitations]]

[[#Appendix A. Market catalogue|Appendix A. Market catalogue]]


## 1. Overview

```text
   Yahoo Finance (HTTP)         MockProvider (synthetic)
			|                             |
	yahoo_provider.py               mock_provider.py
            |                             |
            +-------------+---------------+
                          |
                          v
            database/data_manager.py        <- run by hand, from the command line
                 |                 |
                 v                 v
         market_data.db     market_data_mock.db
                 |                 |
                 +--------+--------+
                          |  read-only
                          v
              database/repository.py
                          |
                          v
     main.py (Dash)  -------------->  analytics/metrics.py
                          |
     authentication/  checks every request before Dash sees it
```

`database/data_manager.py` asks a provider for prices (`providers/yahoo_provider.py`), checks them and writes them into SQL database. It must be run whenever new data are needed.
The dashboard opens the same files on read-only mode and once the data is downloaded the app works offline (apart from fonts and the globe's map, see [[#8. The dashboard|section 8]]. More in details:
- `providers/yahoo_provider.py` downloads data from [Yahoo Finance](https://it.finance.yahoo.com) and returns pandas dataframe. `providers/mock_provider.py` generates data and returns dataframe. `providers/base.py` is the mother class for every providers, giving the abstract methods and classes for every provider developed at the moment or in the future, ensuring modularity and scalability;
- `database/data_manager.py` writes data on database `database/market_data.db`;
- `database/repository.py` only reads data from `database/market_data.db`;
- `database/connection.py` contains SQL instruction to create tables and methods to handle connection;
- `analytics/metrics.py` compute financial metrics on pandas objects referred to financial data stored;
- `authentication/` contains the infrastructure to manage secure dash authentication: `protect_dash(app)` call in `main.py`, plus the watchlist asking who is signed in.

## 2. Repository architecture

| Path                          | What's in it                                                                                                                                            |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `main.py`                     | Creates the Dash app, the layout (`serve_layout`), every callback, the charts and the Excel export. Runs the development server on `127.0.0.1:8080`. ** |
| `config.py`                   | Data paths and runtime environment, the market catalogue (`MARKETS`), instrument types, a few constants.                                                |
| `style.py`                    | Palette, fonts, Plotly styling (`style_figure`, `style_map`), extra CSS and the HTML page template. No logic.                                           |
| `watchlist.py`                | Starred instruments per user, stored in `watchlist.sqlite3`.                                                                                            |
| `analytics/metrics.py`        | Returns, risk and market statistics. Pure pandas, no I/O.                                                                                               |
| `providers/base.py`           | The `DataProvider` interface and the common data format.                                                                                                |
| `providers/yahoo_provider.py` | Yahoo Finance data endpoints.                                                                                                                           |
| `providers/mock_provider.py`  | Deterministic synthetic prices, dividends and fundamentals.                                                                                             |
| `database/connection.py`      | Schema, additive migrations, connection helper.                                                                                                         |
| `database/data_manager.py`    | Command-line tool: loads the catalogue, downloads, validates, stores, verifies.                                                                         |
| `database/repository.py`      | Read-only queries used by the dashboard.                                                                                                                |
| `authentication/`             | Blueprint for sign-up, sign-in, TOTP, sessions and rate limiting, attached to the Dash server by `protect_dash(app)`.                                   |
| `assets/`                     | Used by Dash: the logo image and `chart_tools.js` (full-screen charts).                                                                                 |

## 3. Configuration and environments

`config.py` is imported by nearly every module, and the first thing it does is work out where files should live. That depends on the environment, chosen with `MFE_ENV`:

| `MFE_ENV` | Default when...                                              | Data directory                                                                                                                                                                                         |
| --------- | ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `local`   | running from source                                          | `database/` inside the project                                                                                                                                                                         |
| `cloud`   | `RENDER=true` is set                                         | whatever `DATA_DIR` says (required)                                                                                                                                                                    |
| `desktop` | running from a frozen build (`sys.frozen`, e.g. PyInstaller) | `~/Library/Application Support/MultiMarketPlatform` on macOS, `%LOCALAPPDATA%\MultiMarketPlatform` on Windows, `$XDG_DATA_HOME/MultiMarketPlatform` (or `~/.local/share/MultiMarketPlatform`) on Linux |

If `DATA_DIR` is set it wins in every environment, and it has to be an absolute path. A frozen build refuses to keep its data inside the application bundle and can't run as `local`.

These files are created in the data directory at runtime:

| File                  | Contents                                                                              |
| --------------------- | ------------------------------------------------------------------------------------- |
| `market_data.db`      | Real market data from Yahoo                                                           |
| `market_data_mock.db` | Synthetic data, same schema of `market_data.db`                                       |
| `users_auth.sqlite3`  | Accounts, sessions, rate-limit counters                                               |
| `.flask-secret`       | The app's secret key, created with `0600` permissions when `MFE_SECRET_KEY` isn't set |
| `watchlist.sqlite3`   | Starred instruments                                                                   |

None of them belong in version control. The pair that really matters is `.flask-secret` plus `users_auth.sqlite3`: the key signs the session cookies and is also the source of the key that encrypts every user's TOTP secret, so whoever has both files has everyone's second factor.

Environment variables:

| Variable | What it does |
|---|---|
| `MFE_ENV` | `local`, `cloud` or `desktop`, as above |
| `DATA_DIR` | Absolute path for all the runtime files. Required in `cloud`. |
| `MFE_SECRET_KEY` | Secret key, at least 32 characters. Required in `cloud`; elsewhere it's generated once into `.flask-secret`. |
| `MFE_HTTPS` | `1` marks the session cookie as `Secure`. Always on in `cloud`. |
| `RENDER` | When it's `true` and `MFE_ENV` isn't set, the environment defaults to `cloud`. |

And three constants worth knowing about:

| Constant | Value | Used for |
|---|---|---|
| `HISTORY_START` | `"2015-01-01"` | default start date for downloads |
| `TRADING_DAYS` | `252` | annualisation |
| `RISK_FREE_RATE` | `0.02` | Sharpe and Sortino ratios, as an effective annual rate |

## 4. The market catalogue

Every market and ticker is declared in the `MARKETS` dictionary in `config.py`, through the `market()` helper: **?

```python
"EQ_IT": market("Borsa Italiana", "equity", "EUR", "Europe", city="Milan",
    latitude=45.4642, longitude=9.1900,
    instruments={"ENEL.MI": "Enel", "ENI.MI": "Eni", ...},
    benchmark="FTSEMIB.MI"),
```

Each financial instruments has a market code (as key of the dict), a ticker name, an asset class (`equity`, `fixed_income`, `derivative`, `commodity` or `fx`), a currency, a region, a city and coordinates for the globe, a `kind`, and its instruments as `ticker: name`. A market can also have a benchmark; right now only Borsa Italiana (`FTSEMIB.MI`) and Deutsche Börse (`^STOXX50E`).

`kind` is:
- `exchange` for real equity, derivatives and commodities;
- `category` for groupings like "Corporate Bonds (ETF proxy). Even though ETFs are traded on exchange markets, we flag them as a category rather than quoted instruments, treating them as a proxy for official rates (such as those on the FRED website);
- `otc` for the FX pairs.
 Coordinates (latitudine, longitudine) reference to market and exchange location if it exist. For `category` and `otc` we set a reference location instead (e.g. London for the major FX pairs, Washington for Treasuries and so on). Coordinates are only there so they get a marker on the globe.

Two rules are checked as soon as `config.py` is imported, so a mistake stops everything immediately instead of quietly corrupting the database:
- a ticker can appear in only one market, because it's the primary key of the `instruments` table;

### Instrument types

The asset class decides where a market appear in the navigation. The instrument type decides what its price actually is.

`PRICE_KINDS` maps each asset type to what its quote represents (`PRICE`, `INDEX_LEVEL`, `FUTURES_PRICE`, `FX_RATE` and so on). It's saved in `instruments.price_kind` and shown as "Quote type" in the indicators tab. `INSTRUMENT_DETAILS` holds optional reference data; at the moment that's the base and quote currency of each FX pair.

The current catalogue uses six types:

| Type                | Examples                          | Tickers |
| ------------------- | --------------------------------- | ------- |
| `STOCK`             | `ENEL.MI`, `AAPL`, `7203.T`       | 62      |
| `EQUITY_ETF`        | `SPY`, `IWM`                      | 5       |
| `BOND_ETF`          | `IEF`, `LQD`, `IEGA.AS`           | 10      |
| `INDEX`             | `FTSEMIB.MI`, `^STOXX50E`, `^VIX` | 3       |
| `FUTURE_CONTINUOUS` | `ES=F`, `CL=F`, `GC=F`            | 25      |
| `FX_SPOT`           | `EURUSD=X`, `USDJPY=X`            | 17      |

The code also knows `BOND`, `BOND_YIELD`, `FUTURE`, `COMMODITY_SPOT`, `FX_FORWARD` and `OPTION`, ready for a provider that can supply them.

The type decides:
- which closing price is used: adjusted close only for the types that pay distributions (`DISTRIBUTION_TYPES`: stocks, equity ETFs and bond ETFs), plain close for everything else;
- whether volume is kept (never for FX, indices);
- which snapshot fields, `snapshot_fields()`, are stored and shown, e.g. `"market_cap", "pe_ratio", "eps", "pb_ratio", "dividend_yield", "forward_pe", "shares_outstanding", "dividend_rate", "beta"`.
- how returns and risk are computed ([[#9 analytics|section 9]]);
- which tabs the dashboard offers ([[#8. The dashboard|section 8]]).

The full list of markets and tickers is in [[#Appendix A. Market catalogue|Appendix A. Market catalogue]].

## 5. Data providers

`providers/base.py` defines the interface every source implements:

```python
class DataProvider(ABC):
    name: str

    def get_prices(self, ticker, start, end) -> pd.DataFrame | None: ...
    def get_dividends(self, ticker, start, end) -> pd.DataFrame: ...
    def get_fundamentals(self, ticker) -> dict: ...
    def get_instrument_details(self, ticker) -> dict: ...   # optional, returns {} by default
```

The conventions matter more than the signatures:

- Dates are ISO strings. `start` is included and `end` is excluded (`validate_dates`).
- `get_prices` returns a frame indexed by date with `open`, `high`, `low`, `close`, `adj_close` and `volume`. `None` means the download failed, an empty frame means there was nothing in that window; the data manager treats both as "no prices".
- `get_dividends` returns `date` and `amount` columns and `get_fundamentals` a flat dict using the internal field names. Both return something empty rather than raising when there's nothing to give.
- Missing stays missing. A provider never fills a gap with a made-up number, never writes today's quote into a historical row and never invents an expiry or a strike.
- Providers don't touch the database.

There's also `health_check()`, which downloads AAPL for January 2024 as a smoke test (nothing calls it automatically).

### Yahoo Finance

`providers/yahoo_provider.py` talks to Yahoo's JSON endpoints directly with `requests`; it doesn't use `yfinance`.

- **Prices and dividends** come from `https://query1.finance.yahoo.com/v8/finance/chart/{ticker}`, with a daily interval and `events=div,splits`. The query window is padded by a day on each side, timestamps are converted to the exchange's own time zone (`exchangeTimezoneName` in the response) so that each bar lands on the right calendar date, and the result is trimmed back to `[start, end)`.
	- `adj_close` is Yahoo's adjusted close, falling back to `close` where it's missing. Rows without a close are dropped, and if a date shows up twice the last one is chosen.
	- Dividends are read from the same chart response. The provider keeps the last payload, so the data manager's call to `get_dividends` right after `get_prices` doesn't hit Yahoo a second time. Payments on the same day are added up, because the table key is ticker plus date.
- **Fundamentals** come from `https://query1.finance.yahoo.com/v7/finance/quote`: market cap, trailing and forward P/E, EPS, price to book, dividend yield and rate, shares outstanding, beta, total assets, bid and ask, open interest, implied volatility, last price and the 52-week range. Only the fields Yahoo actually returns are kept.
- Each chart request is tried up to three times, two seconds apart, with a 30-second timeout and a browser-like `User-Agent`. Failures are printed and the method returns `None`; nothing is raised.
- `get_instrument_details` returns the currency and the exchange name from the chart metadata.

### Mock provider

`providers/mock_provider.py` generates data for demos and for the fallback. Prices follow a geometric Brownian motion with 25% annual volatility and a 5% drift, seed 42 by default.  Open price is a small random perturbation of close, and high and low are pushed outside open and close, so the OHLC bars are always consistent. Volume is a random integer between 100,000 and 5,000,000. Dividends: 0.35 per share at the end of every June and December, for stocks and ETFs only. Fundamentals: plausible random market cap, P/E, EPS, price to book and dividend yield, for stocks only. Funds, futures and currencies don't get fake equity ratios.

## 6. The data manager

`database/data_manager.py` should be run on command-line as `python -m database.data_manager` (the options are listed in the README). Every run starts by creating any missing tables and upserting the whole catalogue from `config.py`. Then, unless `--catalog-only` is given, it works through the selected markets one ticker at a time, benchmark included:

1. With `--new-only`, tickers that already have prices are skipped.
2. If a ticker already has prices from a different provider, or of unknown origin, it's skipped with a message: one table can't hold two versions of the same ticker and date.
3. The provider is asked for prices. If nothing valid comes back, the ticker is marked `FAILED` in `metadata` and, when the provider is Yahoo, retried with `MockProvider` into the mock database.
4. Prices are upserted (key: ticker plus date), followed by reference details, dividends (distribution types only) and the fundamentals snapshot.
5. The ticker is marked `OK` with the number of rows saved, and the transaction is committed. If something fails halfway through, only that ticker is rolled back and marked `FAILED`; everything before it stays.
6. On Yahoo runs, the script waits one second before moving to the next ticker.

Two control-systems keep real and synthetic data apart. Mock data can't be written to `market_data.db` and Yahoo data can't be written to `market_data_mock.db`. And before any download, `_check_database_source` refuses to go on if the target database already holds data from the opposite kind of source, or rows that have no `metadata` entry at all.

Two things worth knowing:
- Removing a ticker from `config.py` doesn't remove it from an existing database, and since the dashboard reads the instrument list from the database, it keeps showing up until you delete it by hand or rebuild the file.
- The end date is exclusive. It defaults to tomorrow, so today's bar is included when Yahoo already has it.

## 7. Database schema

### Market data

`market_data.db` and `market_data_mock.db` share the same schema, defined in `database/connection.py`:

| Table | Primary key | What's in it |
|---|---|---|
| `markets` | `market_code` | label, asset class, currency, region, city, latitude, longitude, kind |
| `instruments` | `ticker` | name, `market_code` (foreign key), `is_benchmark`, `instrument_type`, `price_kind`, currency, base and quote currency, exchange, ISIN, and contract fields (underlying, expiry, strike, option type, contract size, coupon) |
| `prices` | `ticker`, `date` | open, high, low, close (required), adj_close, volume, plus optional open interest, settlement, implied volatility, bid, ask and yield to maturity |
| `dividends` | `ticker`, `date` | amount (zero or more) |
| `fundamentals` | `ticker` | latest snapshot: market cap, P/E, EPS, P/B, dividend yield and rate, forward P/E, shares outstanding, beta, total assets, expense ratio, duration, yield to maturity, bid and ask, open interest, implied volatility, last price, 52-week high and low, `snapshot_at` |
| `metadata` | `ticker` | provider, last update, status (`OK` or `FAILED`), rows loaded, error message |

Dates are stored as `YYYY-MM-DD` text, and foreign keys are switched on for every connection. There are indexes on `instruments(instrument_type)`, `instruments(market_code)`, `prices(date)` and `markets(asset_class, region)`.

Schema changes are additive: `create_database_tables` adds any missing column with `ALTER TABLE`, so a database built by an older version of the code keeps working. On the reading side, `repository.py` also translates a few Italian labels that older databases may still contain (`Europa` becomes `Europe`, and so on).

### Users and watchlist

| File | Table | What's in it |
|---|---|---|
| `users_auth.sqlite3` | `users` | username (unique, case-insensitive), Argon2 hash, encrypted TOTP secret, active flag, last OTP time step used, failure counters, lock expiry times |
| | `sessions` | SHA-256 of the session token, user, created, last seen, expiry |
| | `rate_limits` | hashed client key, window start, failures, blocked until |
| `watchlist.sqlite3` | `watchlist` | owner, ticker, time added (key: owner plus ticker) |

## 8. The dashboard

### Start-up

Importing `main.py` does the following, in this order:

1. creates the watchlist table if it isn't there yet;
2. imports `authentication`, if the package exists ([[#10. Authentication|Authentication]]);
3. stops with a message if `market_data.db` doesn't contain all six tables;
4. reads the market list and a ticker-to-market index for the watchlist;
5. forces React 18 (dash-mantine-components 2 needs it, and it has to happen before `Dash()` is created), builds the app on a Flask server whose instance folder is the data directory, attaches authentication and sets the HTML template from `style.py`;
6. reads the time of the last successful download, for the header.

### Page structure and state

The page has a header (logo, title, data freshness, *My Watchlist*, *Sign out*), a sidebar with the asset classes or the watchlist, and a main area with the breadcrumb, the market explorer (region and market menus plus the globe) and the market page.

Navigation state lives in a handful of `dcc.Store` components:

| Store | Holds |
|---|---|
| `selected-market` | code of the market on screen; empty means "show the explorer" |
| `breadcrumb-action` | which breadcrumb level was clicked |
| `watchlist-data` | the user's starred tickers |
| `view-mode` | `dashboard` or `watchlist`, i.e. which sidebar is showing |
| `nav-request` | market and ticker requested from the watchlist |

The callback chain, roughly:

```text
asset-class -> update_regions -> region-dropdown
            -> update_market_options, draw_map
market menu, globe click, watchlist, breadcrumb -> select_market -> selected-market
selected-market -> render_market_page -> instrument, period, data source, frequency, tabs
instrument -> update_analysis_tabs
tabs, instrument, period, frequency, data source -> render_tab -> tab content
```

When a market is open, the explorer is hidden with `display: none` instead of being removed from the layout, because callbacks need their inputs to exist. The watchlist sidebar keeps hidden copies of `asset-class` and `back-to-globe` for the same reason. If you restructure the layout, keep this in mind, or some callbacks will just stop firing without an error.

### Analysis tabs

Which tabs you get depends on the market's asset class and on the type of the selected instrument (`analysis_tabs`):

| Asset class | Tabs |
|---|---|
| Equity | Historical Prices, Returns & Performance, Dividend Analysis (stocks) or Fund Distributions (ETFs), Financial Indicators, Risk & Benchmark. An index gets Index Performance, Index Indicators and Risk & Volatility instead, and no dividends. |
| Fixed income | Bond & ETF Prices, Price Performance, Fund Distributions, Bond & Fund Indicators, Fixed Income Risk |
| Commodities | Futures Prices, Price Dynamics, Term Structure & Roll Yield, Commodity Indicators, Risk & Volatility |
| Derivatives | Contract Prices, Contract Price Dynamics, Contract Indicators, Risk & Volatility |
| FX | Exchange Rates, FX Movements, FX Indicators, FX Risk & Volatility |

Every market also has Market Statistics & Correlations. When you switch instrument, the current tab stays selected if it still applies; otherwise you're sent back to the price tab.

What each tab draws (all in `build_tab_content`):
- **Prices**: the close (adjusted where applicable) with a range slider; the same series rebased to 100, for return-type series only; OHLC candlesticks, unadjusted; volume, as bars or, past 500 points, as an area, because thousands of bars just merge into a solid block. Generic futures get a note on what the series can't tell you.
- **Returns**: the changes as bars (in %, bps or price units depending on the mode) and a 60-bin histogram.
- **Dividends**: the individual payments, totals per year and a summary with the latest dividend yield. That yield is the current snapshot, not a historical figure for the chosen period, and the page says so.
- **Indicators**: reference data from `instruments` and the latest snapshot, with the time it was taken.
- **Risk**: metric tiles, drawdown (investment types only) and a 60-observation rolling volatility.
- **Term structure**: an explanation only. A curve needs prices for individual contracts with known expiries, and `=F` series don't have them.
- **Market statistics**: aggregate tiles, every eligible instrument rebased to 100, a cross-sectional table and a correlation heatmap. Benchmarks are left out of this tab.

### Data source

On the dashboard, *Data source* menu offers *Auto*, *Real data only* and *Simulated data only*. In Auto, an instrument uses Yahoo data if `market_data.db` has at least one price for it, otherwise the mock database (`repository.source_for_ticker`). The market statistics tab always uses real data in Auto mode, so real and simulated series never end up on the same chart. Whenever simulated data is on screen the tab opens with a warning banner; real data gets no banner.

### Period and frequency

The period picker defaults to 1 January 2020 through today. Frequency (daily, weekly, monthly, annual) applies to the prices and returns tabs. OHLC bars are aggregated with the first open, the highest high, the lowest low, the last close and the summed volume (left empty rather than zero when there's no volume at all), and returns are computed on the resampled closes. The risk tab and the market statistics always work on daily data, since annualisation assumes 252 observations a year.

Weekly, monthly and annual use the pandas aliases `W`, `ME` and `YE`. The last two only exist from pandas 2.2 onwards, so with an older pandas those two views fail.

### Excel export

Every chart has an *Export* button, and the toolbar has *Export all*. Both go through `collect_tab_data`, which rebuilds the datasets of the current tab with the same filters and writes one sheet per dataset with openpyxl. File names look like `ENELMI_Price history.xlsx` for a single chart and `all_metrics_daily.xlsx` for a whole tab, and sheet names are cut to Excel's 31-character limit. The histogram is exported as bin edges and counts, because that's what the chart shows.

### Dashboard style

Everything related to ux style lives in `style.py`: the palette (the navy and blues of the MFE logo), fonts, `style_figure` for charts, `style_map` for the globe (an orthographic projection), extra CSS for Dash internals and the page template. Two things are loaded from the internet when the page opens: the IBM Plex fonts from Google Fonts (see `INDEX_TEMPLATE`) and the world map shapes, which Plotly fetches from `cdn.plot.ly`. Offline, the fonts fall back to system ones and the globe doesn't draw.

## 9. Analytics

All the maths is in `analytics/metrics.py`. The functions take pandas Series or DataFrames, return numbers or pandas objects,.

### Returns

Before computing anything, `analysis_mode` decides what a "**price** return" means for the instrument:

| Instrument type | Mode | Change |
|---|---|---|
| `STOCK`, `EQUITY_ETF`, `BOND_ETF` | `log` | $\ln(P_t / P_{t-1})$ |
| futures, FX, indices, bonds, spot commodities, options | `simple` | $P_t / P_{t-1} - 1$ |
| the same, if any quote in the window is zero or negative | `difference` | $P_t - P_{t-1}$ |
| `BOND_YIELD` | `bps` | $100\,(y_t - y_{t-1})$, with yields in percentage points |
| anything unrecognised | `difference` | $P_t - P_{t-1}$ |
The price used is the adjusted close for distribution types (falling back to the close) and the plain close for everything else.

### Instrument metrics

For stocks and ETFs, `summary()` returns the following. $R_t$ is the simple daily return and $R_{b,t}$ the benchmark's.

| Metric                      | How it's computed                                                                                     |
| --------------------------- | ----------------------------------------------------------------------------------------------------- |
| Overall price-series return | $P_T / P_0 - 1$                                                                                       |
| Annualised return (log)     | mean daily log return × 252                                                                           |
| Annualised volatility       | standard deviation of daily log returns (ddof = 1) × $\sqrt{252}$                                     |
| Sharpe ratio                | $252\,\bar{e} \,/\, (\sqrt{252}\, s_e)$, where $e_t = R_t - r_f^{d}$ and $r_f^{d} = 1.02^{1/252} - 1$ |
| Sortino ratio               | $252\,\bar{e} \,/\, \sqrt{252 \cdot \tfrac{1}{N}\sum_t \min(e_t, 0)^2}$                               |
| Max drawdown                | $\min_t \left( P_t / \max_{s \le t} P_s - 1 \right)$                                                  |
| Historical VaR 95% (1 day)  | 5th percentile of daily simple returns, signed (negative means a loss)                                |
| Expected shortfall 95%      | mean of the daily simple returns at or below that percentile                                          |
| Beta vs benchmark           | $\mathrm{cov}(R, R_b) / \mathrm{var}(R_b)$, on the dates both series have                             |
| Tracking error              | standard deviation of $R_t - R_{b,t}$ × $\sqrt{252}$                                                  |
| Observations                | number of daily changes                                                                               |

The rolling volatility, shown for every instrument, is the standard deviation of daily changes over a 60-observation window, times $\sqrt{252}$.

For quotes (futures, FX, indices) the risk tab shows, in the unit of the change (%, bps or price units): mean and standard deviation of daily changes, annualized volatility, the smallest and largest daily change, the 5th percentile, the number of observations and, for percentage-based series, the total change over the period. `futures_term_structure` and `curve_regime` (contango or backwardation from the first two maturities) are already written, but nothing calls them yet: they need prices for individual contracts with known expiries, and Yahoo's `=F` series are generic continuous contracts. Rather than infer a curve or a roll yield from data that can't support one, the Term Structure tab explains what's missing.

### Market statistics

- `market_statistics` builds one row per instrument: mean, median, standard deviation, minimum and maximum daily change, plus annualized mean and volatility for the percentage-based modes, and Sharpe, max drawdown and VaR for investment types.
- `market_aggregates` averages across instruments only within the same unit: log returns with log returns, simple quote changes with simple quote changes.
- `correlation_matrix` computes each instrument's own changes first, so a day missing for one instrument doesn't distort the others, then takes pairwise correlations with at least two overlapping observations.
- The comparison chart rebases each eligible series to 100 at its own first observation in the period. An instrument that starts trading later also starts from 100 later.

## 10. Authentication

The `authentication/` package is a Flask blueprint mounted under `/auth` on the server Dash has already created. `main.py` calls `protect_dash(app)` right after building the app; the package never creates a Dash instance of its own.

### The flow

1. `/auth/` is a welcome page with *Sign in* and *Sign up*.
2. **Sign up**: a username of 3 to 32 characters (letters, digits, `.`, `_` and `-`) and a password of 12 to 128.
3. **Set up OTP**: a QR code (an `otpauth://` URI with the issuer "MFE Financial Platform") plus the same key as text, for manual entry. A valid code activates the account and signs you in. You have 15 minutes; after that the unfinished account is cleared out the next time anyone signs up, and the username becomes free again.
4. **Sign in**: the password alone opens nothing. It only starts a 5-minute window to enter the code.
5. **OTP**: a valid code creates a session. Six wrong codes in that window send you back to the sign-in page.
6. **Sign out**: `/auth/logout` asks for confirmation and revokes the session.

### Security details

| Area                | How it's done                                                                                                                                                                                                                                                                                |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Passwords           | Argon2id via `argon2-cffi`, parameters setting: time cost 3, 64 MiB of memory, parallelism 2, 16-byte salt, 32-byte hash. Hashes are upgraded at login if the parameters change. Unknown usernames are checked against a dummy hash, so response times don't give away which accounts exist. |
| TOTP                | RFC 6238 with HMAC-SHA1, 6 digits, 30-second steps and one step of tolerance either side, written with the standard library in `otp_manager.py`. A code is accepted only if its time step is later than the last one used, so a code can't be replayed.                                      |
| TOTP secrets        | 160 random bits per user, stored encrypted with Fernet. The Fernet key is derived from the app secret (SHA-256 with a fixed prefix), separately from cookie signing.                                                                                                                         |
| Sessions            | A random 64-character token in a signed cookie (`mfe_session`); the server only stores its SHA-256. Sessions expire after 30 minutes idle or 8 hours in total, and are revoked on sign-out.                                                                                                  |
| Account lock        | 6 wrong passwords, or 6 wrong codes, lock that factor for 15 minutes.                                                                                                                                                                                                                        |
| Rate limits per IP  | Sign-in: 12 failures within 15 minutes block that IP for 15 minutes. OTP: the same, after 8 failures. Sign-up: at most 10 new accounts per IP per hour. Keys are hashed with the server secret before they're stored.                                                                        |
| CSRF                | A random token kept in the session and checked on every form POST.                                                                                                                                                                                                                           |
| Cookies and headers | `HttpOnly`, `SameSite=Lax`, and `Secure` when HTTPS is on. Every response carries `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer`. Request bodies are capped at 32 KB.                                              |

### Running without authentication

In order to give scalability to our project, authentication is optional. If the `authentication` package isn't there at all, `main.py` serves a public dashboard, and everybody shares one watchlist. Any other import problem, such as a half-copied package or a missing dependency, stops the app. In cloud mode, a missing package stops the app as well.

## 11. Watchlist

`watchlist.py` keeps the starred instruments in their own file, `watchlist.sqlite3`, away from the market data, so rebuilding the price database doesn't touch anybody's list. The owner is the signed-in username, looked up through the auth service the blueprint registers. Without authentication everything goes under a shared `local` owner, and if anything goes wrong while working out the user, it falls back to `local` rather than breaking the page.

In the interface, the star sits in the instrument toolbar, starred instruments get a ★ in the instrument menu, and *My Watchlist* swaps the sidebar for a searchable list. Clicking an entry opens its market with that instrument already selected.

## 12. Deployment notes

**Local.** `python main.py` starts local server on `127.0.0.1:8080` with debug off. It's bound to localhost on purpose and isn't meant to be exposed to a network.

**Cloud.** The code is prepared for a Render deployment. In cloud mode:
- set `MFE_ENV=cloud`, or rely on `RENDER=true`, which Render sets on its services;
- point `DATA_DIR` to a persistent disk (absolute path), or the app won't start;
- set `MFE_SECRET_KEY` to at least 32 random characters;
- serve it over HTTPS, since the session cookie is marked `Secure`;
- build the market database inside `DATA_DIR` before starting the app, by running the data manager with the same environment variables;
- keep the authentication package: the app won't start without it.

**Desktop.** `config.py` already handles frozen builds (`sys.frozen` and `sys._MEIPASS`, as set by PyInstaller): resources are read from the bundle and data goes to the per-user folder listed in [[#3. Configuration and environments|Configuration and environments]]. There's no build script for it in this repository.

## 13. Extending the platform

### Adding a ticker
1. Check the symbol on Yahoo Finance first. The suffix matters (`.MI`, `.L`, `.T`, `=F`, `=X`, `^`).
2. Add it to the `instruments` of the right market in `MARKETS`.
3. Add its type to `INSTRUMENT_TYPES`; `config.py` won't import without it.
4. For an FX pair, add its base and quote currency to `INSTRUMENT_DETAILS`.
5. Run `python -m database.data_manager --new-only` (or `--market CODE`) and restart `main.py`.

### Adding a market
Same steps, with a new `market(...)` entry. Give it a unique code and one of the five asset classes. The region becomes an option in the region filter, so reuse an existing name (`North America`, `Europe`, `Asia`, `Oceania`, `Global`) unless you really want a new one. Without coordinates (lat and long.) the market gets no marker on the globe, but it's still reachable from the menu.
### Adding a data provider
Subclass `DataProvider`, implement the three required methods (plus `get_instrument_details` if the source has reference data), return the formats described in [[#5. Data providers|Data providers]], and pass an instance to `database.data_manager.run(provider=...)`. A few things to know before you start:
- the command line only knows Yahoo and mock, so either add an option to `main()` in `data_manager.py` or call `run()` from Python;
- the automatic mock fallback only applies to the Yahoo provider;
- any provider not named `mock` writes to `market_data.db`, which the dashboard presents as real data. Tickers that already have Yahoo history get skipped, because the data manager won't mix providers for the same ticker, so use a separate database or start from an empty one;
- the dashboard's data source menu only knows `yahoo` and `mock` (`repository._database_path`).

## 14. Limitations
- Yahoo does not offer an official, public API. Our library scrapes their website, using the web addresses (endpoints) that Yahoo currently uses. The code includes a retry logic to handle temporary issues: if the internet connection drops for a second or the server is overloaded, the program tries downloading the data again. However, it cannot do anything if Yahoo decides to change its website or data structure.
- The fundamentals snapshot relies on a specific internal Yahoo endpoint. Because Yahoo does not guarantee this service, requests may occasionally fail or return an empty response, leaving the program without the requested data.
- Futures are generic continuous series, bonds are ETF proxies, and Eurex and the LME have no instruments.
- One flat 2% risk-free rate is used. It's a simplification for risk-free rate.
- Daily data only, no intraday.
- The market list and the "last update" label are read at start-up, so a restart is needed after an update.
## Appendix A. Market catalogue

The platform covers markets for every asset class.
Markets with no instruments are placeholders: they need a data source that actually covers them.
If you change `MARKETS` in `config.py`, create a different data catalogue.
At 28 November 2026 we selected 29 markets, 120 instruments and 2 benchmark indices.

### Equity

| Code | Market | Region | Currency | Instruments |
|---|---|---|---|---|
| `EQ_US_NYSE` | NYSE | North America | USD | `JPM` JPMorgan Chase, `KO` Coca-Cola, `WMT` Walmart, `XOM` Exxon Mobil, `JNJ` Johnson & Johnson, `PG` Procter & Gamble |
| `EQ_US_AMERICAN` | NYSE American | North America | USD | `BTG` B2Gold, `UAVS` AgEagle Aerial Systems |
| `EQ_US_ARCA` | NYSE Arca | North America | USD | `SPY` SPDR S&P 500 ETF Trust (ETF), `IVV` iShares Core S&P 500 ETF (ETF), `VTI` Vanguard Total Stock Market ETF (ETF), `IWM` iShares Russell 2000 ETF (ETF) |
| `EQ_US_NASDAQ` | NASDAQ | North America | USD | `AAPL` Apple, `MSFT` Microsoft, `NVDA` NVIDIA, `GOOGL` Alphabet, `AMZN` Amazon, `META` Meta Platforms, `TSLA` Tesla |
| `EQ_US_BZX` | Cboe BZX Exchange | North America | USD | `ONEH` TrueShares Equity Hedge ETF (ETF) |
| `EQ_EURONEXT` | Euronext | Europe | EUR | `AIR.PA` Airbus, `SAN.PA` Sanofi, `MC.PA` LVMH, `TTE.PA` TotalEnergies, `ASML.AS` ASML Holding, `OR.PA` L'Oreal |
| `EQ_LSE` | London Stock Exchange | Europe | GBP | `VOD.L` Vodafone, `AZN.L` AstraZeneca, `HSBA.L` HSBC Holdings, `BP.L` BP, `ULVR.L` Unilever, `SHEL.L` Shell |
| `EQ_EU` | Deutsche Börse | Europe | EUR | `BAS.DE` BASF, `VOW3.DE` Volkswagen, `SAP.DE` SAP, `SIE.DE` Siemens, `ALV.DE` Allianz, `DTE.DE` Deutsche Telekom, benchmark `^STOXX50E` EURO STOXX 50 |
| `EQ_IT` | Borsa Italiana | Europe | EUR | `ENEL.MI` Enel, `ENI.MI` Eni, `ISP.MI` Intesa Sanpaolo, `STLAM.MI` Stellantis, `G.MI` Generali, `UCG.MI` UniCredit, `RACE.MI` Ferrari, `MONC.MI` Moncler, `PST.MI` Poste Italiane, benchmark `FTSEMIB.MI` FTSE MIB |
| `EQ_TOKYO` | Tokyo Stock Exchange | Asia | JPY | `7203.T` Toyota Motor, `6758.T` Sony Group, `9984.T` SoftBank Group, `8306.T` Mitsubishi UFJ Financial Group, `6861.T` Keyence |
| `EQ_HONGKONG` | Hong Kong Stock Exchange | Asia | HKD | `0700.HK` Tencent, `0005.HK` HSBC Holdings, `9988.HK` Alibaba Group, `1299.HK` AIA Group |
| `EQ_SHANGHAI` | Shanghai Stock Exchange | Asia | CNY | `600519.SS` Kweichow Moutai, `601398.SS` ICBC, `600036.SS` China Merchants Bank |
| `EQ_TSX` | Toronto Stock Exchange | North America | CAD | `RY.TO` Royal Bank of Canada, `TD.TO` Toronto-Dominion Bank, `ENB.TO` Enbridge, `CNR.TO` Canadian National Railway |
| `EQ_ASX` | Australian Securities Exchange | Oceania | AUD | `BHP.AX` BHP Group, `CBA.AX` Commonwealth Bank of Australia, `CSL.AX` CSL, `WES.AX` Wesfarmers |

### Fixed Income

| Code | Market | Region | Currency | Instruments |
|---|---|---|---|---|
| `FI_TREASURY` | US Treasury Market (ETF proxy) | North America | USD | `IEF` iShares 7-10 Year Treasury Bond ETF (proxy), `TLT` iShares 20+ Year Treasury Bond ETF (proxy), `SHY` iShares 1-3 Year Treasury Bond ETF (proxy), `TIP` iShares TIPS Bond ETF (proxy) |
| `FI_EU_GOV` | European Government Bonds (ETF proxy) | Europe | EUR | `IEGA.AS` iShares Core Euro Government Bond UCITS ETF (proxy), `IEAC.AS` iShares Core Euro Corporate Bond UCITS ETF (proxy) |
| `FI_CORPORATE` | Corporate Bonds (ETF proxy) | Global | USD | `LQD` iShares USD Investment Grade Corporate Bond ETF (proxy), `HYG` iShares USD High Yield Corporate Bond ETF (proxy), `AGG` iShares Core US Aggregate Bond ETF (proxy), `EMB` iShares JP Morgan USD Emerging Markets Bond ETF (proxy) |

### Derivatives

| Code               | Market                | Region        | Currency | Instruments                                                                                                                                |
| ------------------ | --------------------- | ------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `DER_CME`          | CME                   | North America | USD      | `ES=F` E-mini S&P 500 Futures, `NQ=F` E-mini Nasdaq-100 Futures, `RTY=F` E-mini Russell 2000 Futures, `6E=F` Euro FX Futures               |
| `DER_CBOT`         | CBOT                  | North America | USD      | `ZN=F` 10-Year Treasury Note Futures, `ZB=F` 30-Year Treasury Bond Futures, `ZF=F` 5-Year Treasury Note Futures, `YM=F` E-mini Dow Futures |
| `DER_EUREX`        | Eurex                 | Europe        | EUR      | none yet                                                                                                                                   |
| `DER_CBOE_OPTIONS` | Cboe Options Exchange | North America | USD      | `^VIX` Cboe Volatility Index                                                                                                               |

### Commodities

| Code         | Market                           | Region        | Currency | Instruments                                                                                                                                        |
| ------------ | -------------------------------- | ------------- | -------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `COMM`       | NYMEX                            | North America | USD      | `CL=F` WTI Crude Oil Futures, `NG=F` Natural Gas Futures, `HO=F` Heating Oil Futures, `RB=F` RBOB Gasoline Futures, `BZ=F` Brent Crude Oil Futures |
| `COMM_COMEX` | COMEX                            | North America | USD      | `GC=F` Gold Futures, `SI=F` Silver Futures, `HG=F` Copper Futures, `PL=F` Platinum Futures                                                         |
| `COMM_LME`   | LME                              | Europe        | USD      | none yet                                                                                                                                           |
| `COMM_ICE`   | ICE Futures                      | North America | USD      | `SB=F` Sugar No. 11 Futures (ICE), `CC=F` Cocoa Futures (ICE), `KC=F` Coffee C Futures (ICE), `CT=F` Cotton No. 2 Futures (ICE)                    |
| `COMM_AGRI`  | Agricultural Commodities Markets | Global        | USD      | `ZW=F` Wheat Futures (CBOT), `ZC=F` Corn Futures (CBOT), `ZS=F` Soybean Futures (CBOT), `ZL=F` Soybean Oil Futures (CBOT)                          |

### Foreign Exchange

| Code | Market | Region | Currency | Instruments |
|---|---|---|---|---|
| `FX` | Major pairs | Global | - | `EURUSD=X` EUR/USD, `GBPUSD=X` GBP/USD, `USDJPY=X` USD/JPY, `USDCHF=X` USD/CHF, `USDCAD=X` USD/CAD, `AUDUSD=X` AUD/USD, `NZDUSD=X` NZD/USD |
| `FX_MINOR` | Minor pairs | Global | - | `EURGBP=X` EUR/GBP, `EURJPY=X` EUR/JPY, `EURCHF=X` EUR/CHF, `GBPJPY=X` GBP/JPY, `AUDJPY=X` AUD/JPY |
| `FX_EM` | Emerging market currency pairs | Global | - | `USDZAR=X` USD/ZAR, `USDMXN=X` USD/MXN, `USDTRY=X` USD/TRY, `USDBRL=X` USD/BRL, `USDINR=X` USD/INR |

