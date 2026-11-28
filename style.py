"""Colours, component styles and the CSS served with the page."""

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

COLORS = {
    "bg": "#001A3E",  # deep navy from the MFE logo
    "bg_panel": "#0A2B50",  # panels and cards
    "bg_panel_alt": "#123B66",  # hover states and alternate surfaces
    "border": "#28547D",
    # Legacy keys retained so main.py does not need to change. Their
    # values now follow the blue-and-white logo palette.
    "blue": "#4DA3FF",  # primary blue accent
    "blue_soft": "#B8D2EA",  # pale blue for labels and highlights
    "text": "#F5F8FC",
    "text_muted": "#A7BCD2",
    "positive": "#35C99A",
    "negative": "#FF6470",
    "accent": "#69B7FF",
    # Pure yellow is reserved for the watchlist star so that a starred
    # instrument is never confused with a chart series.
    "star": "#FFC845",
    "star_dim": "#5E6E85",
    # Dense bar charts (daily volume over several years) draw thousands
    # of sub-pixel bars: pale blues blend into the background once
    # antialiased. Amber keeps them legible and stays clear of the
    # star's yellow.
    "dense": "#F08A3C",
}

# Ordered series colours for multi-line financial charts. No near-white
# entries: on this navy a dense white line reads as a grey smudge.
SERIES = [
    "#69B7FF",
    "#35C99A",
    "#F08A3C",
    "#4DA3FF",
    "#49D6D6",
    "#C77DFF",
    "#FF6470",
    "#8CA9D1",
]

FONT_STACK = "'IBM Plex Sans', 'Segoe UI', system-ui, sans-serif"
MONO_STACK = "'IBM Plex Mono', 'Consolas', monospace"


# ---------------------------------------------------------------------------
# Layout blocks
# ---------------------------------------------------------------------------

PAGE = {
    "backgroundColor": COLORS["bg"],
    "color": COLORS["text"],
    "fontFamily": FONT_STACK,
    "minHeight": "100vh",
    "padding": "0 0 48px 0",
}

HEADER = {
    "display": "flex",
    "alignItems": "center",
    # The logo is centred over the 248px sidebar below it and the titles
    # start where the breadcrumb does: 44 + 160 = 204, plus an 84px gap
    # lands on 288, which is the sidebar plus the main padding.
    "gap": "84px",
    "width": "100%",
    "boxSizing": "border-box",
    "minHeight": "210px",
    "padding": "22px 48px 22px 44px",
    "background": f"linear-gradient(90deg, {COLORS['bg_panel']} 0%, #06264A 60%, {COLORS['bg']} 100%)",
    "borderBottom": f"3px solid {COLORS['blue']}",
}

# The source logo is square: a fixed size keeps it large without
# distortion.
LOGO = {
    "height": "160px",
    "width": "160px",
    "objectFit": "contain",
    "flex": "0 0 auto",
}

TITLE = {
    "margin": 0,
    "fontSize": "36px",
    "fontWeight": 600,
    "letterSpacing": "0.5px",
}

SUBTITLE = {
    "margin": 0,
    "fontSize": "12px",
    "color": COLORS["blue_soft"],
    "letterSpacing": "1.8px",
    "textTransform": "uppercase",
}

STATUS_BAR = {
    "marginLeft": "auto",
    "fontFamily": MONO_STACK,
    "fontSize": "11px",
    "lineHeight": "1.6",
    "color": COLORS["text_muted"],
    "textAlign": "right",
    # Wide enough for each of the two lines to stay on one line.
    "maxWidth": "310px",
}

NAV_CHIP_LABEL = {
    "fontSize": "10px",
    "letterSpacing": "1.4px",
    "textTransform": "uppercase",
    "color": COLORS["blue_soft"],
    "marginBottom": "6px",
    "display": "block",
}

# The watchlist label is centred over its button, which is widened to the
# label's own width.
STAR_LABEL = {**NAV_CHIP_LABEL, "textAlign": "center"}

