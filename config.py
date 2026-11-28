"""Market catalogue and shared settings.

One ticker per instrument, bond ETFs stand in as proxies for their
market, and the =F series are generic continuous futures.
"""
import os
import sys
from pathlib import Path


# Resources are read from the source directory or the PyInstaller
# bundle.
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)).resolve()
ASSETS_DIR = BASE_DIR / "assets"
AUTH_TEMPLATES_DIR = BASE_DIR / "authentication" / "templates"
AUTH_STATIC_DIR = BASE_DIR / "authentication" / "static"

# Explicit setting takes precedence over automatic environment
# detection.
IS_FROZEN = bool(getattr(sys, "frozen", False))
_default_environment = ("desktop" if IS_FROZEN else
                        "cloud" if os.getenv("RENDER", "").lower() == "true" else "local")
APP_ENV = os.getenv("MFE_ENV", _default_environment).strip().lower()
if APP_ENV not in {"local", "cloud", "desktop"}:
    raise ValueError("MFE_ENV must be local, cloud or desktop")
if IS_FROZEN and APP_ENV == "local":
    raise ValueError("A packaged application must not write inside its bundle")


def _desktop_data_dir() -> Path:
    """Writable per-user storage, independent of the installed
    executable.
    """
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "MultiMarketPlatform"
    if sys.platform == "win32":
        return Path(os.getenv("LOCALAPPDATA") or str(
            Path.home() / "AppData" / "Local")) / "MultiMarketPlatform"
    return Path(os.getenv("XDG_DATA_HOME") or str(
        Path.home() / ".local" / "share")) / "MultiMarketPlatform"


def _data_dir() -> Path:
    """Use a configured persistent directory, never the temporary
    bundle.
    """
    configured = os.getenv("DATA_DIR")
    if configured:
        path = Path(configured).expanduser()
        if not path.is_absolute():
            raise ValueError("DATA_DIR must be an absolute path")
    elif APP_ENV == "cloud":
        raise RuntimeError("Cloud deployment requires DATA_DIR on a persistent disk")
    elif APP_ENV == "desktop":
        path = _desktop_data_dir()
    else:
        path = BASE_DIR / "database"
    path = path.resolve()
    if IS_FROZEN and (path == BASE_DIR or BASE_DIR in path.parents):
        raise ValueError("DATA_DIR must be outside the application bundle")
    return path


DATA_DIR = _data_dir()
DB_PATH = DATA_DIR / "market_data.db"
MOCK_DB_PATH = DATA_DIR / "market_data_mock.db"
AUTH_DB_PATH = DATA_DIR / "users_auth.sqlite3"
AUTH_SECRET_PATH = DATA_DIR / ".flask-secret"

# Cloud access must use HTTPS. Local and desktop use loopback HTTP by
# default.
HTTPS_ENABLED = APP_ENV == "cloud" or os.getenv("MFE_HTTPS", "0") == "1"


HISTORY_START = "2015-01-01"


ASSET_LABELS = {
    "equity": "Equity",
    "fixed_income": "Fixed Income",
    "derivative": "Derivatives",
    "commodity": "Commodities",
    "fx": "Foreign Exchange",
}


def market(name, asset_class, currency, region, *, city=None, latitude=None,
           longitude=None, kind="exchange", instruments=None, benchmark=None):
    """Standardizza i metadati di ogni mercato (nessun accesso al
    DB).
    """
    return {
        "name": name,
        "label": f"{ASSET_LABELS[asset_class]} - {name}",
        "asset_class": asset_class,
        "currency": currency,
        "region": region,
        "city": city,
        "latitude": latitude,
        "longitude": longitude,
        "kind": kind,
        "instruments": instruments or {},
        "benchmark": benchmark,
    }


