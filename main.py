"""Dash front end of the Multi-Market platform."""

from datetime import date

import dash_mantine_components as dmc
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import (ALL, Dash, Input, Output, State, callback, ctx, dash_table,
                  dcc, html, no_update)
from flask import Flask

import style
import watchlist
from analytics import metrics
from config import (APP_ENV, ASSET_LABELS, ASSETS_DIR, DATA_DIR, DB_PATH,
                    DISTRIBUTION_TYPES, YIELD_MATURITIES)
from database import repository
from database.connection import database_exists

# Plotly Express bakes its own default palette into each trace when the
# figure is built, so the colorway applied later by style_figure cannot
# override it. Setting the default here makes every express chart use
# the house palette.
px.defaults.color_discrete_sequence = style.SERIES

# The starred instruments live in their own file, separate from market
# data.
watchlist.initialise()

STAR_ON = "★"   # filled star: instrument is in the watchlist
STAR_OFF = "☆"  # outlined star: not in the watchlist

# Authentication is an optional extension. A missing package means
# public Dash. A broken/partial installation must NOT silently disable
# authentication.
try:
    from authentication import protect_dash
except ModuleNotFoundError as exc:
    if exc.name != "authentication" or APP_ENV == "cloud":
        raise
    protect_dash = None

AUTHENTICATION_ENABLED = protect_dash is not None

if not database_exists():
    raise SystemExit(
        f"Financial database not initialised: {DB_PATH}. "
        "Run first: python -m database.data_manager "
        "(or --catalog-only for the catalogue only)."
    )


# ---------------------------------------------------------------------------
# Navigation metadata (display only; market data still comes from
# database)
# ---------------------------------------------------------------------------

# Geography is read from the database, not maintained in a second Python
# list. Markets with no physical exchange (e.g. FX OTC and bond
# categories) have no pin.
DEFAULT_GEOGRAPHY = {"exchange": "Market", "city": "",
                     "continent": "Global", "lat": None, "lon": None}


MARKETS = repository.list_markets()

GEOGRAPHY = {
    row.market_code: {
        "exchange": row.label.split(" - ", 1)[-1],
        "city": row.city or "",
        "continent": row.region or "Global",
        "lat": None if pd.isna(row.latitude) else float(row.latitude),
        "lon": None if pd.isna(row.longitude) else float(row.longitude),
    }
    for row in MARKETS.itertuples()
}


def geography_of(market_code: str) -> dict:
    return GEOGRAPHY.get(market_code, DEFAULT_GEOGRAPHY)


def _instrument_index() -> dict:
    """ticker -> name and market, read once from the catalogue at
    start-up.

    The watchlist stores tickers only; this is what turns a stored
    ticker back into something displayable and navigable.
    """
    index = {}
    for code in MARKETS["market_code"]:
        for row in repository.list_instruments(code, include_benchmark=True).itertuples():
            index[row.ticker] = {"ticker": row.ticker, "name": row.name, "market_code": code}
    return index


INSTRUMENT_INDEX = _instrument_index()


def watchlist_entries(tickers) -> list:
    """Catalogued instruments among the starred ones, in the stored
    order.
    """
    return [INSTRUMENT_INDEX[ticker] for ticker in (tickers or []) if ticker in INSTRUMENT_INDEX]


def markets_of_asset_class(asset_class: str) -> pd.DataFrame:
    if MARKETS.empty or not asset_class:
        return MARKETS.iloc[0:0]
    return MARKETS[MARKETS["asset_class"] == asset_class]


def filtered_markets(asset_class: str, region: str = "all") -> pd.DataFrame:
    frame = markets_of_asset_class(asset_class)
    if region and region != "all" and not frame.empty:
        frame = frame[frame["market_code"].map(
            lambda code: geography_of(code)["continent"] == region)]
    return frame


# ---------------------------------------------------------------------------
# Application shell
# ---------------------------------------------------------------------------

# main.py owns the creation and lifecycle of the financial dashboard.
app = Dash(
    __name__,
    title="MFE | Multi-Market Financial Data Analysis Platform",
    suppress_callback_exceptions=True,
    assets_folder=str(ASSETS_DIR),
    server=Flask(__name__, instance_path=str(DATA_DIR)),
)

# If installed, the package attaches Flask login/2FA protection to this
# same app. It never creates a separate Dash instance.
if AUTHENTICATION_ENABLED:
    protect_dash(app)

app.index_string = style.INDEX_TEMPLATE
server = app.server


# Read once at start-up, like the market catalogue above: the dashboard
# does not download data while running, so this value cannot change mid-
# session.
_LAST_UPDATE = repository.last_update_timestamp()