TOOLBAR = {
    "display": "flex",
    "gap": "20px",
    "flexWrap": "wrap",
    "alignItems": "flex-end",
    "marginBottom": "22px",
}

PANEL = {
    "backgroundColor": COLORS["bg_panel"],
    "border": f"1px solid {COLORS['border']}",
    "borderRadius": "4px",
    "padding": "18px 20px",
    "marginBottom": "20px",
}

PANEL_TITLE = {
    "margin": "0 0 14px 0",
    "fontSize": "12px",
    "letterSpacing": "1.4px",
    "textTransform": "uppercase",
    "color": COLORS["blue_soft"],
    "borderLeft": f"3px solid {COLORS['blue']}",
    "paddingLeft": "10px",
}

BREADCRUMB = {
    "fontFamily": MONO_STACK,
    "fontSize": "12px",
    "color": COLORS["text_muted"],
    "marginBottom": "16px",
}

EMPTY_STATE = {
    "color": COLORS["text_muted"],
    "fontSize": "14px",
    "padding": "28px",
    "textAlign": "center",
    "border": f"1px dashed {COLORS['border']}",
    "borderRadius": "4px",
}

# Key-figure tiles.
TILE_ROW = {"display": "flex", "gap": "14px", "flexWrap": "wrap"}

TILE = {
    "flex": "1 1 170px",
    "backgroundColor": COLORS["bg_panel_alt"],
    "border": f"1px solid {COLORS['border']}",
    "borderLeft": f"3px solid {COLORS['blue']}",
    "borderRadius": "3px",
    "padding": "12px 14px",
}

TILE_LABEL = {
    "fontSize": "10px",
    "letterSpacing": "1.1px",
    "textTransform": "uppercase",
    "color": COLORS["text_muted"],
}

TILE_VALUE = {"fontFamily": MONO_STACK, "fontSize": "19px", "marginTop": "4px"}

# Data tables.
TABLE_CELL = {
    "backgroundColor": COLORS["bg_panel"],
    "color": COLORS["text"],
    "border": f"1px solid {COLORS['border']}",
    "fontFamily": MONO_STACK,
    "fontSize": "12px",
    "padding": "8px 10px",
    "textAlign": "right",
}

TABLE_CELL_LEFT = {"if": {"column_id": "Instrument"},
                   "textAlign": "left", "fontFamily": FONT_STACK}

# Wide tables (cross-sectional statistics) scroll inside their panel
# instead of overflowing it. The panel itself never grows past the page
# width.
TABLE_WRAPPER = {"overflowX": "auto", "width": "100%", "maxWidth": "100%"}

TABLE_HEADER = {
    "backgroundColor": "#0a2039",
    "color": COLORS["blue_soft"],
    "border": f"1px solid {COLORS['border']}",
    "fontFamily": FONT_STACK,
    "fontSize": "11px",
    "letterSpacing": "0.8px",
    "textTransform": "uppercase",
    "fontWeight": 600,
    "textAlign": "right",
}

# Panel heading row: title on the left, per-chart tools on the right.
PANEL_HEAD = {
    "display": "flex",
    "alignItems": "center",
    "justifyContent": "space-between",
    "gap": "12px",
    "marginBottom": "14px",
}

# Same look as PANEL_TITLE without its own bottom margin, which the row
# owns.
PANEL_TITLE_INLINE = {
    "margin": 0,
    "fontSize": "12px",
    "letterSpacing": "1.4px",
    "textTransform": "uppercase",
    "color": COLORS["blue_soft"],
    "borderLeft": f"3px solid {COLORS['blue']}",
    "paddingLeft": "10px",
}

CHART_TOOLS = {"display": "flex", "gap": "6px", "flex": "0 0 auto"}

# Discreet credit line under the dashboard.
FOOTER = {
    "display": "flex",
    "justifyContent": "flex-end",
    "padding": "18px 48px 0 48px",
}