MARKETS = {
    # EQUITY — United States
    "EQ_US_NYSE": market("NYSE", "equity", "USD", "North America", city="New York",
                         latitude=40.7069, longitude=-74.0113,
                         instruments={"JPM": "JPMorgan Chase", "KO": "Coca-Cola", "WMT": "Walmart",
                                      "XOM": "Exxon Mobil", "JNJ": "Johnson & Johnson", "PG": "Procter & Gamble"}),
    "EQ_US_AMERICAN": market("NYSE American", "equity", "USD", "North America", city="New York",
                             latitude=40.7074, longitude=-74.0150,
                             instruments={"BTG": "B2Gold", "UAVS": "AgEagle Aerial Systems"}),
    "EQ_US_ARCA": market("NYSE Arca", "equity", "USD", "North America", city="New York",
                         latitude=40.7033, longitude=-74.0170,
                         instruments={"SPY": "SPDR S&P 500 ETF Trust (ETF)", "IVV": "iShares Core S&P 500 ETF (ETF)",
                                      "VTI": "Vanguard Total Stock Market ETF (ETF)", "IWM": "iShares Russell 2000 ETF (ETF)"}),
    "EQ_US_NASDAQ": market("NASDAQ", "equity", "USD", "North America", city="New York",
                           latitude=40.7581, longitude=-73.9855,
                           instruments={"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA",
                                        "GOOGL": "Alphabet", "AMZN": "Amazon", "META": "Meta Platforms",
                                        "TSLA": "Tesla"}),
    "EQ_US_BZX": market("Cboe BZX Exchange", "equity", "USD", "North America", city="Chicago",
                        latitude=41.8819, longitude=-87.6278,
                        instruments={"ONEH": "TrueShares Equity Hedge ETF (ETF)"}),

    # EQUITY — Europe; preserve existing EQ_IT and EQ_EU codes and their
    # history.
    "EQ_EURONEXT": market("Euronext", "equity", "EUR", "Europe", city="Paris (representative location)",
                          latitude=48.8566, longitude=2.3522,
                          instruments={"AIR.PA": "Airbus", "SAN.PA": "Sanofi", "MC.PA": "LVMH",
                                       "TTE.PA": "TotalEnergies", "ASML.AS": "ASML Holding", "OR.PA": "L'Oreal"}),
    "EQ_LSE": market("London Stock Exchange", "equity", "GBP", "Europe", city="London",
                     latitude=51.5142, longitude=-0.0997,
                     instruments={"VOD.L": "Vodafone", "AZN.L": "AstraZeneca", "HSBA.L": "HSBC Holdings",
                                  "BP.L": "BP", "ULVR.L": "Unilever", "SHEL.L": "Shell"}),
    "EQ_EU": market("Deutsche Börse", "equity", "EUR", "Europe", city="Frankfurt",
                    latitude=50.1155, longitude=8.6842,
                    instruments={"BAS.DE": "BASF", "VOW3.DE": "Volkswagen", "SAP.DE": "SAP",
                                 "SIE.DE": "Siemens", "ALV.DE": "Allianz", "DTE.DE": "Deutsche Telekom"},
                    benchmark="^STOXX50E"),
    "EQ_IT": market("Borsa Italiana", "equity", "EUR", "Europe", city="Milan",
                    latitude=45.4642, longitude=9.1900,
                    instruments={
                        "ENEL.MI": "Enel", "ENI.MI": "Eni", "ISP.MI": "Intesa Sanpaolo",
                        "STLAM.MI": "Stellantis", "G.MI": "Generali", "UCG.MI": "UniCredit",
                        "RACE.MI": "Ferrari", "MONC.MI": "Moncler", "PST.MI": "Poste Italiane",
                    }, benchmark="FTSEMIB.MI"),

    # EQUITY — Asia
    "EQ_TOKYO": market("Tokyo Stock Exchange", "equity", "JPY", "Asia", city="Tokyo",
                       latitude=35.6812, longitude=139.7681,
                       instruments={"7203.T": "Toyota Motor", "6758.T": "Sony Group",
                                    "9984.T": "SoftBank Group", "8306.T": "Mitsubishi UFJ Financial Group",
                                    "6861.T": "Keyence"}),
    "EQ_HONGKONG": market("Hong Kong Stock Exchange", "equity", "HKD", "Asia", city="Hong Kong",
                          latitude=22.2830, longitude=114.1588,
                          instruments={"0700.HK": "Tencent", "0005.HK": "HSBC Holdings",
                                       "9988.HK": "Alibaba Group", "1299.HK": "AIA Group"}),
    "EQ_SHANGHAI": market("Shanghai Stock Exchange", "equity", "CNY", "Asia", city="Shanghai",
                          latitude=31.2304, longitude=121.4737,
                          instruments={"600519.SS": "Kweichow Moutai", "601398.SS": "ICBC",
                                       "600036.SS": "China Merchants Bank"}),

    # EQUITY — Other relevant international markets
    "EQ_TSX": market("Toronto Stock Exchange", "equity", "CAD", "North America", city="Toronto",
                     latitude=43.6487, longitude=-79.3817,
                     instruments={"RY.TO": "Royal Bank of Canada", "TD.TO": "Toronto-Dominion Bank",
                                  "ENB.TO": "Enbridge", "CNR.TO": "Canadian National Railway"}),
    "EQ_ASX": market("Australian Securities Exchange", "equity", "AUD", "Oceania", city="Sydney",
                     latitude=-33.8688, longitude=151.2093,
                     instruments={"BHP.AX": "BHP Group", "CBA.AX": "Commonwealth Bank of Australia",
                                  "CSL.AX": "CSL", "WES.AX": "Wesfarmers"}),

    # Fixed income: categories, not venues. Coordinates mark the
    # reference location of the underlying market, not an exchange
    # building. Quoted yields, not prices: four maturities of the same
    # curve.
    "FI_US_CURVE": market("US Treasury Yield Curve", "fixed_income", "USD", "North America",
                          kind="category", city="Washington D.C. (issuer location)",
                          latitude=38.8977, longitude=-77.0365, instruments={
                              "^IRX": "US Treasury 3-Month Yield",
                              "^FVX": "US Treasury 5-Year Yield",
                              "^TNX": "US Treasury 10-Year Yield",
                              "^TYX": "US Treasury 30-Year Yield",
                          }),
    # The ETFs are listed securities, so they sit where they trade.
    "FI_TREASURY": market("US Treasury Market (ETF proxy)", "fixed_income", "USD", "North America",
                          kind="category", city="New York (listing location)",
                          latitude=40.7558, longitude=-73.9790, instruments={
                              "IEF": "iShares 7-10 Year Treasury Bond ETF (proxy)",
                              "TLT": "iShares 20+ Year Treasury Bond ETF (proxy)",
                              "SHY": "iShares 1-3 Year Treasury Bond ETF (proxy)",
                              "TIP": "iShares TIPS Bond ETF (proxy)",
                          }),
    "FI_EU_GOV": market("European Government Bonds (ETF proxy)", "fixed_income", "EUR", "Europe",
                        kind="category", city="Amsterdam (listing location)",
                        latitude=52.3676, longitude=4.9041, instruments={
                            "IEGA.AS": "iShares Core Euro Government Bond UCITS ETF (proxy)",
                            "IEAC.AS": "iShares Core Euro Corporate Bond UCITS ETF (proxy)",
                        }),
    "FI_CORPORATE": market("Corporate Bonds (ETF proxy)", "fixed_income", "USD", "Global",
                           kind="category", city="New York (reference location)",
                           latitude=40.7484, longitude=-73.9857, instruments={
                               "LQD": "iShares USD Investment Grade Corporate Bond ETF (proxy)",
                               "HYG": "iShares USD High Yield Corporate Bond ETF (proxy)",
                               "AGG": "iShares Core US Aggregate Bond ETF (proxy)",
                               "EMB": "iShares JP Morgan USD Emerging Markets Bond ETF (proxy)",
                           }),

    # DERIVATIVES — venues with Yahoo futures examples.
    "DER_CME": market("CME", "derivative", "USD", "North America", city="Chicago",
                      latitude=41.8819, longitude=-87.6278,
                      instruments={"ES=F": "E-mini S&P 500 Futures", "NQ=F": "E-mini Nasdaq-100 Futures",
                                   "RTY=F": "E-mini Russell 2000 Futures", "6E=F": "Euro FX Futures"}),
    "DER_CBOT": market("CBOT", "derivative", "USD", "North America", city="Chicago",
                       latitude=41.8781, longitude=-87.6232,
                       instruments={"ZN=F": "10-Year Treasury Note Futures", "ZB=F": "30-Year Treasury Bond Futures",
                                    "ZF=F": "5-Year Treasury Note Futures", "YM=F": "E-mini Dow Futures"}),
    "DER_CBOE_OPTIONS": market("Cboe Options Exchange", "derivative", "USD", "North America", city="Chicago",
                               latitude=41.8858, longitude=-87.6320,
                               instruments={"^VIX": "Cboe Volatility Index"}),

    # COMMODITIES — existing COMM code now means NYMEX; move historical
    # gold and wheat series to COMEX and the agricultural grouping
    # below.
    "COMM": market("NYMEX", "commodity", "USD", "North America", city="New York",
                   latitude=40.7069, longitude=-74.0113,
                   instruments={"CL=F": "WTI Crude Oil Futures", "NG=F": "Natural Gas Futures",
                                "HO=F": "Heating Oil Futures", "RB=F": "RBOB Gasoline Futures",
                                "BZ=F": "Brent Crude Oil Futures"}),
    "COMM_COMEX": market("COMEX", "commodity", "USD", "North America", city="New York",
                         latitude=40.7120, longitude=-74.0060,
                         instruments={"GC=F": "Gold Futures", "SI=F": "Silver Futures",
                                      "HG=F": "Copper Futures", "PL=F": "Platinum Futures"}),
    "COMM_ICE": market("ICE Futures", "commodity", "USD", "North America", city="New York",
                       latitude=40.7055, longitude=-74.0090,
                       instruments={"SB=F": "Sugar No. 11 Futures (ICE)", "CC=F": "Cocoa Futures (ICE)",
                                    "KC=F": "Coffee C Futures (ICE)", "CT=F": "Cotton No. 2 Futures (ICE)"}),
    "COMM_AGRI": market("Agricultural Commodities Markets", "commodity", "USD", "Global",
                        kind="category", city="Kansas City (reference location)",
                        latitude=39.0997, longitude=-94.5786, instruments={
                            "ZW=F": "Wheat Futures (CBOT)", "ZC=F": "Corn Futures (CBOT)",
                            "ZS=F": "Soybean Futures (CBOT)", "ZL=F": "Soybean Oil Futures (CBOT)",
                        }),

    # FX — OTC categories without a physical venue. The coordinates mark
    # the main trading hub for each group, not an exchange.
    "FX": market("Major pairs", "fx", "-", "Global", kind="otc",
                 city="London (main trading hub)", latitude=51.5074, longitude=-0.1278,
                 instruments={
                     "EURUSD=X": "EUR/USD", "GBPUSD=X": "GBP/USD", "USDJPY=X": "USD/JPY",
                     "USDCHF=X": "USD/CHF", "USDCAD=X": "USD/CAD", "AUDUSD=X": "AUD/USD",
                     "NZDUSD=X": "NZD/USD",
                 }),
    "FX_MINOR": market("Minor pairs", "fx", "-", "Global", kind="otc",
                       city="Singapore (main trading hub)", latitude=1.3521, longitude=103.8198,
                       instruments={
                           "EURGBP=X": "EUR/GBP", "EURJPY=X": "EUR/JPY", "EURCHF=X": "EUR/CHF",
                           "GBPJPY=X": "GBP/JPY", "AUDJPY=X": "AUD/JPY",
                       }),
    "FX_EM": market("Emerging market currency pairs", "fx", "-", "Global", kind="otc",
                    city="Sao Paulo (reference location)", latitude=-23.5505, longitude=-46.6333,
                    instruments={
                        "USDZAR=X": "USD/ZAR", "USDMXN=X": "USD/MXN", "USDTRY=X": "USD/TRY",
                        "USDBRL=X": "USD/BRL", "USDINR=X": "USD/INR",
                    }),
}

