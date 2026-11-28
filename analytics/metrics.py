"""Return, risk and cross-sectional statistics."""
import numpy as np
import pandas as pd

from config import RISK_FREE_RATE, TRADING_DAYS

INVESTMENT_TYPES = {"STOCK", "EQUITY_ETF", "BOND_ETF"}
FUTURE_TYPES = {"FUTURE", "FUTURE_CONTINUOUS"}
QUOTE_TYPES = FUTURE_TYPES | {"FX_SPOT", "FX_FORWARD", "INDEX", "BOND", "COMMODITY_SPOT", "OPTION"}


def _clean(prices):
    return pd.to_numeric(prices, errors="coerce").replace([np.inf, -np.inf], np.nan).sort_index()


def log_returns(prices):
    """Log returns only between two strictly positive observations."""
    p = _clean(prices).where(lambda x: x > 0)
    return np.log(p / p.shift(1)).dropna()


def simple_returns(prices):
    """Relative changes; both quotes must be strictly positive."""
    p = _clean(prices).where(lambda x: x > 0)
    return p.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).dropna()


def analysis_mode(prices, instrument_type="STOCK"):
    """Choose units before calculating any statistic, not after."""
    if instrument_type == "BOND_YIELD":
        return "bps"  # input yield in percentage points, e.g. 4.25 means 4.25%
    if instrument_type in QUOTE_TYPES:
        if (_clean(prices).dropna() <= 0).any():
            return "difference"  # no ratios for zero/negative futures quotes
        return "simple"
    if instrument_type in INVESTMENT_TYPES:
        return "log"
    return "difference"  # unknown types: no assumed investment return


def analysis_changes(prices, instrument_type="STOCK", *, mode=None):
    mode = mode or analysis_mode(prices, instrument_type)
    if mode == "log":
        return log_returns(prices)
    if mode == "simple":
        return simple_returns(prices)
    return (_clean(prices).diff() * (100 if mode == "bps" else 1)).dropna()


def resample_returns(prices, frequency="D", *, instrument_type="STOCK"):
    mode = analysis_mode(prices, instrument_type)
    p = _clean(prices)
    if frequency != "D":
        p = p.resample(frequency).last().dropna()
    return analysis_changes(p, instrument_type, mode=mode)


def change_label(mode):
    return {"log": "Logarithmic returns (%)", "simple": "Quote changes (%)",
            "bps": "Yield changes (bps)", "difference": "Quote changes (price units)"}[mode]


def display_scale(mode):
    return 100 if mode in {"log", "simple"} else 1


def cumulative_return(prices):
    """Base 100; unavailable if any observed quote is nonpositive."""
    p = _clean(prices)
    valid = p.dropna()
    if valid.empty or (valid <= 0).any():
        return p * np.nan
    return p / valid.iloc[0] * 100


def total_return(prices):
    p = _clean(prices).dropna()
    if len(p) < 2 or (p <= 0).any():
        return float("nan")
    return float(p.iloc[-1] / p.iloc[0] - 1)


def annualised_return(returns, periods=TRADING_DAYS):
    """Scale the daily mean; log returns are continuously compounded.
    For simple quote changes this is an annualised arithmetic
    mean, not a compounded investment return.
    """
    return float(returns.mean() * periods) if len(returns) else float("nan")


def annualised_volatility(returns, periods=TRADING_DAYS):
    return float(returns.std(ddof=1) * np.sqrt(periods)) if len(returns) >= 2 else float("nan")


def sharpe_ratio(returns, risk_free=RISK_FREE_RATE):
    """Arithmetic daily excess returns; annual risk-free is an effective
    rate.
    """
    excess = returns - np.expm1(np.log1p(risk_free) / TRADING_DAYS)
    vol = annualised_volatility(excess)
    return float(excess.mean() * TRADING_DAYS /
                 vol) if np.isfinite(vol) and vol > 0 else float("nan")


def sortino_ratio(returns, risk_free=RISK_FREE_RATE):
    """Downside deviation includes all observations relative to
    target.
    """
    excess = returns - np.expm1(np.log1p(risk_free) / TRADING_DAYS)
    if len(excess) < 2:
        return float("nan")
    downside = np.sqrt(np.mean(np.minimum(excess, 0) ** 2) * TRADING_DAYS)
    return float(excess.mean() * TRADING_DAYS / downside) if downside > 0 else float("nan")


def drawdown_series(prices):
    p = _clean(prices)
    if (p.dropna() <= 0).any():
        return p * np.nan
    return p / p.cummax() - 1


def max_drawdown(prices):
    return float(drawdown_series(prices).min())


def value_at_risk(returns, confidence=0.95):
    """Lower-tail quantile, signed (negative denotes a loss/change
    down).
    """
    if not 0 < confidence < 1:
        raise ValueError("Confidence must be between zero and one")
    clean = _clean(returns).dropna()
    return float(clean.quantile(1 - confidence)) if len(clean) else float("nan")


def expected_shortfall(returns, confidence=0.95):
    threshold = value_at_risk(returns, confidence)
    return float(returns[returns <= threshold].mean())