FOOTER_BOX = {
    "fontFamily": MONO_STACK,
    "fontSize": "10px",
    "color": "#52708F",
    "border": "1px solid #1C3E5E",
    "borderRadius": "3px",
    "padding": "6px 12px",
    "letterSpacing": "0.4px",
}


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------


# Correlation keeps the conventional diverging reading (blue negative,
# red positive) but zero fades into the panel instead of glaring white,
# which is what a standard RdBu scale produces on a dark background.
CORRELATION_SCALE = [
    [0.0, "#4DA3FF"],
    [0.25, "#2A5F93"],
    [0.5, COLORS["bg_panel"]],
    [0.75, "#8E3A50"],
    [1.0, COLORS["negative"]],
]

# Plotly's default toolbar is dark grey and disappears against the navy
# background. These values keep it readable without adding a second
# palette.
MODEBAR_COLOR = COLORS["blue_soft"]
MODEBAR_ACTIVE = COLORS["accent"]

# Candlesticks: the Plotly defaults outline each body in near-black,
# which is invisible on this background. Bodies and wicks use the
# palette instead.
CANDLE_UP = COLORS["positive"]
CANDLE_DOWN = COLORS["negative"]

# Only the controls the platform actually needs. The remaining buttons
# (pan, select, lasso, spikelines, hover switches) are removed.
GRAPH_CONFIG = {
    "displaylogo": False,
    "displayModeBar": True,
    "modeBarButtons": [["zoomIn2d", "zoomOut2d", "resetScale2d", "toImage"]],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}

# The globe keeps no toolbar at all.
MAP_CONFIG = {"displayModeBar": False, "scrollZoom": False, "displaylogo": False}


def style_figure(figure, height: int = 380, show_legend: bool = True, *,
                 rangeslider: bool = False):
    """Apply the house style to any Plotly figure. Called on every
    chart.

    Set rangeslider=True on time-series charts to add the date
    scrubber under the x axis. Histograms, heatmaps and category
    charts leave it off.
    """
    figure.update_layout(
        template="plotly_dark",
        paper_bgcolor=COLORS["bg_panel"],
        plot_bgcolor=COLORS["bg_panel"],
        font={"family": FONT_STACK, "color": COLORS["text"], "size": 12},
        margin={"l": 54, "r": 24, "t": 28, "b": 40},
        height=height,
        showlegend=show_legend,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02,
                "x": 0, "title": None, "font": {"size": 11}},
        hoverlabel={"bgcolor": "#0a2039", "font_size": 12, "font_family": MONO_STACK},
        colorway=SERIES,
        modebar={"bgcolor": "rgba(0,0,0,0)", "color": MODEBAR_COLOR,
                 "activecolor": MODEBAR_ACTIVE},
    )
    figure.update_xaxes(gridcolor=COLORS["border"], zeroline=False,
                        linecolor=COLORS["border"], title=None)
    figure.update_yaxes(gridcolor=COLORS["border"], zeroline=False,
                        linecolor=COLORS["border"], title=None)

    # Recolour any candlestick trace that reached this figure with
    # defaults.
    figure.update_traces(
        selector={"type": "candlestick"},
        increasing={"line": {"color": CANDLE_UP, "width": 1}, "fillcolor": CANDLE_UP},
        decreasing={"line": {"color": CANDLE_DOWN, "width": 1}, "fillcolor": CANDLE_DOWN},
    )

    # Colour bars (correlation heatmap) default to grey ticks and
    # outline.
    figure.update_coloraxes(
        colorbar={
            "outlinecolor": COLORS["border"],
            "tickcolor": COLORS["border"],
            "tickfont": {"color": COLORS["text"], "family": MONO_STACK, "size": 11},
        }
    )

    if rangeslider:
        figure.update_layout(
            xaxis={
                "rangeslider": {
                    "visible": True,
                    "thickness": 0.10,
                    "bgcolor": COLORS["bg"],
                    "bordercolor": COLORS["border"],
                    "borderwidth": 1,
                }
            },
            margin={"l": 54, "r": 24, "t": 28, "b": 26},
            height=height + 70,
        )
    return figure