# Benchmarks downloaded as well; each ticker belongs to one catalogue
# entry.
BENCHMARKS = {
    "FTSEMIB.MI": "FTSE MIB",
    "^STOXX50E": "EURO STOXX 50 (European benchmark)",
}

# Verify the PK constraint in advance instead of silently moving
# instruments.
seen = {}
for code, entry in MARKETS.items():
    for ticker in (*entry["instruments"], *((entry["benchmark"],) if entry["benchmark"] else ())):
        if ticker in seen:
            raise ValueError(f"Ticker duplicato {ticker}: {seen[ticker]} e {code}")
        seen[ticker] = code

# Explicit instrument classification: asset class and instrument type
# are separate concepts. Add an entry here whenever a ticker is added.
INSTRUMENT_TYPES = {
    'JPM': 'STOCK',
    'KO': 'STOCK',
    'WMT': 'STOCK',
    'XOM': 'STOCK',
    'JNJ': 'STOCK',
    'PG': 'STOCK',
    'BTG': 'STOCK',
    'UAVS': 'STOCK',
    'SPY': 'EQUITY_ETF',
    'IVV': 'EQUITY_ETF',
    'VTI': 'EQUITY_ETF',
    'IWM': 'EQUITY_ETF',
    'AAPL': 'STOCK',
    'MSFT': 'STOCK',
    'NVDA': 'STOCK',
    'GOOGL': 'STOCK',
    'AMZN': 'STOCK',
    'META': 'STOCK',
    'TSLA': 'STOCK',
    'ONEH': 'EQUITY_ETF',
    'AIR.PA': 'STOCK',
    'SAN.PA': 'STOCK',
    'MC.PA': 'STOCK',
    'TTE.PA': 'STOCK',
    'ASML.AS': 'STOCK',
    'OR.PA': 'STOCK',
    'VOD.L': 'STOCK',
    'AZN.L': 'STOCK',
    'HSBA.L': 'STOCK',
    'BP.L': 'STOCK',
    'ULVR.L': 'STOCK',
    'SHEL.L': 'STOCK',
    'BAS.DE': 'STOCK',
    'VOW3.DE': 'STOCK',
    'SAP.DE': 'STOCK',
    'SIE.DE': 'STOCK',
    'ALV.DE': 'STOCK',
    'DTE.DE': 'STOCK',
    '^STOXX50E': 'INDEX',
    'ENEL.MI': 'STOCK',
    'ENI.MI': 'STOCK',
    'ISP.MI': 'STOCK',
    'STLAM.MI': 'STOCK',
    'G.MI': 'STOCK',
    'UCG.MI': 'STOCK',
    'RACE.MI': 'STOCK',
    'MONC.MI': 'STOCK',
    'PST.MI': 'STOCK',
    'FTSEMIB.MI': 'INDEX',
    '7203.T': 'STOCK',
    '6758.T': 'STOCK',
    '9984.T': 'STOCK',
    '8306.T': 'STOCK',
    '6861.T': 'STOCK',
    '0700.HK': 'STOCK',
    '0005.HK': 'STOCK',
    '9988.HK': 'STOCK',
    '1299.HK': 'STOCK',
    '600519.SS': 'STOCK',
    '601398.SS': 'STOCK',
    '600036.SS': 'STOCK',
    'RY.TO': 'STOCK',
    'TD.TO': 'STOCK',
    'ENB.TO': 'STOCK',
    'CNR.TO': 'STOCK',
    'BHP.AX': 'STOCK',
    'CBA.AX': 'STOCK',
    'CSL.AX': 'STOCK',
    'WES.AX': 'STOCK',
    '^IRX': 'BOND_YIELD',
    '^FVX': 'BOND_YIELD',
    '^TNX': 'BOND_YIELD',
    '^TYX': 'BOND_YIELD',
    'IEF': 'BOND_ETF',
    'TLT': 'BOND_ETF',
    'SHY': 'BOND_ETF',
    'TIP': 'BOND_ETF',
    'IEGA.AS': 'BOND_ETF',
    'IEAC.AS': 'BOND_ETF',
    'LQD': 'BOND_ETF',
    'HYG': 'BOND_ETF',
    'AGG': 'BOND_ETF',
    'EMB': 'BOND_ETF',
    'ES=F': 'FUTURE_CONTINUOUS',
    'NQ=F': 'FUTURE_CONTINUOUS',
    'RTY=F': 'FUTURE_CONTINUOUS',
    '6E=F': 'FUTURE_CONTINUOUS',
    'ZN=F': 'FUTURE_CONTINUOUS',
    'ZB=F': 'FUTURE_CONTINUOUS',
    'ZF=F': 'FUTURE_CONTINUOUS',
    'YM=F': 'FUTURE_CONTINUOUS',
    '^VIX': 'INDEX',
    'CL=F': 'FUTURE_CONTINUOUS',
    'NG=F': 'FUTURE_CONTINUOUS',
    'HO=F': 'FUTURE_CONTINUOUS',
    'RB=F': 'FUTURE_CONTINUOUS',
    'BZ=F': 'FUTURE_CONTINUOUS',
    'GC=F': 'FUTURE_CONTINUOUS',
    'SI=F': 'FUTURE_CONTINUOUS',
    'HG=F': 'FUTURE_CONTINUOUS',
    'PL=F': 'FUTURE_CONTINUOUS',
    'SB=F': 'FUTURE_CONTINUOUS',
    'CC=F': 'FUTURE_CONTINUOUS',
    'KC=F': 'FUTURE_CONTINUOUS',
    'CT=F': 'FUTURE_CONTINUOUS',
    'ZW=F': 'FUTURE_CONTINUOUS',
    'ZC=F': 'FUTURE_CONTINUOUS',
    'ZS=F': 'FUTURE_CONTINUOUS',
    'ZL=F': 'FUTURE_CONTINUOUS',
    'EURUSD=X': 'FX_SPOT',
    'GBPUSD=X': 'FX_SPOT',
    'USDJPY=X': 'FX_SPOT',
    'USDCHF=X': 'FX_SPOT',
    'USDCAD=X': 'FX_SPOT',
    'AUDUSD=X': 'FX_SPOT',
    'NZDUSD=X': 'FX_SPOT',
    'EURGBP=X': 'FX_SPOT',
    'EURJPY=X': 'FX_SPOT',
    'EURCHF=X': 'FX_SPOT',
    'GBPJPY=X': 'FX_SPOT',
    'AUDJPY=X': 'FX_SPOT',
    'USDZAR=X': 'FX_SPOT',
    'USDMXN=X': 'FX_SPOT',
    'USDTRY=X': 'FX_SPOT',
    'USDBRL=X': 'FX_SPOT',
    'USDINR=X': 'FX_SPOT',
}