def skewness(returns):
    """Asymmetry of the distribution; zero for a symmetric one."""
    clean = _clean(returns).dropna()
    return float(clean.skew()) if len(clean) >= 3 else float("nan")


def excess_kurtosis(returns):
    """Fisher definition: zero for a normal distribution, positive for
    fatter tails than normal.
    """
    clean = _clean(returns).dropna()
    return float(clean.kurt()) if len(clean) >= 4 else float("nan")


def calmar_ratio(prices, returns=None):
    """Annualised return over the depth of the worst drawdown.

    Unlike Sharpe it measures reward against the largest loss actually
    suffered rather than against volatility, so it needs a price path
    and is meaningless on quote changes.
    """
    drawdown = max_drawdown(prices)
    if not np.isfinite(drawdown) or drawdown >= 0:
        return float("nan")
    series = log_returns(prices) if returns is None else returns
    annual = annualised_return(series)
    return float(annual / abs(drawdown)) if np.isfinite(annual) else float("nan")


def beta_vs_benchmark(returns, benchmark_returns):
    aligned = pd.concat([returns, benchmark_returns], axis=1).dropna()
    variance = aligned.iloc[:, 1].var(ddof=1)
    return float(aligned.cov().iloc[0, 1] /
                 variance) if len(aligned) >= 2 and variance > 0 else float("nan")


def r_squared(returns, benchmark_returns):
    """Share of the instrument's variance explained by the benchmark."""
    aligned = pd.concat([returns, benchmark_returns], axis=1).dropna()
    if len(aligned) < 3:
        return float("nan")
    correlation = aligned.iloc[:, 0].corr(aligned.iloc[:, 1])
    return float(correlation ** 2) if np.isfinite(correlation) else float("nan")


def jensen_alpha(returns, benchmark_returns, risk_free=RISK_FREE_RATE):
    """Annualised return in excess of what beta alone would predict."""
    aligned = pd.concat([returns, benchmark_returns], axis=1).dropna()
    if len(aligned) < 3:
        return float("nan")
    beta = beta_vs_benchmark(aligned.iloc[:, 0], aligned.iloc[:, 1])
    if not np.isfinite(beta):
        return float("nan")
    daily_free = np.expm1(np.log1p(risk_free) / TRADING_DAYS)
    portfolio = annualised_return(aligned.iloc[:, 0] - daily_free)
    market = annualised_return(aligned.iloc[:, 1] - daily_free)
    return float(portfolio - beta * market)


def information_ratio(returns, benchmark_returns):
    """Active return per unit of tracking error.

    The reference is the benchmark, not the risk-free rate: it answers
    whether the deviations from the benchmark were rewarded.
    """
    aligned = pd.concat([returns, benchmark_returns], axis=1).dropna()
    if len(aligned) < 3:
        return float("nan")
    active = aligned.iloc[:, 0] - aligned.iloc[:, 1]
    error = annualised_volatility(active)
    return float(annualised_return(active) /
                 error) if np.isfinite(error) and error > 0 else float("nan")


def tracking_error(returns, benchmark_returns):
    aligned = pd.concat([returns, benchmark_returns], axis=1).dropna()
    return annualised_volatility(aligned.iloc[:, 0] - aligned.iloc[:, 1])


def summary(prices, benchmark=None, *, instrument_type="STOCK"):
    """Investment metrics only for investment-price series; other quotes
    are not P&L.
    """
    mode = analysis_mode(prices, instrument_type)
    changes = analysis_changes(prices, instrument_type)
    if instrument_type in INVESTMENT_TYPES:
        arithmetic = simple_returns(prices)
        result = {"Overall price-series return": total_return(prices),
                  "Annualised return (log)": annualised_return(changes),
                  "Annualised volatility": annualised_volatility(changes),
                  "Sharpe ratio": sharpe_ratio(arithmetic), "Sortino ratio": sortino_ratio(arithmetic),
                  "Calmar ratio": calmar_ratio(prices, changes),
                  "Max drawdown": max_drawdown(prices),
                  "Historical VaR 95% (1 day)": value_at_risk(arithmetic),
                  "Expected shortfall 95%": expected_shortfall(arithmetic),
                  "Skewness": skewness(arithmetic),
                  "Excess kurtosis": excess_kurtosis(arithmetic),
                  "Observations": len(changes)}
        if benchmark is not None and not benchmark.empty:
            benchmark_returns = simple_returns(benchmark)
            result["Beta vs benchmark"] = beta_vs_benchmark(arithmetic, benchmark_returns)
            result["R-squared vs benchmark"] = r_squared(arithmetic, benchmark_returns)
            result["Jensen alpha"] = jensen_alpha(arithmetic, benchmark_returns)
            result["Information ratio"] = information_ratio(arithmetic, benchmark_returns)
            result["Tracking error"] = tracking_error(arithmetic, benchmark_returns)
        return result
    scale = display_scale(mode)
    unit = {"simple": "%", "bps": "bps", "difference": "price units"}[mode]
    result = {f"Mean daily quote change ({unit})": changes.mean() * scale,
              f"Daily change standard deviation ({unit})": changes.std(ddof=1) * scale,
              f"Annualised quote-change volatility ({unit})": annualised_volatility(changes) * scale,
              f"Minimum daily change ({unit})": changes.min() * scale,
              f"Maximum daily change ({unit})": changes.max() * scale,
              f"5th percentile daily change ({unit})": value_at_risk(changes) * scale,
              "Observations": len(changes)}
    if mode == "simple":
        result["Total quote change (%)"] = total_return(prices) * 100
    return result