def style_map(figure, region: str = "all"):
    """Orthographic globe with a region-aware initial viewpoint."""
    rotations = {
        "all": (-20, 12),
        "Europe": (12, 49),
        "North America": (-98, 38),
        "South America": (-60, -16),
        "Asia": (100, 30),
        "Africa": (18, 0),
        "Oceania": (135, -25),
        "Other": (-20, 12),
    }
    lon, lat = rotations.get(region, rotations["all"])
    figure.update_layout(
        paper_bgcolor=COLORS["bg_panel"],
        font={"family": FONT_STACK, "color": COLORS["text"]},
        margin={"l": 0, "r": 0, "t": 8, "b": 8},
        height=540,
        showlegend=False,
        geo={
            "scope": "world",
            "projection": {
                "type": "orthographic",
                "rotation": {"lon": lon, "lat": lat},
            },
            "bgcolor": COLORS["bg_panel"],
            "showland": True,
            "landcolor": "#183F68",
            "showocean": True,
            "oceancolor": "#052346",
            "showlakes": True,
            "lakecolor": "#052346",
            "showcoastlines": True,
            "coastlinecolor": "#5F89B2",
            "showcountries": True,
            "countrycolor": "#37638B",
            "showframe": False,
        },
    )
    return figure


# ---------------------------------------------------------------------------
# CSS that inline styles cannot reach (dropdown internals, scrollbars)
# ---------------------------------------------------------------------------

CSS = f"""
body {{ margin: 0; background-color: {COLORS['bg']}; }}

/* Dropdown closed state */
.Select-control, .Select--single > .Select-control {{
    background-color: {COLORS['bg_panel']} !important;
    border: 1px solid {COLORS['border']} !important;
    border-radius: 3px !important;
    color: {COLORS['text']} !important;
}}
.Select-value-label, .Select-placeholder, .Select--single > .Select-control
.Select-value .Select-value-label {{
    color: {COLORS['text']} !important;
}}
.Select-input > input {{ color: {COLORS['text']} !important; }}
.Select-arrow {{ border-color: {COLORS['blue']} transparent transparent !important; }}

/* Dropdown open state */
.Select-menu-outer {{
    background-color: {COLORS['bg_panel']} !important;
    border: 1px solid {COLORS['border']} !important;
    color: {COLORS['text']} !important;
}}
.VirtualizedSelectOption, .Select-option {{
    background-color: {COLORS['bg_panel']} !important;
    color: {COLORS['text']} !important;
}}
.VirtualizedSelectFocusedOption, .Select-option.is-focused {{
    background-color: {COLORS['bg_panel_alt']} !important;
    color: {COLORS['blue_soft']} !important;
}}

/* Tabs */
.custom-tabs {{ border-bottom: 1px solid {COLORS['border']} !important; }}
.custom-tab {{
    background-color: transparent !important;
    border: none !important;
    color: {COLORS['text_muted']} !important;
    font-size: 12px !important;
    letter-spacing: 1px !important;
    text-transform: uppercase !important;
    padding: 12px 20px !important;
}}
.custom-tab--selected {{
    color: {COLORS['blue_soft']} !important;
    border-bottom: 2px solid {COLORS['blue']} !important;
}}

/* Date picker */
.DateInput_input, .DateRangePickerInput {{
    background-color: {COLORS['bg_panel']} !important;
    color: {COLORS['text']} !important;
    border-color: {COLORS['border']} !important;
    font-size: 13px !important;
}}
.DateRangePickerInput_arrow_svg {{ fill: {COLORS['blue']} !important; }}

::-webkit-scrollbar {{ width: 10px; height: 10px; }}
::-webkit-scrollbar-track {{ background: {COLORS['bg']}; }}
::-webkit-scrollbar-thumb {{ background: {COLORS['border']}; border-radius: 5px; }}
"""