# Constant-maturity yield indices never expire, so expiry_date does not
# apply to them. The maturity is catalogue metadata: it orders the x
# axis of the yield curve and is not something the provider returns.
YIELD_MATURITIES = {"^IRX": 0.25, "^FVX": 5.0, "^TNX": 10.0, "^TYX": 30.0}

# Optional contract/reference attributes. Generic Yahoo futures (=F) do
# not represent a fixed expiration date: never assign one to them.
INSTRUMENT_DETAILS = {
    'EURUSD=X': {"base_currency": 'EUR', "quote_currency": 'USD'},
    'GBPUSD=X': {"base_currency": 'GBP', "quote_currency": 'USD'},
    'USDJPY=X': {"base_currency": 'USD', "quote_currency": 'JPY'},
    'USDCHF=X': {"base_currency": 'USD', "quote_currency": 'CHF'},
    'USDCAD=X': {"base_currency": 'USD', "quote_currency": 'CAD'},
    'AUDUSD=X': {"base_currency": 'AUD', "quote_currency": 'USD'},
    'NZDUSD=X': {"base_currency": 'NZD', "quote_currency": 'USD'},
    'EURGBP=X': {"base_currency": 'EUR', "quote_currency": 'GBP'},
    'EURJPY=X': {"base_currency": 'EUR', "quote_currency": 'JPY'},
    'EURCHF=X': {"base_currency": 'EUR', "quote_currency": 'CHF'},
    'GBPJPY=X': {"base_currency": 'GBP', "quote_currency": 'JPY'},
    'AUDJPY=X': {"base_currency": 'AUD', "quote_currency": 'JPY'},
    'USDZAR=X': {"base_currency": 'USD', "quote_currency": 'ZAR'},
    'USDMXN=X': {"base_currency": 'USD', "quote_currency": 'MXN'},
    'USDTRY=X': {"base_currency": 'USD', "quote_currency": 'TRY'},
    'USDBRL=X': {"base_currency": 'USD', "quote_currency": 'BRL'},
    'USDINR=X': {"base_currency": 'USD', "quote_currency": 'INR'},
}