def header() -> html.Div:
    """Preserved MFE header, logo and data freshness label."""
    return html.Div(
        className="mfe-page-header",
        style=style.HEADER,
        children=[
            html.Img(
                src=app.get_asset_url("MFEimage.png"),
                style=style.LOGO,
                alt="Master in Financial Engineering - Università Cattolica",
            ),
            html.Div(
                [
                    html.P(
                        "Master in Financial Engineering for Portfolio and Risk Management",
                        style=style.SUBTITLE,
                    ),
                    html.H1("Multi-Market Financial Data Analysis Platform", style=style.TITLE),
                ]
            ),
            html.Div(
                style=style.STATUS_BAR,
                children=[
                    html.Span("Real data are provided by Yahoo Finance",
                              className="mfe-status-line"),
                    html.Span(
                        f"(last update on {_LAST_UPDATE})" if _LAST_UPDATE else "(no successful update yet)",
                        className="mfe-status-line",
                    ),
                ],
            ),
            html.Button(
                [html.Span(STAR_ON), html.Span("My Watchlist")],
                id="open-watchlist",
                n_clicks=0,
                className="mfe-watchlist-link",
                title="Show only the instruments you starred",
            ),
            # Sign out sits in the corner of the header, out of the way
            # of the controls the user actually works with.
            *(
                [
                    html.A(
                        "Sign out",
                        href="/auth/logout",
                        className="mfe-corner-link",
                        title="End the authenticated session",
                    )
                ]
                if AUTHENTICATION_ENABLED
                else []
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Sidebar: asset-class navigation, or the user's watchlist
# ---------------------------------------------------------------------------


def asset_class_sidebar() -> list:
    """Default navigation: the asset classes of the catalogue."""
    options = [{"label": label, "value": key} for key, label in ASSET_LABELS.items()]
    return [
        html.Div("NAVIGATION", className="mfe-sidebar-eyebrow"),
        html.H2("Asset classes", className="mfe-sidebar-title"),
        dcc.RadioItems(
            id="asset-class",
            className="mfe-asset-nav",
            options=options,
            value="equity",
            labelStyle={"display": "flex"},
            inputStyle={"marginRight": "12px"},
        ),
        html.Div(className="mfe-sidebar-divider"),
        html.Button(
            "◉  Explore the globe",
            id="back-to-globe",
            n_clicks=0,
            className="mfe-sidebar-back",
        ),
        html.P(
            "Select an asset class and choose a market from the menus, or click a marker on the globe.",
            className="mfe-sidebar-help",
        ),
    ]


def watchlist_items(tickers: list, search: str):
    """The list itself. Rendered separately from the sidebar skeleton so
    that typing in the search box does not rebuild the box and lose the
    cursor.
    """
    text = (search or "").strip().lower()
    entries = [entry for entry in watchlist_entries(tickers)
               if not text or text in entry["name"].lower() or text in entry["ticker"].lower()]

    if not tickers:
        return html.P(
            "No starred instruments yet. Open an instrument and press the star "
            "next to Frequency to add it here.",
            className="mfe-watchlist-empty",
        )
    if not entries:
        return html.P("No starred instrument matches this search.",
                      className="mfe-watchlist-empty")
    return html.Div([
        html.Button(
            [entry["name"], html.Span(entry["ticker"], className="mfe-watchlist-ticker")],
            id={"type": "watchlist-item", "ticker": entry["ticker"]},
            n_clicks=0,
            className="mfe-watchlist-item",
        )
        for entry in entries
    ])


def watchlist_sidebar(tickers: list) -> list:
    """Watchlist navigation.

    asset-class and back-to-globe stay in the tree but hidden: the
    navigation callbacks read their value, and removing them from the
    page would break every callback that depends on them.
    """
    return [
        html.Div("MY WATCHLIST", className="mfe-sidebar-eyebrow"),
        html.H2(id="watchlist-count", className="mfe-sidebar-title",
                children=f"Starred ({len(tickers or [])})"),
        dcc.Input(
            id="watchlist-search",
            type="search",
            value="",
            placeholder="Search your instruments...",
            className="mfe-watchlist-search",
        ),
        html.Div(id="watchlist-list", children=watchlist_items(tickers, "")),
        html.Div(className="mfe-sidebar-divider"),
        html.Button("←  Back to dashboard", id="close-watchlist", n_clicks=0,
                    className="mfe-sidebar-back"),
        html.Div(style={"display": "none"}, children=[
            dcc.RadioItems(id="asset-class", options=[], value="equity"),
            html.Button(id="back-to-globe", n_clicks=0),
        ]),
    ]


def explorer() -> html.Div:
    """The world globe remains in the layout even when hidden."""
    return html.Div(
        id="nav-panel",
        className="mfe-explorer",
        children=[
            html.Div(
                className="mfe-explorer-intro",
                children=[
                    html.Div("MARKET EXPLORER", className="mfe-eyebrow"),
                    html.H2("Explore financial markets", className="mfe-explorer-title"),
                    html.P(
                        "Choose a region and an exchange, or rotate the globe and select a marker.",
                        className="mfe-explorer-description",
                    ),
                ],
            ),
            html.Div(
                className="mfe-filter-grid",
                children=[
                    html.Div(
                        className="mfe-filter-field",
                        children=[
                            html.Label(
                                "Geographic region", htmlFor="region-dropdown", className="mfe-filter-label"
                            ),
                            dcc.Dropdown(
                                id="region-dropdown",
                                options=[{"label": "All regions", "value": "all"}],
                                value="all",
                                searchable=False,
                                clearable=False,
                                className="mfe-dropdown",
                            ),
                        ],
                    ),
                    html.Div(
                        className="mfe-filter-field",
                        children=[
                            html.Label(
                                "Exchange / market", htmlFor="market-dropdown", className="mfe-filter-label"
                            ),
                            dcc.Dropdown(
                                id="market-dropdown",
                                options=[],
                                value=None,
                                placeholder="Select a market...",
                                searchable=True,
                                clearable=True,
                                className="mfe-dropdown",
                            ),
                        ],
                    ),
                ],
            ),
            # Asset classes without a physical trading venue (ETF
            # proxies, OTC currency pairs) have no coordinates: the card
            # is hidden rather than showing an empty globe. It stays
            # mounted so its callbacks remain connected.
            html.Div(
                id="globe-card",
                className="mfe-globe-card",
                children=[
                    html.Div(
                        className="mfe-globe-heading",
                        children=[
                            html.Div("Global markets", className="mfe-globe-title"),
                            html.Span("Drag to rotate · Click to open",
                                      className="mfe-globe-hint"),
                        ],
                    ),
                    dcc.Graph(
                        id="world-map",
                        className="mfe-world-map",
                        config=style.MAP_CONFIG,
                    ),
                    html.P(id="globe-message", className="mfe-globe-footer"),
                ],
            ),
        ],
    )


# A layout function is evaluated on every page load, inside a Flask
# request. That is what lets the watchlist store open already filled
# with the signed-in user's instruments instead of a list captured once
# at import time.
def serve_layout():
    """MantineProvider enables the dark-themed date calendar (only UI
    layer).
    """
    starred = watchlist.tickers()
    return dmc.MantineProvider(
        children=html.Div(
            className="mfe-viewport",
            style=style.PAGE,
            children=[
                header(),
                dcc.Store(id="selected-market"),
                # The breadcrumb uses this store to communicate navigation
                # to the existing selectors without duplicating their Dash
                # outputs.
                dcc.Store(id="breadcrumb-action"),
                # Watchlist state: the starred tickers, which sidebar is
                # showing, and the instrument a watchlist click asked to
                # open.
                dcc.Store(id="watchlist-data", data=starred),
                dcc.Store(id="view-mode", data="dashboard"),
                dcc.Store(id="nav-request"),
                html.Div(
                    className="mfe-website-shell",
                    children=[
                        html.Aside(id="sidebar", className="mfe-sidebar",
                                   children=asset_class_sidebar()),
                        html.Main(
                            className="mfe-main",
                            children=[
                                html.Div(id="breadcrumb", style=style.BREADCRUMB),
                                explorer(),
                                html.Div(id="market-page"),
                            ],
                        ),
                    ],
                ),
                # Single download target shared by every export button.
                dcc.Download(id="chart-download"),
                html.Div(
                    style=style.FOOTER,
                    children=html.Div(
                        "Powered by: Andrea Consonni, Paolo Gaudiano, Francesca Bruna Panzarella",
                        style=style.FOOTER_BOX,
                    ),
                ),
            ],
        ),
        theme={
            "fontFamily": style.FONT_STACK,
            "fontFamilyMonospace": style.MONO_STACK,
            "headings": {"fontFamily": style.FONT_STACK},
        },
        forceColorScheme="dark",
    )


app.layout = serve_layout


# ---------------------------------------------------------------------------
# Watchlist
# ---------------------------------------------------------------------------


# Two callbacks rather than one: Dash never runs a callback while any of
# its inputs is missing from the page, and close-watchlist only exists
# once the watchlist sidebar is on screen. Sharing one output needs
# allow_duplicate.
@callback(
    Output("view-mode", "data"),
    Input("open-watchlist", "n_clicks"),
    prevent_initial_call=True,
)
def open_watchlist_view(clicks):
    return "watchlist" if clicks else no_update


@callback(
    Output("view-mode", "data", allow_duplicate=True),
    Input("close-watchlist", "n_clicks"),
    prevent_initial_call=True,
)
def close_watchlist_view(clicks):
    return "dashboard" if clicks else no_update


@callback(
    Output("sidebar", "children"),
    Output("sidebar", "className"),
    Input("view-mode", "data"),
    State("watchlist-data", "data"),
)
def render_sidebar(mode, starred):
    """Rebuild the sidebar only when the mode changes.

    watchlist-data is deliberately State and not Input: rebuilding the
    sidebar remounts the asset-class selector, which cascades through
    the market selectors and would close the page open behind it every
    time the user starred an instrument. The list below refreshes on its
    own.
    """
    if mode == "watchlist":
        return watchlist_sidebar(starred), "mfe-sidebar mfe-sidebar--watchlist"
    return asset_class_sidebar(), "mfe-sidebar"


@callback(
    Output("watchlist-list", "children"),
    Output("watchlist-count", "children"),
    Input("watchlist-search", "value"),
    Input("watchlist-data", "data"),
)
def filter_watchlist(search, starred):
    """Only the list is redrawn, so the search box keeps focus while
    typing.
    """
    return watchlist_items(starred, search), f"Starred ({len(starred or [])})"


@callback(
    Output("watchlist-data", "data"),
    Input("watchlist-star", "n_clicks"),
    State("instrument", "value"),
    prevent_initial_call=True,
)
def toggle_star(_clicks, ticker):
    """Store the change for this user and return the refreshed list."""
    if not ctx.triggered or not ctx.triggered[0].get("value") or not ticker:
        return no_update
    return watchlist.toggle(ticker)


@callback(
    Output("watchlist-star", "children"),
    Output("watchlist-star", "className"),
    Input("instrument", "value"),
    Input("watchlist-data", "data"),
)
def star_state(ticker, starred):
    """Filled yellow star when the instrument on screen is in the
    watchlist.
    """
    if ticker and ticker in set(starred or []):
        return STAR_ON, "mfe-star mfe-star--on"
    return STAR_OFF, "mfe-star"


@callback(
    Output("instrument", "options", allow_duplicate=True),
    Input("watchlist-data", "data"),
    State("selected-market", "data"),
    prevent_initial_call=True,
)
def refresh_instrument_stars(starred, market_code):
    """Starring an instrument updates its entry in the search
    dropdown too.
    """
    if not market_code:
        return no_update
    instruments = repository.list_instruments(market_code, include_benchmark=True)
    if instruments.empty:
        return no_update
    return instrument_options(instruments, starred)


@callback(
    Output("nav-request", "data"),
    Input({"type": "watchlist-item", "ticker": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def open_from_watchlist(_clicks):
    """Translate a click in the watchlist into a market plus an
    instrument.
    """
    trigger = ctx.triggered_id
    if not isinstance(trigger, dict) or not ctx.triggered or not ctx.triggered[0].get("value"):
        return no_update
    entry = INSTRUMENT_INDEX.get(trigger.get("ticker"))
    if entry is None:
        return no_update
    return {"market": entry["market_code"], "ticker": entry["ticker"]}


# ---------------------------------------------------------------------------
# Sidebar -> region -> market selectors
# ---------------------------------------------------------------------------


@callback(
    Output("region-dropdown", "options"),
    Output("region-dropdown", "value"),
    Input("asset-class", "value"),
    Input("breadcrumb-action", "data"),
)
def update_regions(asset_class, navigation):
    """Update available regions; breadcrumb navigation can select a
    region.
    """
    frame = markets_of_asset_class(asset_class)
    regions = sorted({geography_of(code)["continent"]
                     for code in frame["market_code"]}) if not frame.empty else []
    options = [{"label": "All regions", "value": "all"}]
    options += [{"label": region, "value": region} for region in regions]

    if ctx.triggered_id == "breadcrumb-action" and navigation:
        if navigation.get("level") == "region":
            target_region = navigation.get("region")
            if target_region in regions:
                return options, target_region

    # Clicking Dashboard or Equity, or changing asset class, shows all
    # regions.
    return options, "all"


@callback(
    Output("market-dropdown", "options"),
    Output("market-dropdown", "value"),
    Input("asset-class", "value"),
    Input("region-dropdown", "value"),
    Input("back-to-globe", "n_clicks"),
)
def update_market_options(asset_class, region, _back_clicks):
    frame = filtered_markets(asset_class, region)
    options = [
        {"label": geography_of(row.market_code)["exchange"], "value": row.market_code}
        for row in frame.itertuples()
    ]
    # Do not open a market automatically: let the visitor select the
    # market.
    return options, None


# ---------------------------------------------------------------------------
# Interactive spherical globe (Plotly orthographic projection)
# ---------------------------------------------------------------------------


@callback(
    Output("world-map", "figure"),
    Output("globe-message", "children"),
    Output("globe-card", "style"),
    Input("asset-class", "value"),
    Input("region-dropdown", "value"),
)
def draw_map(asset_class, region):
    frame = filtered_markets(asset_class, region)
    records = []

    for row in frame.itertuples():
        geo = geography_of(row.market_code)
        if geo["lat"] is None or geo["lon"] is None:
            continue
        records.append(
            {
                "market_code": row.market_code,
                "label": row.label,
                "exchange": geo["exchange"],
                "lat": geo["lat"],
                "lon": geo["lon"],
                "instruments": len(repository.list_instruments(row.market_code, include_benchmark=True)),
            }
        )

    if records:
        points = pd.DataFrame(records)
        figure = go.Figure(
            go.Scattergeo(
                lat=points["lat"],
                lon=points["lon"],
                text=points["exchange"],
                customdata=points[["market_code", "label", "instruments"]].to_numpy(),
                mode="markers",
                marker={
                    "size": 15,
                    "color": style.COLORS["accent"],
                    "line": {"width": 2.5, "color": style.COLORS["text"]},
                    "opacity": 0.96,
                },
                hovertemplate="<b>%{customdata[1]}</b><br>%{text}<br>%{customdata[2]} instruments<extra></extra>",
            )
        )
    else:
        figure = go.Figure(go.Scattergeo(lat=[], lon=[]))

    # Without markers there is nothing to click: hide the whole card and
    # leave the region and market menus as the only way in.
    card_style = {"display": "block"} if records else {"display": "none"}
    message = "Click a marker to open the market." if records else ""

    return style.style_map(figure, region), message, card_style


@callback(
    Output("selected-market", "data"),
    Input("market-dropdown", "value"),
    Input("world-map", "clickData"),
    Input("asset-class", "value"),
    Input("region-dropdown", "value"),
    Input("back-to-globe", "n_clicks"),
    Input("breadcrumb-action", "data"),
    Input("nav-request", "data"),
    prevent_initial_call=True,
)
def select_market(dropdown_market, click_data, asset_class, region, _back_clicks,
                  _breadcrumb_action, nav_request):
    """Open by dropdown, globe or watchlist; close when going to a
    parent level.
    """
    trigger = ctx.triggered_id

    # A watchlist entry opens its own market whatever the current
    # filters are.
    if trigger == "nav-request":
        return (nav_request or {}).get("market") or no_update

    if trigger in ("asset-class", "region-dropdown", "back-to-globe", "breadcrumb-action"):
        return None

    frame = filtered_markets(asset_class, region)
    available = set(frame["market_code"]) if not frame.empty else set()
    if trigger == "market-dropdown":
        return dropdown_market if dropdown_market in available else None

    if trigger == "world-map" and click_data and click_data.get("points"):
        custom = click_data["points"][0].get("customdata")
        market_code = custom[0] if custom else None
        return market_code if market_code in available else None

    return no_update


@callback(
    Output("world-map", "clickData"),
    Input("back-to-globe", "n_clicks"),
    Input("asset-class", "value"),
    Input("region-dropdown", "value"),
    Input("breadcrumb-action", "data"),
    prevent_initial_call=True,
)
def clear_map_selection(_back_clicks, _asset_class, _region, _breadcrumb_action):
    """Allow clicking the same globe marker again after going back."""
    return None


@callback(
    Output("nav-panel", "style"),
    Input("selected-market", "data"),
    Input("view-mode", "data"),
)
def toggle_navigation(market_code, mode):
    # Hide rather than unmount the globe so its callbacks stay
    # connected. In watchlist mode the sidebar replaces the market
    # explorer entirely.
    hidden = bool(market_code) or mode == "watchlist"
    return {"display": "none"} if hidden else {"display": "block"}


def breadcrumb_button(label: str, level: str) -> html.Button:
    """Clickable parent of the current page; last breadcrumb is plain
    text.
    """
    return html.Button(
        label,
        id={"type": "breadcrumb-link", "level": level},
        n_clicks=0,
        className="mfe-breadcrumb-link",
        title=f"Back to {label}",
    )


def breadcrumb_separator() -> html.Span:
    return html.Span("/", className="mfe-breadcrumb-separator", **{"aria-hidden": "true"})


@callback(
    Output("breadcrumb", "children"),
    Input("asset-class", "value"),
    Input("region-dropdown", "value"),
    Input("selected-market", "data"),
)
def build_breadcrumb(asset_class, region, market_code):
    """Clickable ancestor levels; the current level is non-clickable."""
    parts = [breadcrumb_button("Dashboard", "dashboard"), breadcrumb_separator()]
    asset_label = ASSET_LABELS.get(asset_class, "-")

    if not market_code and region in (None, "all"):
        # Dashboard / Equity (current).
        parts.append(html.Span(asset_label, className="mfe-breadcrumb-current"))
        return parts

    parts.extend([breadcrumb_button(asset_label, "asset"), breadcrumb_separator()])

    if market_code:
        geo = geography_of(market_code)
        # Dashboard / Equity / Europa / Borsa Italiana (current).
        parts.extend(
            [
                breadcrumb_button(geo["continent"], "region"),
                breadcrumb_separator(),
                html.Span(geo["exchange"], className="mfe-breadcrumb-current"),
            ]
        )
    else:
        # Dashboard / Equity / Europa (current).
        parts.append(html.Span(region, className="mfe-breadcrumb-current"))

    return parts


@callback(
    Output("breadcrumb-action", "data"),
    Input({"type": "breadcrumb-link", "level": ALL}, "n_clicks"),
    State("selected-market", "data"),
    State("region-dropdown", "value"),
    prevent_initial_call=True,
)
def handle_breadcrumb_click(_clicks, selected_market, selected_region):
    """Capture the intended parent level before the market page
    disappears.
    """
    trigger = ctx.triggered_id
    if not isinstance(trigger, dict) or trigger.get("type") != "breadcrumb-link":
        return no_update
    # Newly mounted buttons initially report zero clicks: ignore those
    # events.
    if not ctx.triggered or not ctx.triggered[0].get("value"):
        return no_update

    level = trigger.get("level")
    if level not in ("dashboard", "asset", "region"):
        return no_update

    region = geography_of(selected_market)["continent"] if selected_market else selected_region
    return {"level": level, "region": region}


@callback(
    Output("asset-class", "value"),
    Input("breadcrumb-action", "data"),
    prevent_initial_call=True,
)
def navigate_to_dashboard(navigation):
    """Dashboard always returns to the default Equity landing page."""
    if navigation and navigation.get("level") == "dashboard":
        return "equity"
    return no_update


# ---------------------------------------------------------------------------
# Market page: asset-class navigation and instrument-specific analysis
# tabs
# ---------------------------------------------------------------------------


# Stable tab IDs keep the rendering logic separate from the displayed
# labels. Asset class defines the navigation; instrument type refines
# applicability.
def market_asset_class(market_code):
    rows = MARKETS.loc[MARKETS["market_code"] == market_code, "asset_class"]
    return rows.iloc[0] if not rows.empty else "unknown"


def analysis_tabs(asset_class, instrument_type):
    """Ordered (value, label) pairs for the selected market and
    instrument.
    """
    distributions = instrument_type in DISTRIBUTION_TYPES
    if asset_class == "equity":
        tabs = [("prices", "Historical Prices"), ("returns",
                                                  "Returns & Performance" if distributions else "Index Performance")]
        if distributions:
            tabs.append(("dividends", "Dividend Analysis" if instrument_type ==
                        "STOCK" else "Fund Distributions"))
        tabs += [("indicators", "Financial Indicators" if distributions else "Index Indicators"),
                 ("risk", "Risk & Benchmark" if distributions else "Risk & Volatility")]
    elif asset_class == "fixed_income":
        if instrument_type == "BOND_YIELD":
            # Several maturities quoted on the same day form a real
            # curve, which a single generic series could never provide.
            tabs = [("prices", "Yield History"), ("returns", "Yield Changes"),
                    ("curve", "Yield Curve")]
        else:
            tabs = [("prices", "Bond & ETF Prices"), ("returns",
                                                      "Price Performance" if distributions else "Price Changes")]
        if distributions:
            tabs.append(("dividends", "Fund Distributions"))
        tabs.append(("risk", "Risk"))
    elif asset_class == "commodity":
        label = "Spot Prices" if instrument_type == "COMMODITY_SPOT" else "Futures Prices" if instrument_type in metrics.FUTURE_TYPES else "Commodity Prices"
        tabs = [("prices", label), ("returns", "Price Dynamics")]
        if instrument_type in metrics.FUTURE_TYPES:
            tabs.append(("curve", "Term Structure & Roll Yield"))
        tabs += [("indicators", "Commodity Indicators"), ("risk", "Risk & Volatility")]
    elif asset_class == "derivative":
        tabs = [("prices", "Option Premiums" if instrument_type == "OPTION" else "Contract Prices"),
                ("returns", "Contract Price Dynamics"), ("indicators", "Contract Indicators"),
                ("risk", "Risk & Volatility")]
    elif asset_class == "fx":
        tabs = [("prices", "Exchange Rates"), ("returns", "FX Movements"),
                ("risk", "FX Risk & Volatility")]
    else:
        tabs = [("prices", "Historical Quotes"), ("returns", "Quote Changes"),
                ("indicators", "Available Indicators"), ("risk", "Risk & Volatility")]
    return tabs + [("market", "Market Statistics & Correlations")]


def make_analysis_tabs(asset_class, instrument_type):
    return [dcc.Tab(label=label, value=value, className="custom-tab",
                    selected_className="custom-tab--selected")
            for value, label in analysis_tabs(asset_class, instrument_type)]


def instrument_options(instruments, starred) -> list:
    """Dropdown entries; a leading star marks the instruments in the
    watchlist.
    """
    stars = set(starred or [])
    return [
        {"label": (f"{STAR_ON} " if row.ticker in stars else "")
         + f"{'[Index] ' if row.is_benchmark else ''}{row.name} ({row.ticker})",
         "value": row.ticker}
        for row in instruments.itertuples()
    ]


@callback(
    Output("market-page", "children"),
    Input("selected-market", "data"),
    Input("view-mode", "data"),
    State("watchlist-data", "data"),
    State("nav-request", "data"),
)
def render_market_page(market_code, mode, starred, nav_request):
    """Securities listed on the selected exchange, plus the analysis
    area.
    """
    if not market_code:
        if mode == "watchlist":
            return html.Div(
                "Choose one of your starred instruments on the left to open its analysis.",
                style=style.EMPTY_STATE,
            )
        return []

    instruments = repository.list_instruments(market_code, include_benchmark=True)
    if instruments.empty:
        return html.Div(
            "This market is in the catalogue. No instruments are available yet "
            "from the configured provider; no fabricated data are displayed.",
            style=style.EMPTY_STATE,
        )

    options = instrument_options(instruments, starred)
    securities = instruments[instruments["is_benchmark"] == 0]
    default_value = securities.iloc[0]["ticker"] if not securities.empty else instruments.iloc[0]["ticker"]

    # A click in the watchlist asks for one specific instrument. nav-
    # request is resolved before selected-market changes, so it is
    # current here; the ticker is honoured only if it really belongs to
    # the market being drawn.
    requested = (nav_request or {}).get("ticker")
    if requested and requested in set(instruments["ticker"]):
        default_value = requested

    asset_class = market_asset_class(market_code)
    instrument_type = instruments.loc[instruments["ticker"]
                                      == default_value, "instrument_type"].iloc[0]
    # Filters, tabs and charts now use the same normal page scroll.
    return html.Div(
        className="mfe-market-layout",
        children=[
            html.Div(
                className="mfe-market-controls",
                children=[
                    html.Div(
                        style=style.PANEL,
                        children=[
                            html.H3("Listed instruments", style=style.PANEL_TITLE),
                            html.Div(
                                style=style.TOOLBAR,
                                children=[
                                    html.Div(
                                        [
                                            html.Label("Search instruments",
                                                       style=style.NAV_CHIP_LABEL),
                                            dcc.Dropdown(
                                                id="instrument",
                                                options=options,
                                                value=default_value,
                                                clearable=False,
                                                searchable=True,
                                                placeholder="Enter a name or ticker...",
                                                style={"width": "380px", "maxWidth": "100%"},
                                            ),
                                        ]
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Period", style=style.NAV_CHIP_LABEL),
                                            dmc.DatePickerInput(
                                                id="period",
                                                type="range",
                                                value=[date(2020, 1, 1).isoformat(),
                                                       date.today().isoformat()],
                                                valueFormat="DD/MM/YYYY",
                                                firstDayOfWeek=1,
                                                maxLevel="decade",
                                                numberOfColumns=1,
                                                clearable=False,
                                                placeholder="Select a date range...",
                                                className="mfe-period-picker",
                                                popoverProps={
                                                    "position": "bottom-start",
                                                    "withinPortal": True,
                                                    "zIndex": 3000,
                                                },
                                                styles={
                                                    "input": {
                                                        "backgroundColor": style.COLORS["bg_panel"],
                                                        "color": style.COLORS["text"],
                                                        "border": f"1px solid {style.COLORS['border']}",
                                                        "minHeight": "42px",
                                                        "fontFamily": style.FONT_STACK,
                                                    },
                                                    "dropdown": {
                                                        "backgroundColor": style.COLORS["bg_panel"],
                                                        "color": style.COLORS["text"],
                                                        "border": f"1px solid {style.COLORS['border']}",
                                                    },
                                                },
                                            ),
                                        ]
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Data source", style=style.NAV_CHIP_LABEL),
                                            dcc.Dropdown(
                                                id="data-source",
                                                options=[
                                                    {"label": "Auto (Yahoo / Mock)",
                                                     "value": "auto"},
                                                    {"label": "Real data only", "value": "yahoo"},
                                                    {"label": "Simulated data only", "value": "mock"},
                                                ],
                                                value="auto",
                                                clearable=False,
                                                style={"width": "205px"},
                                            ),
                                        ]
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Frequency", style=style.NAV_CHIP_LABEL),
                                            dcc.Dropdown(
                                                id="frequency",
                                                options=[
                                                    {"label": "Daily", "value": "D"},
                                                    {"label": "Weekly", "value": "W"},
                                                    {"label": "Monthly", "value": "ME"},
                                                    {"label": "Annual", "value": "YE"},
                                                ],
                                                value="D",
                                                clearable=False,
                                                style={"width": "170px"},
                                            ),
                                        ]
                                    ),
                                    # Star and export are actions, not
                                    # filters: they sit together at the
                                    # right edge.
                                    html.Div(
                                        className="mfe-toolbar-right",
                                        children=[
                                            # The spinner fills the gap
                                            # between the filters and the
                                            # actions while render_tab
                                            # rebuilds the charts below.
                                            dcc.Loading(
                                                type="circle",
                                                color=style.COLORS["star"],
                                                delay_show=100,
                                                children=html.Div(
                                                    id="tab-busy",
                                                    style={"width": "26px", "height": "26px"},
                                                ),
                                            ),
                                            html.Div(
                                                [
                                                    html.Label("Watchlist",
                                                               style=style.STAR_LABEL),
                                                    html.Button(
                                                        STAR_OFF,
                                                        id="watchlist-star",
                                                        n_clicks=0,
                                                        className="mfe-star",
                                                        title="Add or remove this instrument"
                                                              " from your watchlist",
                                                    ),
                                                ]
                                            ),
                                            # One workbook holding every dataset of
                                            # the tab, one sheet per chart.
                                            html.Div(
                                                [
                                                    html.Label("Data",
                                                               style=style.NAV_CHIP_LABEL),
                                                    html.Button(
                                                        "Export all",
                                                        id="export-all",
                                                        n_clicks=0,
                                                        className="mfe-export-all",
                                                        title="Download every chart of this"
                                                              " tab in one Excel file",
                                                    ),
                                                ]
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                        ],
                    ),
                    dcc.Tabs(
                        id="tabs",
                        value="prices",
                        parent_className="custom-tabs",
                        className="custom-tabs",
                        mobile_breakpoint=0,
                        children=make_analysis_tabs(asset_class, instrument_type),
                    ),
                ],
            ),
            html.Div(id="tab-content", className="mfe-market-content"),
        ],
    )


@callback(
    Output("tabs", "children"), Output("tabs", "value"),
    Input("instrument", "value"), State("selected-market", "data"),
    State("tabs", "value"), prevent_initial_call=True,
)
def update_analysis_tabs(ticker, market_code, current_tab):
    """Preserve the active analysis when applicable; otherwise reset to
    prices.
    """
    if not ticker or not market_code:
        return no_update, no_update
    info = repository.get_instrument(ticker)
    asset_class = market_asset_class(market_code)
    instrument_type = info.get("instrument_type", "UNKNOWN")
    valid = {value for value, _ in analysis_tabs(asset_class, instrument_type)}
    return make_analysis_tabs(
        asset_class, instrument_type), (current_tab if current_tab in valid else "prices")


# ---------------------------------------------------------------------------
# Presentation helpers
# ---------------------------------------------------------------------------


def _format_metric(key: str, value) -> str:
    if value is None or (isinstance(value, float) and value != value):
        return "N/A"
    # Some summaries carry text or an already formatted figure.
    if isinstance(value, str):
        return value
    if key == "Observations" or key == "Number of instruments":
        return f"{value:,.0f}"
    if any(word in key for word in ("Sharpe", "Sortino", "Beta", "Calmar",
                                    "R-squared", "Information ratio",
                                    "Skewness", "kurtosis")):
        return f"{value:.2f}"
    if "(%)" in key:
        return f"{value:.2f}%"
    if "(bps)" in key or "(price units)" in key:
        return f"{value:,.2f}"
    return f"{value:.2%}"


def _tiles(values: dict) -> html.Div:
    return html.Div(
        style=style.TILE_ROW,
        children=[
            html.Div(
                style=style.TILE,
                children=[
                    html.Div(key, style=style.TILE_LABEL),
                    html.Div(_format_metric(key, value), style=style.TILE_VALUE),
                ],
            )
            for key, value in values.items()
        ],
    )


def _table(frame: pd.DataFrame) -> dash_table.DataTable:
    return dash_table.DataTable(
        data=frame.round(2).to_dict("records"),
        columns=[{"name": c, "id": c} for c in frame.columns],
        # Wide tables scroll inside the panel instead of spilling out of
        # it.
        style_table=style.TABLE_WRAPPER,
        style_cell=style.TABLE_CELL,
        style_header=style.TABLE_HEADER,
        style_cell_conditional=[style.TABLE_CELL_LEFT],
        style_as_list_view=True,
        sort_action="native",
        page_size=15,
    )


def _panel(title: str, *children) -> html.Div:
    return html.Div(style=style.PANEL, children=[
                    html.H3(title, style=style.PANEL_TITLE), *children])


def _chart(title: str, figure, key: str, *, height: int = 380,
           show_legend: bool = True, rangeslider: bool = False) -> html.Div:
    """Chart panel carrying its own full-screen and Excel-export
    controls.

    key identifies the dataset behind the chart: the export
    callback asks collect_tab_data for the same frame that
    produced the figure, so the downloaded numbers are always the
    plotted numbers.
    """
    return html.Div(
        className="mfe-chart-panel",
        style=style.PANEL,
        children=[
            html.Div(
                style=style.PANEL_HEAD,
                children=[
                    html.H3(title, style=style.PANEL_TITLE_INLINE),
                    html.Div(
                        style=style.CHART_TOOLS,
                        children=[
                            # Handled by assets/chart_tools.js, not by a
                            # Dash callback: the browser Fullscreen API
                            # needs the element itself, which only the
                            # client can reach.
                            html.Button(
                                "Full screen",
                                className="mfe-chart-tool mfe-chart-fullscreen",
                                n_clicks=0,
                                title="Show this chart full screen",
                            ),
                            html.Button(
                                "Export",
                                id={"type": "chart-export", "key": key},
                                className="mfe-chart-tool",
                                n_clicks=0,
                                title="Download the data behind this chart as an Excel file",
                            ),
                        ],
                    ),
                ],
            ),
            dcc.Graph(
                figure=style.style_figure(figure, height, show_legend, rangeslider=rangeslider),
                config=style.GRAPH_CONFIG,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Frequency handling
# ---------------------------------------------------------------------------


# Above this many observations a bar chart has fewer pixels than bars
# and turns into a solid block; those charts switch to a line or area
# instead.
DENSE_POINTS = 500

# Bars on a categorical axis fill their whole slot by default, which
# looks heavy for a handful of payments.
BAR_WIDTH = 0.45

# Pandas offset aliases as the user sees them in the Frequency menu.
FREQUENCY_LABELS = {"D": "daily", "W": "weekly", "ME": "monthly", "YE": "annual"}


def frequency_label(frequency: str) -> str:
    return FREQUENCY_LABELS.get(frequency or "D", "daily")


def _resample_prices(frame: pd.DataFrame, frequency: str) -> pd.DataFrame:
    """Aggregate OHLCV observations to the selected frequency.

    Daily leaves the frame untouched. Open is the first quote of the
    period, high and low are the extremes, close and adjusted close the
    last quote, and volume is the total traded over the period.
    """
    if frequency in (None, "", "D") or frame.empty:
        return frame
    rules = {"open": "first", "high": "max", "low": "min",
             "close": "last", "adj_close": "last", "volume": "sum"}
    applicable = {column: rule for column, rule in rules.items() if column in frame.columns}
    resampled = frame.resample(frequency).agg(applicable).dropna(subset=["close"])
    # Summing an all-missing volume column yields zeros, which would
    # wrongly suggest that no trading occurred rather than that volume
    # is unavailable.
    if "volume" in frame.columns and not frame["volume"].notna().any():
        resampled["volume"] = float("nan")
    return resampled


def _close_series(frame: pd.DataFrame) -> pd.Series:
    """Adjusted close where distributions apply, raw close otherwise."""
    return pd.to_numeric(frame["adj_close"], errors="coerce").fillna(
        pd.to_numeric(frame["close"], errors="coerce"))


# ---------------------------------------------------------------------------
# Yield curve
# ---------------------------------------------------------------------------


def _maturity_label(years: float) -> str:
    return f"{round(years * 12)}M" if years < 1 else f"{years:g}Y"


def yield_curve_frame(market_code, start, end, source) -> pd.DataFrame:
    """Quoted yield by maturity, at both ends of the selected period.

    The curve is read across instruments on one date, not along time for
    one instrument, so it needs the maturity of each series. That is
    catalogue metadata rather than anything the provider reports.
    """
    catalogue = repository.list_instruments(market_code, source=source)
    maturities = {row.name: YIELD_MATURITIES[row.ticker]
                  for row in catalogue.itertuples() if row.ticker in YIELD_MATURITIES}
    if len(maturities) < 2:
        return pd.DataFrame()

    closes = repository.get_market_closes(market_code, start, end, source=source)
    columns = [column for column in closes.columns if column in maturities]
    if closes.empty or len(columns) < 2:
        return pd.DataFrame()
    frame = closes[columns].dropna(how="all")
    if frame.empty:
        return pd.DataFrame()

    records = []
    for label, when in (("Start of period", frame.index[0]),
                        ("End of period", frame.index[-1])):
        for column in columns:
            value = frame.loc[when, column]
            if pd.notna(value):
                records.append({"Observation": label,
                                "Date": when.date().isoformat(),
                                "Maturity (years)": maturities[column],
                                "Instrument": column,
                                "Yield (%)": float(value)})
    return pd.DataFrame(records).sort_values(["Observation", "Maturity (years)"],
                                             ascending=[False, True], ignore_index=True)


def curve_summary(curve: pd.DataFrame) -> dict:
    """Headline numbers of the most recent curve: ends, slope and
    shape.
    """
    latest = curve[curve["Observation"] == "End of period"]
    if latest.empty:
        return {}
    short, long = latest.iloc[0], latest.iloc[-1]
    slope = (long["Yield (%)"] - short["Yield (%)"]) * 100
    return {
        f"{_maturity_label(short['Maturity (years)'])} yield": f"{short['Yield (%)']:.2f}%",
        f"{_maturity_label(long['Maturity (years)'])} yield": f"{long['Yield (%)']:.2f}%",
        "Slope": f"{slope:,.0f} bp",
        "Shape": "Inverted" if slope < 0 else "Upward sloping",
        "Observation date": str(latest["Date"].iloc[0]),
    }


# ---------------------------------------------------------------------------
# Tab data: one source of truth for both the charts and the Excel export
# ---------------------------------------------------------------------------


def _named(series: pd.Series, column: str, index_name: str = "Date") -> pd.DataFrame:
    """Turn a plotted series into an exportable two-column frame."""
    frame = series.rename(column).to_frame()
    frame.index.name = index_name
    return frame.reset_index()


def collect_tab_data(tab, ticker, start, end, frequency, source, market_code) -> dict:
    """Datasets behind the current tab, keyed by the label shown on the
    panel.

    Keys double as Excel sheet names, so they stay under 31 characters
    and contain none of the characters Excel forbids in a sheet name.
    """
    datasets: dict[str, pd.DataFrame] = {}

    if tab == "market":
        closes = repository.get_market_closes(market_code, start, end, source=source)
        if closes.empty:
            return datasets
        catalogue = repository.list_instruments(market_code, source=source)
        types = dict(zip(catalogue["name"], catalogue["instrument_type"]))
        rebased = pd.DataFrame(
            {name: metrics.cumulative_return(closes[name])
             for name in closes.columns
             if metrics.analysis_mode(closes[name], types.get(name, "UNKNOWN")) in {"log", "simple"}}
        ).dropna(axis=1, how="all")
        aggregates = metrics.market_aggregates(closes, instrument_types=types)
        if aggregates:
            datasets["Aggregate indicators"] = pd.DataFrame(
                [{"Indicator": k, "Value": v} for k, v in aggregates.items()])
        if not rebased.empty:
            frame = rebased.copy()
            frame.index.name = "Date"
            datasets["Comparative performance"] = frame.reset_index()
        datasets["Cross-sectional statistics"] = metrics.market_statistics(
            closes, instrument_types=types)
        correlation = metrics.correlation_matrix(closes, instrument_types=types)
        correlation.index.name = "Instrument"
        datasets["Correlation of changes"] = correlation.reset_index()
        return datasets

    if not ticker:
        return datasets

    daily = repository.get_prices(ticker, start, end, source=source)
    info = repository.get_instrument(ticker, source=source)
    instrument_type = info.get("instrument_type", "UNKNOWN")

    if tab == "curve":
        curve = yield_curve_frame(market_code, start, end, source)
        if not curve.empty:
            datasets["Yield curve"] = curve
        return datasets

    if tab == "indicators":
        snapshot = repository.get_snapshot(ticker, source=source)
        datasets["Latest indicators"] = pd.DataFrame(
            [{"Indicator": key.replace("_", " ").title(), "Value": value}
             for key, value in snapshot.items() if key != "ticker" and value is not None],
            columns=["Indicator", "Value"])
        return datasets

    if tab == "dividends":
        dividends = repository.get_dividends(ticker, source=source)
        dividends = dividends[(dividends["date"] >= pd.Timestamp(start))
                              & (dividends["date"] <= pd.Timestamp(end))]
        if dividends.empty:
            return datasets
        datasets["Distributions"] = dividends.rename(
            columns={"date": "Payment date", "amount": "Amount per share"})
        totals = dividends.assign(year=dividends["date"].dt.year).groupby(
            "year", as_index=False)["amount"].sum()
        datasets["Annual totals"] = totals.rename(
            columns={"year": "Year", "amount": "Total per share"})
        return datasets

    if daily.empty:
        return datasets

    if tab == "prices":
        view = _resample_prices(daily, frequency)
        close = _close_series(view)
        datasets["Price history"] = _named(close, "Price")
        rebased = metrics.cumulative_return(close)
        if rebased.notna().any():
            datasets["Rebased series"] = _named(rebased, "Base 100")
        ohlc = view.dropna(subset=["open", "high", "low", "close"])
        if not ohlc.empty:
            frame = ohlc[["open", "high", "low", "close"]].copy()
            frame.columns = ["Open", "High", "Low", "Close"]
            frame.index.name = "Date"
            datasets["OHLC"] = frame.reset_index()
        if view["volume"].notna().any():
            datasets["Volume"] = _named(view["volume"], "Volume")
        return datasets

    if tab == "returns":
        close = _close_series(daily)
        changes = metrics.resample_returns(close, frequency, instrument_type=instrument_type)
        scaled = changes * metrics.display_scale(metrics.analysis_mode(close, instrument_type))
        datasets["Changes"] = _named(scaled, "Change")
        cumulative = metrics.cumulative_return(close)
        if cumulative.notna().any():
            datasets["Cumulative performance"] = _named(cumulative, "Base 100")
        # The histogram plots bin counts, not the series itself:
        # exporting the bins is what reproduces that chart.
        if len(scaled) > 1:
            counts = pd.cut(scaled, bins=60).value_counts().sort_index()
            datasets["Distribution"] = pd.DataFrame({
                "Lower bound": [interval.left for interval in counts.index],
                "Upper bound": [interval.right for interval in counts.index],
                "Observations": counts.to_numpy(),
            })
        return datasets

    if tab == "risk":
        close = _close_series(daily)
        benchmark = pd.Series(dtype=float)
        catalogue = repository.list_instruments(market_code, include_benchmark=True, source=source)
        benchmarks = catalogue[catalogue["is_benchmark"] == 1]
        if instrument_type in metrics.INVESTMENT_TYPES and not benchmarks.empty:
            reference = repository.get_prices(
                benchmarks.iloc[0]["ticker"], start, end, source=source)
            if not reference.empty:
                benchmark = _close_series(reference)
        summary = metrics.summary(close, benchmark, instrument_type=instrument_type)
        datasets["Risk indicators"] = pd.DataFrame(
            [{"Indicator": k, "Value": v} for k, v in summary.items()])
        if instrument_type in metrics.INVESTMENT_TYPES:
            datasets["Drawdown"] = _named(metrics.drawdown_series(close) * 100, "Drawdown %")
        scale = metrics.display_scale(metrics.analysis_mode(close, instrument_type))
        rolling = metrics.rolling_volatility(close, instrument_type=instrument_type) * scale
        datasets["Rolling volatility"] = _named(rolling.dropna(), "Annualised volatility")
        return datasets

    return datasets


# ---------------------------------------------------------------------------
# Excel export
# ---------------------------------------------------------------------------


def _safe_name(text: str) -> str:
    keep = [character for character in str(text) if character.isalnum() or character in " _-"]
    return ("".join(keep).strip() or "data")[:31]


def _workbook(datasets: dict, path) -> None:
    """One sheet per dataset, in the order the charts appear on the
    page.
    """
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, frame in datasets.items():
            frame.to_excel(writer, sheet_name=_safe_name(name), index=False)


@callback(
    Output("chart-download", "data"),
    Input({"type": "chart-export", "key": ALL}, "n_clicks"),
    Input("export-all", "n_clicks"),
    State("tabs", "value"),
    State("instrument", "value"),
    State("period", "value"),
    State("frequency", "value"),
    State("data-source", "value"),
    State("selected-market", "data"),
    prevent_initial_call=True,
)
def export_chart_data(_chart_clicks, _all_clicks, tab, ticker, period, frequency,
                      data_source, market_code):
    """Single chart or the whole tab, depending on which button was
    pressed.
    """
    trigger = ctx.triggered_id
    if not ctx.triggered or not ctx.triggered[0].get("value"):
        return no_update
    if not market_code or not isinstance(period, (list, tuple)) or len(
            period) != 2 or not all(period):
        return no_update

    start, end = period
    source = _resolve_source(data_source, tab, ticker)
    datasets = collect_tab_data(tab, ticker, start, end, frequency, source, market_code)
    if not datasets:
        return no_update

    label = _safe_name(ticker or market_code)
    if trigger == "export-all":
        selection, suffix = datasets, f"{label}_all_metrics_{frequency_label(frequency)}"
    else:
        key = trigger.get("key") if isinstance(trigger, dict) else None
        if key not in datasets:
            return no_update
        selection, suffix = {key: datasets[key]}, f"{label}_{_safe_name(key)}"

    return dcc.send_bytes(lambda stream: _workbook(selection, stream), f"{suffix}.xlsx")


# ---------------------------------------------------------------------------
# Analysis tabs
# ---------------------------------------------------------------------------


def _resolve_source(data_source, tab, ticker):
    """Auto never mixes sources in a market-level comparison. A single
    instrument uses mock only when no real price history exists at all.
    """
    source = data_source or "auto"
    if source == "auto":
        return "yahoo" if tab == "market" or not ticker else repository.source_for_ticker(ticker)
    return source


@callback(
    Output("tab-content", "children"),
    Output("tab-busy", "children"),
    Input("tabs", "value"),
    Input("instrument", "value"),
    Input("period", "value"),
    Input("frequency", "value"),
    Input("data-source", "value"),
    State("selected-market", "data"),
)
def render_tab(tab, ticker, period, frequency, data_source, market_code):
    """Thin wrapper around build_tab_content.

    tab-busy is the second output purely so that it sits inside the
    dcc.Loading next to Export all: the spinner is shown for exactly as
    long as this callback runs, which is the time the charts below are
    stale.
    """
    return build_tab_content(tab, ticker, period, frequency, data_source, market_code), ""


def build_tab_content(tab, ticker, period, frequency, data_source, market_code):
    if not market_code:
        return []

    # Mantine's range value is a pair of YYYY-MM-DD strings. While the
    # user is choosing the second date, avoid querying SQLite with an
    # incomplete range.
    if not isinstance(period, (list, tuple)) or len(period) != 2 or not all(period):
        return html.Div(
            "Select both a start date and an end date.",
            style=style.EMPTY_STATE,
        )
    start, end = period
    if start > end:
        return html.Div("The end date precedes the start date.", style=style.EMPTY_STATE)

    source = _resolve_source(data_source, tab, ticker)
    if not repository.source_available(source):
        return html.Div("Database unavailable. Run the data manager to create it.",
                        style=style.EMPTY_STATE)
    # The only notice kept on the page: synthetic observations must
    # never be mistaken for market data. Real-data pages carry no
    # banner.
    warnings = ([html.Div("WARNING: SIMULATED DATA (MockProvider) - not actual market prices",
                          style={**style.EMPTY_STATE, "fontWeight": "bold"})]
                if source == "mock" else [])

    if tab == "market":
        closes = repository.get_market_closes(market_code, start, end, source=source)
        if closes.empty:
            return html.Div(
                warnings + [html.Div("No data in the selected period.", style=style.EMPTY_STATE)])

        catalogue = repository.list_instruments(market_code, source=source)
        instrument_types = dict(zip(catalogue["name"], catalogue["instrument_type"]))
        # Only strictly positive quote series can be rebased
        # meaningfully.
        rebased = pd.DataFrame({name: metrics.cumulative_return(closes[name])
                                for name in closes.columns
                                if metrics.analysis_mode(closes[name], instrument_types.get(name, "UNKNOWN"))
                                in {"log", "simple"}}).dropna(axis=1, how="all")
        heatmap = px.imshow(
            metrics.correlation_matrix(closes, instrument_types=instrument_types),
            text_auto=".2f",
            color_continuous_scale=style.CORRELATION_SCALE,
            zmin=-1,
            zmax=1,
            aspect="auto",
        )
        heatmap.update_traces(textfont={"color": style.COLORS["text"]})

        blocks = list(warnings)
        blocks.append(_panel("Aggregate market indicators",
                             _tiles(metrics.market_aggregates(closes, instrument_types=instrument_types))))
        if not rebased.empty:
            blocks.append(_chart("Comparative quote series (base 100)", px.line(rebased),
                                 "Comparative performance", height=400, rangeslider=True))
        else:
            blocks.append(_panel("Comparative quote series (base 100)",
                                 html.Div("No eligible positive-price series.", style=style.EMPTY_STATE)))
        blocks.append(_panel("Cross-sectional statistics",
                             _table(metrics.market_statistics(closes, instrument_types=instrument_types))))
        blocks.append(_chart("Correlation of daily changes", heatmap, "Correlation of changes",
                             height=400, show_legend=False))
        return html.Div(blocks)

    if not ticker:
        return html.Div("Select an instrument.", style=style.EMPTY_STATE)

    prices = repository.get_prices(ticker, start, end, source=source)
    if prices.empty and tab in {"prices", "returns", "risk"}:
        return html.Div(
            warnings + [html.Div("No data in the selected period.", style=style.EMPTY_STATE)])

    info = repository.get_instrument(ticker, source=source)
    instrument_type = info.get("instrument_type", "UNKNOWN")
    close = _close_series(prices)
    mode = metrics.analysis_mode(close, instrument_type)
    scale = metrics.display_scale(mode)
    change_label = metrics.change_label(mode)

    valid_tabs = dict(analysis_tabs(market_asset_class(market_code), instrument_type))
    if tab not in valid_tabs:
        return html.Div(
            warnings + [html.Div("Select an available analysis tab.", style=style.EMPTY_STATE)])

    if tab == "dividends":
        dividends = repository.get_dividends(ticker, source=source)
        dividends = dividends[(dividends["date"] >= pd.Timestamp(start))
                              & (dividends["date"] <= pd.Timestamp(end))]
        heading = "Dividend payments" if instrument_type == "STOCK" else "Fund distributions"
        if dividends.empty:
            return html.Div(warnings + [_panel(heading, html.Div(
                "No distribution records available in the selected period. Missing data do not establish that no payments occurred.",
                style=style.EMPTY_STATE))])
        # A categorical axis puts one slim bar on each payment date and
        # drops the empty months in between, which a date axis would
        # otherwise stretch across.
        payments = dividends.assign(label=dividends["date"].dt.strftime("%b %Y"))
        bars = px.bar(payments, x="label", y="amount",
                      labels={"label": "Payment date", "amount": "Amount per share / unit"})
        bars.update_traces(marker_color=style.COLORS["blue"], width=BAR_WIDTH)
        bars.update_xaxes(type="category")

        totals = dividends.assign(year=dividends["date"].dt.year.astype(str)).groupby(
            "year", as_index=False)["amount"].sum()
        yearly = px.bar(totals, x="year", y="amount",
                        labels={"year": "Year", "amount": "Total per share / unit"})
        yearly.update_traces(marker_color=style.COLORS["accent"], width=BAR_WIDTH)
        # Years as text, otherwise Plotly renders them as "2,024".
        yearly.update_xaxes(type="category")

        overview = pd.DataFrame([{"Recorded payments": len(dividends),
                                  "Total recorded amount per share / unit": dividends["amount"].sum()}])
        return html.Div(warnings + [
            _panel("Distribution summary", _table(overview)),
            _chart(heading, bars, "Distributions", height=320, show_legend=False),
            _chart("Annual distribution totals", yearly, "Annual totals",
                   height=300, show_legend=False)])

    if tab == "indicators":
        snapshot = repository.get_snapshot(ticker, source=source)
        clean = {key.replace("_", " ").title(): (f"{value:.2%}" if key in {"dividend_yield", "expense_ratio", "implied_volatility"}
                                                 else f"{value:,.2f}")
                 for key, value in snapshot.items() if key not in {"ticker", "snapshot_at"} and value is not None}
        if not clean:
            return html.Div(warnings + [_panel("Latest available indicators", html.Div(
                "No applicable indicator snapshot is available from the selected data source.",
                style=style.EMPTY_STATE))])
        retrieved = str(snapshot.get("snapshot_at") or "Unknown")
        return html.Div(warnings + [
            _panel(f"Latest available indicators (snapshot retrieved: {retrieved})",
                   html.Div(style=style.TILE_ROW, children=[html.Div(style=style.TILE, children=[
                       html.Div(key, style=style.TILE_LABEL),
                       html.Div(value, style=style.TILE_VALUE)]) for key, value in clean.items()]))])

    if tab == "curve" and instrument_type == "BOND_YIELD":
        curve = yield_curve_frame(market_code, start, end, source)
        if curve.empty:
            return html.Div(warnings + [_panel("Yield curve", html.Div(
                "At least two maturities with data in the selected period are required.",
                style=style.EMPTY_STATE))])
        figure = px.line(curve, x="Maturity (years)", y="Yield (%)",
                         color="Observation", markers=True)
        figure.update_xaxes(type="log", tickvals=sorted(set(curve["Maturity (years)"])),
                            ticktext=[_maturity_label(value)
                                      for value in sorted(set(curve["Maturity (years)"]))])
        latest = curve[curve["Observation"] == curve["Observation"].iloc[-1]]
        return html.Div(warnings + [
            _panel("Curve shape", _tiles(curve_summary(curve)),
                   html.Div("Slope is the long maturity minus the short one, in basis "
                            "points. A negative slope is an inverted curve.",
                            style=style.EMPTY_STATE)),
            _chart(f"Yield by maturity ({latest['Date'].iloc[0]} vs start of period)",
                   figure, "Yield curve", height=400),
            _panel("Observed yields", _table(curve))])

    if tab == "curve":
        return html.Div(warnings + [
            _panel("Futures term structure and market regime", html.Div(
                "Not available in the current catalogue. A futures curve requires prices for individual contracts on the same underlying and observation date, with different known maturities. "
                "A generic futures series (=F) cannot establish contango or backwardation.", style=style.EMPTY_STATE)),
            _panel("Roll yield", html.Div(
                "Not available: historical contract-level prices and a documented rollover strategy are required. No roll yield is inferred from generic futures prices.", style=style.EMPTY_STATE))])

    if tab == "prices":
        # Daily, weekly, monthly or annual aggregation of the same
        # observations.
        view = _resample_prices(prices, frequency)
        view_close = _close_series(view)
        blocks = list(warnings)
        blocks.append(_chart(
            "Historical yield (%)" if mode == "bps" else ("Historical prices (adjusted close where available)"
                                                          if instrument_type in metrics.INVESTMENT_TYPES else valid_tabs["prices"]),
            px.line(view_close), "Price history", show_legend=False, rangeslider=True))
        rebased = metrics.cumulative_return(view_close)
        if mode in {"log", "simple"} and rebased.notna().any():
            blocks.append(_chart("Rebased quote series (base 100)", px.area(rebased),
                                 "Rebased series", show_legend=False, rangeslider=True))
        raw = view.dropna(subset=["open", "high", "low", "close"])
        if mode != "bps" and not raw.empty:
            candles = go.Figure(go.Candlestick(x=raw.index, open=raw["open"], high=raw["high"],
                                               low=raw["low"], close=raw["close"]))
            blocks.append(_chart("Daily OHLC (unadjusted)" if frequency in (None, "", "D") else "Aggregated OHLC (unadjusted)",
                                 candles, "OHLC", show_legend=False, rangeslider=True))
        if view["volume"].notna().any():
            # More observations than available pixels turns a bar chart
            # into a solid block whatever colour it is drawn in. Past
            # that density the same series is shown as a filled area,
            # which stays readable; the bars come back as soon as the
            # aggregation makes them countable.
            volume_series = view["volume"]
            if len(volume_series) > DENSE_POINTS:
                volume = px.area(volume_series)
                volume.update_traces(line_color=style.COLORS["dense"],
                                     fillcolor="rgba(240,138,60,0.30)")
            else:
                volume = px.bar(volume_series)
                volume.update_traces(marker_color=style.COLORS["dense"],
                                     marker_line_width=0)
            blocks.append(_chart("Reported trading volume", volume, "Volume",
                                 show_legend=False, rangeslider=True))
        if instrument_type == "FUTURE_CONTINUOUS":
            blocks.append(html.Div("Generic futures series: individual expiries and historical roll data are not available. "
                                   "Term structure, contango/backwardation and roll yield cannot be inferred from this series.",
                                   style=style.EMPTY_STATE))
        return html.Div(blocks)

    if tab == "returns":
        returns = metrics.resample_returns(close, frequency, instrument_type=instrument_type)
        bars = px.bar(returns * scale)
        # Changes keep their bars: the sign of each observation is the
        # point of the chart, and an area would hide it. Amber at least
        # stays legible where daily bars are narrower than a pixel.
        bars.update_traces(marker_color=style.COLORS["dense"], marker_line_width=0)
        histogram = px.histogram(returns * scale, nbins=60)
        histogram.update_traces(marker_color=style.COLORS["blue"])

        blocks = list(warnings)
        # Shape of the distribution: the two numbers a standard deviation
        # alone cannot show.
        blocks.append(_panel("Distribution shape", _tiles({
            "Skewness": metrics.skewness(returns),
            "Excess kurtosis": metrics.excess_kurtosis(returns),
            "Observations": len(returns)})))
        blocks.append(_chart(change_label, bars, "Changes", show_legend=False, rangeslider=True))
        # Cumulative growth only where the series is an investment path:
        # compounding a quote change or a yield would mean nothing.
        cumulative = metrics.cumulative_return(close)
        if mode in {"log", "simple"} and cumulative.notna().any():
            growth = px.area(cumulative)
            growth.update_traces(line_color=style.COLORS["positive"],
                                 fillcolor="rgba(53,201,154,0.16)")
            blocks.append(_chart("Cumulative performance (base 100)", growth,
                                 "Cumulative performance", show_legend=False, rangeslider=True))
        blocks.append(_chart("Distribution of changes", histogram, "Distribution",
                             height=320, show_legend=False))
        return html.Div(blocks)

    if tab != "risk":
        return html.Div("Select an analysis tab.", style=style.EMPTY_STATE)

    benchmark = pd.Series(dtype=float)
    catalogue = repository.list_instruments(market_code, include_benchmark=True, source=source)
    benchmarks = catalogue[catalogue["is_benchmark"] == 1]
    if instrument_type in metrics.INVESTMENT_TYPES and not benchmarks.empty:
        benchmark_prices = repository.get_prices(
            benchmarks.iloc[0]["ticker"], start, end, source=source)
        if not benchmark_prices.empty:
            benchmark = _close_series(benchmark_prices)

    rolling = px.line(metrics.rolling_volatility(close, instrument_type=instrument_type) * scale)
    indicators = metrics.summary(close, benchmark, instrument_type=instrument_type)
    if market_asset_class(market_code) == "fixed_income":
        # Reward-per-unit-of-risk ratios are reported for equity only.
        indicators = {key: value for key, value in indicators.items()
                      if key not in {"Sharpe ratio", "Sortino ratio"}}
    blocks = warnings + [_panel("Risk indicators", _tiles(indicators))]
    if instrument_type in metrics.INVESTMENT_TYPES:
        drawdown = px.area(metrics.drawdown_series(close) * 100)
        drawdown.update_traces(
            line_color=style.COLORS["negative"], fillcolor="rgba(255,100,112,0.18)")
        blocks.append(_chart("Drawdown (%)", drawdown, "Drawdown",
                      show_legend=False, rangeslider=True))
    unit = {"log": "%", "simple": "%", "bps": "bps", "difference": "price units"}[mode]
    blocks.append(_chart(f"60-observation rolling annualised volatility ({unit})", rolling,
                         "Rolling volatility", height=300, show_legend=False, rangeslider=True))
    return html.Div(blocks)


if __name__ == "__main__":
    # Local only: don't expose Flask's development server.
    # pubblica.
    app.run(host="127.0.0.1", port=8080, debug=False)