# Responsive website-style layout, sidebar and market discovery area.
CSS += f"""
.mfe-website-shell {{
    display: flex;
    align-items: stretch;
    width: 100%;
    max-width: 1800px;
    margin: 0 auto;
    min-height: calc(100vh - 210px);
}}
.mfe-sidebar {{
    flex: 0 0 248px;
    box-sizing: border-box;
    padding: 36px 18px 30px 26px;
    background: #07264A;
    border-right: 1px solid {COLORS['border']};
}}
.mfe-sidebar-eyebrow, .mfe-eyebrow {{
    color: {COLORS['blue_soft']};
    font-size: 10px;
    letter-spacing: 2px;
    font-weight: 600;
}}
.mfe-sidebar-title {{
    margin: 8px 0 26px;
    font-size: 20px;
    font-weight: 600;
}}
.mfe-asset-nav label {{
    display: flex !important;
    align-items: center;
    box-sizing: border-box;
    padding: 14px 12px;
    margin-bottom: 7px;
    font-size: 13px;
    border: 1px solid transparent;
    border-radius: 8px;
    cursor: pointer;
    color: {COLORS['text_muted']};
    transition: background-color .15s ease, border-color .15s ease;
}}
.mfe-asset-nav label:hover {{
    background: {COLORS['bg_panel_alt']};
    color: {COLORS['text']};
}}
.mfe-asset-nav label:has(input:checked) {{
    background: #19456F;
    border-color: {COLORS['blue']};
    color: {COLORS['text']};
    font-weight: 600;
}}
.mfe-asset-nav input {{
    position: absolute;
    opacity: 0;
    pointer-events: none;
}}
.mfe-asset-nav label:has(input:focus-visible) {{
    outline: 2px solid {COLORS['blue']};
    outline-offset: 2px;
}}
.mfe-sidebar-divider {{
    height: 1px;
    background: {COLORS['border']};
    margin: 24px 0;
}}
.mfe-sidebar-back {{
    width: 100%;
    padding: 12px;
    font-family: {FONT_STACK};
    font-size: 12px;
    font-weight: 600;
    border: 1px solid {COLORS['blue']};
    border-radius: 7px;
    background: transparent;
    color: {COLORS['text']};
    cursor: pointer;
}}
.mfe-sidebar-back:hover {{ background: #19456F; }}
.mfe-sidebar-help {{
    margin-top: 22px;
    font-size: 11px;
    line-height: 1.75;
    color: {COLORS['text_muted']};
}}
.mfe-main {{
    flex: 1 1 0;
    min-width: 0;
    padding: 32px 40px 60px;
}}
.mfe-explorer-intro {{ margin: 18px 0 24px; }}
.mfe-explorer-title {{
    margin: 8px 0 8px;
    font-size: 30px;
    font-weight: 600;
    letter-spacing: -.5px;
}}
.mfe-explorer-description {{
    font-size: 13px;
    line-height: 1.6;
    color: {COLORS['text_muted']};
    margin: 0;
}}
.mfe-filter-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 18px;
    margin: 0 0 20px;
}}
.mfe-filter-field {{
    min-width: 0;
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    background: {COLORS['bg_panel']};
    padding: 12px 14px;
}}
.mfe-filter-label {{
    display: block;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 1.1px;
    margin-bottom: 9px;
    color: {COLORS['blue_soft']};
}}
.mfe-globe-card {{
    background: {COLORS['bg_panel']};
    border: 1px solid {COLORS['border']};
    border-radius: 12px;
    overflow: hidden;
    padding: 20px 20px 12px;
}}
.mfe-globe-heading {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
}}
.mfe-globe-title {{ font-size: 15px; font-weight: 600; }}
.mfe-globe-hint, .mfe-globe-footer {{
    font-size: 11px;
    color: {COLORS['text_muted']};
}}
.mfe-globe-footer {{ margin: 0 0 8px; }}
.mfe-dropdown .Select-control {{ min-height: 37px; }}
@media (max-width: 940px) {{
    .mfe-website-shell {{ flex-direction: column; }}
    .mfe-sidebar {{
        flex: initial;
        border-right: 0;
        border-bottom: 1px solid {COLORS['border']};
        padding: 20px 24px;
    }}
    .mfe-asset-nav {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .mfe-asset-nav label {{ margin: 0; padding: 10px; }}
    .mfe-sidebar-help, .mfe-sidebar-divider {{ display: none; }}
    .mfe-sidebar-title {{ margin-bottom: 12px; }}
    .mfe-sidebar-back {{ width: auto; margin-top: 12px; }}
    .mfe-main {{ padding: 22px 24px 45px; }}
}}
@media (max-width: 620px) {{
    .mfe-filter-grid {{ grid-template-columns: 1fr; }}
    .mfe-explorer-title {{ font-size: 24px; }}
    .mfe-globe-card {{ padding: 12px; }}
}}
"""