def _type_for(column, instrument_types):
    return instrument_types.get(column, "UNKNOWN") if instrument_types is not None else "STOCK"


def market_statistics(closes, *, instrument_types=None):
    """One row per instrument; absolute-unit changes are never pooled as
    returns.
    """
    rows = []
    for column in closes.columns:
        series = _clean(closes[column]).dropna()
        if len(series) < 2:
            continue
        kind = _type_for(column, instrument_types)
        mode = analysis_mode(series, kind)
        changes = analysis_changes(series, kind)
        scale = display_scale(mode)
        unit = {"log": "% log return", "simple": "% quote change",
                "bps": "bps", "difference": "price units"}[mode]
        rows.append({"Instrument": column, "Instrument type": kind, "Change unit": unit,
                     "Mean daily change": changes.mean() * scale,
                     "Median daily change": changes.median() * scale,
                     "Daily standard deviation": changes.std(ddof=1) * scale,
                     "Minimum daily change": changes.min() * scale,
                     "Maximum daily change": changes.max() * scale,
                     "Annualised mean change (%)": annualised_return(changes) * 100 if mode in {"log", "simple"} else np.nan,
                     "Annualised volatility (%)": annualised_volatility(changes) * 100 if mode in {"log", "simple"} else np.nan,
                     "Max DD (%)": max_drawdown(series) * 100 if kind in INVESTMENT_TYPES else np.nan,
                     "VaR 95% (%)": value_at_risk(simple_returns(series)) * 100 if kind in INVESTMENT_TYPES else np.nan})
    return pd.DataFrame(rows)


def market_aggregates(closes, *, instrument_types=None):
    stats = market_statistics(closes, instrument_types=instrument_types)
    if stats.empty:
        return {}
    result = {"Number of instruments": len(stats)}
    # Aggregate only homogeneous percentage changes. Do not mix absolute
    # units, yields and relative changes or log returns and arithmetic
    # quote changes.
    for unit, label in [("% log return", "log return"), ("% quote change", "quote change")]:
        subset = stats[stats["Change unit"] == unit].dropna(subset=["Annualised mean change (%)"])
        if subset.empty:
            continue
        r = subset["Annualised mean change (%)"]
        result.update({f"Mean annualised {label} (%)": r.mean(),
                       f"Median annualised {label} (%)": r.median(),
                       f"Minimum annualised {label} (%)": r.min(),
                       f"Maximum annualised {label} (%)": r.max(),
                       f"Dispersion of annualised {label} (%)": r.std(ddof=1),
                       f"Mean annualised volatility ({label}) (%)": subset["Annualised volatility (%)"].mean()})
    return result


def correlation_matrix(closes, *, instrument_types=None):
    # Drop dates missing for this instrument before forming its
    # consecutive observations.
    changes = {c: analysis_changes(closes[c].dropna(), _type_for(
        c, instrument_types)) for c in closes.columns}
    return pd.DataFrame(changes).corr(min_periods=2)


def rolling_volatility(prices, window=60, *, instrument_type="STOCK"):
    return analysis_changes(prices, instrument_type).rolling(
        window).std(ddof=1) * np.sqrt(TRADING_DAYS)


# Commodity analytics require individual contracts, not generic =F
# series.
def futures_term_structure(contracts, observation_date):
    """Expected columns: date, expiry_date, close, underlying_ticker,
    currency. Call for a single underlying and currency, using genuine
    contract quotes.
    """
    required = {"date", "expiry_date", "close", "underlying_ticker", "currency"}
    if not required.issubset(contracts.columns):
        raise ValueError("Individual dated futures contracts are required")
    day = pd.Timestamp(observation_date).normalize()
    frame = contracts.copy()
    frame["date"] = pd.to_datetime(frame["date"]).dt.normalize()
    frame["expiry_date"] = pd.to_datetime(frame["expiry_date"], errors="coerce")
    frame = frame[(frame["date"] == day) & (frame["expiry_date"] >= day)].dropna(
        subset=["close", "underlying_ticker", "currency"])
    if frame["underlying_ticker"].nunique() > 1 or frame["currency"].nunique(
    ) > 1 or frame["expiry_date"].duplicated().any():
        raise ValueError("Use one underlying, one currency and one quote per maturity")
    return frame.sort_values("expiry_date")


def curve_regime(curve):
    """Front-to-next slope only: not a claim about the full curve or
    roll yield.
    """
    if len(curve) < 2:
        return "Unavailable"
    spread = curve.iloc[1]["close"] - curve.iloc[0]["close"]
    return "Contango" if spread > 0 else "Backwardation" if spread < 0 else "Flat"