if set(INSTRUMENT_TYPES) != set(seen):
    raise ValueError("Every catalogue ticker must have an explicit instrument type.")

DISTRIBUTION_TYPES = {"STOCK", "EQUITY_ETF", "BOND_ETF"}
PRICE_KINDS = {
    "STOCK": "PRICE", "EQUITY_ETF": "PRICE", "BOND_ETF": "PRICE",
    "BOND": "PRICE", "BOND_YIELD": "YIELD", "INDEX": "INDEX_LEVEL",
    "FUTURE": "FUTURES_PRICE", "FUTURE_CONTINUOUS": "FUTURES_PRICE",
    "COMMODITY_SPOT": "SPOT_PRICE", "FX_SPOT": "FX_RATE",
    "FX_FORWARD": "FORWARD_RATE", "OPTION": "OPTION_PREMIUM",
}
# Only populate relevant fields; optional observations are never
# invented.
COMMON_SNAPSHOT = {"bid", "ask", "regular_market_price", "week_52_high", "week_52_low"}
STOCK_FIELDS = {"market_cap", "pe_ratio", "eps", "pb_ratio", "dividend_yield",
                "forward_pe", "shares_outstanding", "dividend_rate", "beta"}
FUND_FIELDS = {"dividend_yield", "dividend_rate", "total_assets", "expense_ratio", "beta"}
BOND_FIELDS = {"duration", "yield_to_maturity"}


def snapshot_fields(instrument_type):
    fields = set(COMMON_SNAPSHOT)
    if instrument_type == "STOCK":
        fields |= STOCK_FIELDS
    if instrument_type in {"EQUITY_ETF", "BOND_ETF"}:
        fields |= FUND_FIELDS
    if instrument_type in {"BOND", "BOND_ETF"}:
        fields |= BOND_FIELDS
    if instrument_type in {"FUTURE", "FUTURE_CONTINUOUS", "OPTION"}:
        fields |= {"open_interest"}
    if instrument_type == "OPTION":
        fields |= {"implied_volatility"}
    return fields


TRADING_DAYS = 252
RISK_FREE_RATE = 0.02