# Semantic breadcrumb buttons: identical appearance to existing text,
# with a discreet hover / keyboard-focus treatment.
CSS += f"""
.mfe-breadcrumb-link {{
    padding: 0;
    margin: 0;
    border: none;
    border-radius: 2px;
    background: transparent;
    color: {COLORS['text_muted']};
    font: inherit;
    cursor: pointer;
    transition: color 160ms ease;
}}
.mfe-breadcrumb-link:hover {{
    color: {COLORS['accent']};
    text-decoration: underline;
    text-underline-offset: 4px;
}}
.mfe-breadcrumb-link:focus-visible {{
    outline: 2px solid {COLORS['accent']};
    outline-offset: 4px;
}}
.mfe-breadcrumb-separator {{
    margin: 0 11px;
    color: {COLORS['text_muted']};
    opacity: .75;
}}
.mfe-breadcrumb-current {{
    color: {COLORS['text']};
}}
"""


# DatePickerInput (Dash Mantine Components): match the MFE palette while
# retaining the built-in month / year / decade navigation.
CSS += f"""
.mfe-period-picker {{
    width: 310px;
    max-width: 100%;
    font-family: {FONT_STACK};
}}
.mfe-period-picker .mantine-DatePickerInput-input {{
    background-color: {COLORS['bg_panel']} !important;
    color: {COLORS['text']} !important;
    border: 1px solid {COLORS['border']} !important;
    border-radius: 6px;
    cursor: pointer;
}}
.mfe-period-picker .mantine-DatePickerInput-input:hover,
.mfe-period-picker .mantine-DatePickerInput-input:focus {{
    border-color: {COLORS['accent']} !important;
}}
.mfe-period-picker .mantine-DatePickerInput-placeholder {{
    color: {COLORS['text_muted']};
}}
.mfe-period-picker .mantine-DatePickerInput-section {{
    color: {COLORS['accent']};
}}
@media (max-width: 620px) {{
    .mfe-period-picker {{ width: 100%; }}
}}
"""


# ---------------------------------------------------------------------------
# Freeze only the header and asset-class sidebar; keep normal page
# scrolling.
# ---------------------------------------------------------------------------
CSS += f"""
:root {{ --mfe-header-height: 210px; }}
html, body {{
    min-height: 100%;
    height: auto;
    overflow: visible;
}}
.mfe-viewport {{
    width: 100%;
    min-height: 100vh;
    height: auto;
    overflow: visible;
    display: block;
}}
.mfe-website-shell, .mfe-main, #market-page, .mfe-market-layout {{
    height: auto;
    max-height: none;
    min-height: 0;
    overflow: visible;
}}
.mfe-market-layout {{ display: block; }}
/* The header scrolls away with the page. Pinning a 210px masthead costs a
   quarter of the viewport on every chart below it, and a fixed height
   clips the logo on short windows. The sidebar carries the navigation, so
   that is the element worth keeping in view. */
.mfe-page-header {{
    z-index: 110;
    background-color: {COLORS['bg']};
}}
.mfe-sidebar {{
    position: sticky;
    top: 0;
    z-index: 80;
    align-self: flex-start;
    max-height: 100vh;
    max-height: 100dvh;
    overflow-y: auto;
}}
/* The breadcrumb, controls, analytical tabs and charts scroll normally. */
.mfe-main > #breadcrumb, .mfe-market-controls {{ position: static; }}
.mfe-main > #breadcrumb {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 0;
    padding-bottom: 12px;
    border-bottom: 1px solid {COLORS['border']};
}}
.mfe-market-controls {{ padding-top: 12px; }}
.mfe-market-content {{
    display: block;
    height: auto;
    max-height: none;
    overflow: visible;
    padding: 20px 0 40px;
}}
/* Extra analytical tabs wrap without creating a fixed or nested scroll pane. */
.mfe-market-controls .custom-tabs {{
    flex-wrap: wrap !important;
    background-color: {COLORS['bg']};
}}
.mfe-market-controls .custom-tab {{
    flex: 1 1 150px !important;
    width: auto !important;
    min-width: 0;
    white-space: normal;
    line-height: 1.4;
    padding: 12px 10px !important;
}}
@media (max-height: 760px) and (min-width: 941px) {{
    :root {{ --mfe-header-height: 140px; }}
    .mfe-page-header {{ min-height: var(--mfe-header-height) !important; padding: 10px 30px !important; }}
    .mfe-page-header img {{ height: 108px !important; width: 108px !important; }}
    .mfe-page-header h1 {{ font-size: 26px !important; }}
}}
@media (max-width: 940px) {{
    .mfe-page-header {{ min-height: 104px !important; padding: 10px 18px !important; gap: 12px !important; flex-wrap: wrap; }}
    .mfe-page-header img {{ width: 76px !important; height: 76px !important; }}
    .mfe-page-header h1 {{ font-size: 18px !important; }}
    .mfe-page-header p {{ font-size: 9px !important; letter-spacing: .5px !important; }}
    .mfe-page-header > div:last-child {{ display: none; }}
    /* On narrow displays the sidebar becomes a horizontal navigation block. */
    .mfe-sidebar {{ position: static; max-height: none; overflow: visible; align-self: stretch; }}
}}
"""

# Per-chart tools, fullscreen presentation and the credit box.
CSS += f"""
.mfe-chart-tool {{
    background-color: {COLORS['bg_panel_alt']};
    color: {COLORS['blue_soft']};
    border: 1px solid {COLORS['border']};
    border-radius: 3px;
    padding: 4px 10px;
    font-family: {FONT_STACK};
    font-size: 10px;
    letter-spacing: 1px;
    text-transform: uppercase;
    cursor: pointer;
    line-height: 1.6;
}}
.mfe-chart-tool:hover {{
    background-color: {COLORS['accent']};
    border-color: {COLORS['accent']};
    color: #06264A;
}}

/* A panel taken fullscreen must repaint its own background: the browser
   defaults the backdrop to black, which would hide the navy chart.
   The chart height is driven by Plotly in chart_tools.js, never by CSS:
   forcing it here would leave the figure out of step with its own layout
   and the chart would come back the wrong size. */
.mfe-chart-panel:fullscreen {{
    background-color: {COLORS['bg_panel']};
    padding: 28px 32px;
    overflow: auto;
    display: flex;
    flex-direction: column;
    justify-content: center;
}}
.mfe-chart-panel:fullscreen .js-plotly-plot {{ width: 100% !important; }}

/* Export all sits next to the other market filters. */
.mfe-export-all {{
    background-color: {COLORS['bg_panel_alt']};
    color: {COLORS['text']};
    border: 1px solid {COLORS['accent']};
    border-radius: 3px;
    padding: 0 18px;
    min-height: 42px;
    font-family: {FONT_STACK};
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
}}
.mfe-export-all:hover {{
    background-color: {COLORS['accent']};
    color: #06264A;
}}

.mfe-status-line {{ display: block; }}
"""


# Watchlist: star control, header buttons and the yellow sidebar theme.
CSS += f"""
/* The header anchors Sign out to its own corner so that My Watchlist can
   take the place it used to occupy in the flow. */
.mfe-page-header {{ position: relative; }}
.mfe-corner-link {{
    position: absolute;
    top: 12px;
    right: 16px;
    padding: 6px 14px;
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    color: {COLORS['text_muted']};
    text-decoration: none;
    font-size: 11px;
    background-color: transparent;
}}
.mfe-corner-link:hover {{
    border-color: {COLORS['accent']};
    color: {COLORS['text']};
}}

.mfe-watchlist-link {{
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 10px 16px;
    border: 1px solid {COLORS['star']};
    border-radius: 6px;
    color: {COLORS['star']};
    text-decoration: none;
    font-size: 12px;
    font-weight: 600;
    background-color: {COLORS['bg_panel']};
    white-space: nowrap;
    cursor: pointer;
    font-family: {FONT_STACK};
}}
.mfe-watchlist-link:hover {{
    background-color: {COLORS['star']};
    color: #06264A;
}}

/* Star toggle in the market toolbar. */
.mfe-star {{
    background-color: {COLORS['bg_panel_alt']};
    border: 1px solid {COLORS['border']};
    border-radius: 3px;
    min-height: 42px;
    min-width: 92px;
    width: 100%;
    padding: 0 16px;
    font-size: 18px;
    line-height: 1;
    cursor: pointer;
    color: {COLORS['star_dim']};
}}
.mfe-star:hover {{ border-color: {COLORS['star']}; color: {COLORS['star']}; }}
.mfe-star--on {{ color: {COLORS['star']}; border-color: {COLORS['star']}; }}

/* Push Export all and the star to the right edge of the filters row. */
.mfe-toolbar-right {{ margin-left: auto; display: flex; gap: 14px; align-items: flex-end; }}

/* Watchlist sidebar: same structure, yellow accent, so the mode is obvious. */
.mfe-sidebar--watchlist {{ border-right: 2px solid {COLORS['star']}; }}
.mfe-sidebar--watchlist .mfe-sidebar-eyebrow,
.mfe-sidebar--watchlist .mfe-sidebar-title {{ color: {COLORS['star']}; }}
.mfe-watchlist-search {{
    width: 100%;
    box-sizing: border-box;
    background-color: {COLORS['bg_panel']};
    border: 1px solid {COLORS['star']};
    border-radius: 3px;
    color: {COLORS['text']};
    padding: 9px 11px;
    font-family: {FONT_STACK};
    font-size: 12px;
    margin-bottom: 14px;
}}
.mfe-watchlist-search::placeholder {{ color: {COLORS['text_muted']}; }}
.mfe-watchlist-item {{
    display: block;
    width: 100%;
    text-align: left;
    background-color: transparent;
    border: none;
    border-left: 2px solid transparent;
    color: {COLORS['text']};
    font-family: {FONT_STACK};
    font-size: 13px;
    padding: 9px 12px;
    cursor: pointer;
}}
.mfe-watchlist-item:hover {{
    background-color: {COLORS['bg_panel_alt']};
    border-left-color: {COLORS['star']};
}}
.mfe-watchlist-ticker {{
    display: block;
    font-family: {MONO_STACK};
    font-size: 10px;
    color: {COLORS['text_muted']};
}}
.mfe-watchlist-empty {{
    color: {COLORS['text_muted']};
    font-size: 12px;
    line-height: 1.6;
    padding: 4px 2px;
}}
"""

INDEX_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
    <head>
        {%metas%}
        <title>{%title%}</title>
        {%favicon%}
        {%css%}
        <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
        <style>__CSS__</style>
    </head>
    <body>
        {%app_entry%}
        <footer>{%config%}{%scripts%}{%renderer%}</footer>
    </body>
</html>
""".replace(
    "__CSS__", CSS
)
