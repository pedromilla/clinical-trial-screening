"""Visual identity (DEC-027): institutional palette (royal blue, purple, red) plus neutrals and clinical status colors.

Light and dark tokens are validated with the dataviz palette checks (CVD separation, lightness band, contrast). The same
values live in .streamlit/config.toml for Streamlit's own widgets; tests/test_units.py keeps both in step.
Every color carries meaning together with a text label or icon, never alone.
"""
from __future__ import annotations

import html

import plotly.graph_objects as go
import streamlit as st

FONT = "Fira Sans Extra Condensed"
FONT_STACK = f"'{FONT}', 'Segoe UI', sans-serif"
# Institutional anchors: royal blue #307FE2, purple #671E75, red #E84040; other steps derive from them in OKLCH.

PALETTE: dict[str, dict] = {
    "light": {
        "bg": "#ffffff", "bg2": "#f6f4f9", "text": "#1e1b26", "muted": "#5f5a6b", "border": "#e4e0ea", "grid": "#ece9f1",
        "primary": "#671E75", "link": "#1c6fd2",
        "blue": "#307FE2", "purple": "#7f378d", "red": "#E84040",
        "ok": "#01773d", "warn": "#e7a226", "neutral": "#7a8696", "na": "#d9dce3",
        "ok_bg": "#e3f2e9", "warn_bg": "#fdf1d8", "neutral_bg": "#eceff3", "na_bg": "#f4f5f7", "red_bg": "#fde8e8",
        "ok_text": "#01602f", "warn_text": "#7a4f00", "neutral_text": "#46505c", "red_text": "#b42323",
        "pending": "#d9dce3", "seen": "#7ab0f9", "accepted": "#1c6fd2", "discarded": "#7f378d",
        "seq": ["#f1f6fe", "#dae9fe", "#aed0ff", "#7ab0f9", "#458fef", "#1c6fd2", "#0052a8"],
    },
    "dark": {
        "bg": "#14121a", "bg2": "#1e1b27", "text": "#ecebf1", "muted": "#a6a1b3", "border": "#302b3b", "grid": "#2a2634",
        "primary": "#984fa6", "link": "#5599f3",
        "blue": "#5599f3", "purple": "#ae64bd", "red": "#ef6660",
        "ok": "#138b4a", "warn": "#d0901c", "neutral": "#8b96a5", "na": "#3a3646",
        "ok_bg": "#163a28", "warn_bg": "#3d2f14", "neutral_bg": "#2a2d35", "na_bg": "#221f2b", "red_bg": "#3f1d20",
        "ok_text": "#7fd8a6", "warn_text": "#f0c46a", "neutral_text": "#c2cad4", "red_text": "#f59a95",
        "pending": "#3a3646", "seen": "#2a68b7", "accepted": "#5599f3", "discarded": "#ae64bd",
        "seq": ["#1b2433", "#1d3150", "#1f4170", "#2a68b7", "#458fef", "#7ab0f9", "#aed0ff"],
    },
}
# Engine outcome -> status role. Physician actions use the blue/purple process roles (pending, seen, accepted,
# discarded) instead, so «what the engine proposes» and «what the physician did» never share a color.
OUTCOME_ROLE = {"posible_candidato": "ok", "revisar": "warn", "no_candidato": "neutral"}
VERDICT = {  # criterion reading in plain terms: favorable to enrollment, against it, missing, not applicable
    "favorable": ("ok", "✔"), "desfavorable": ("neutral", "✖"), "sin_informacion": ("warn", "?"), "no_aplica": ("na", "–"),
}


def mode() -> str:
    """Current theme type chosen by the viewer (light by default)."""
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except AttributeError:
        return "light"


def tokens() -> dict:
    """Palette tokens for the current mode."""
    return PALETTE[mode()]


def _luminance(hex_: str) -> float:
    def ch(c: int) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ink(fill: str) -> str:
    """Text color for a label inside a filled mark: white or the dark text token, whichever contrasts more."""
    dark = PALETTE["light"]["text"]
    lum = _luminance(fill)
    return "#ffffff" if (1.05 / (lum + 0.05)) >= ((lum + 0.05) / (_luminance(dark) + 0.05)) else dark


def verdict(ctype: str, status: str) -> str:
    """Criterion status as favorable / desfavorable / sin_informacion / no_aplica (exclusion «cumple» is against)."""
    if status in ("sin_informacion", "no_aplica"):
        return status
    met = status == "cumple"
    return "favorable" if met == (ctype == "inclusion") else "desfavorable"


def style_figure(fig: go.Figure, height: int, legend: bool = False) -> go.Figure:
    """Shared chart chrome: app font, transparent surfaces, hairline grid, readable hover labels."""
    t = tokens()
    fig.update_layout(
        height=height, font=dict(family=FONT_STACK, size=14, color=t["text"]),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=0, r=8, t=8, b=8),
        hoverlabel=dict(font=dict(family=FONT_STACK, size=14, color=t["text"]), bgcolor=t["bg2"], bordercolor=t["border"]),
        showlegend=legend, legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", title=None, traceorder="normal", font=dict(color=t["muted"])),
        bargap=0.38, separators=", ",
    )
    fig.update_xaxes(automargin=True, gridcolor=t["grid"], zerolinecolor=t["border"], linecolor=t["border"], tickfont=dict(color=t["muted"]))
    fig.update_yaxes(automargin=True, gridcolor=t["grid"], zerolinecolor=t["border"], linecolor=t["border"], tickfont=dict(color=t["text"]))
    return fig


def show(fig: go.Figure) -> None:
    """Render a figure with our own styling and no toolbar."""
    st.plotly_chart(fig, use_container_width=True, theme=None, config={"displayModeBar": False})


def segmented_bar(parts: list[tuple[str, int, str]], caption: str = "") -> None:
    """Tall segmented bar (one whole split into parts): label and share inside wide blocks, legend with counts below.

    parts: (label, count, role) with role a palette key; zero parts draw nothing but stay in the legend.
    """
    t = tokens()
    total = sum(v for _, v, _ in parts) or 1
    blocks, legend = [], []
    for label, value, role in parts:
        share = value / total
        color = ink(t[role]) if role not in ("pending", "na") else t["text"]
        inside = f"{value}" if share >= 0.08 else ""
        if value:
            blocks.append(f"<div title='{html.escape(label)}: {value} ({share:.0%})' style='flex:{value};background:{t[role]};"
                          f"color:{color};border-radius:4px;display:flex;align-items:center;padding:0 8px;min-width:0;"
                          f"font-weight:600;font-size:0.95rem;overflow:hidden;white-space:nowrap'>{inside}</div>")
        legend.append(f"<span style='display:inline-flex;align-items:center;gap:6px;margin-right:14px'>"
                      f"<span style='width:10px;height:10px;border-radius:3px;background:{t[role]};display:inline-block'></span>"
                      f"{html.escape(label)} <b>{value}</b></span>")
    aria = "; ".join(f"{label}: {value}" for label, value, _ in parts)
    st.markdown(
        f"<div role='img' aria-label='{html.escape(aria)}'>"
        f"<div style='display:flex;gap:2px;height:28px;margin:4px 0 8px'>{''.join(blocks)}</div>"
        f"<div style='font-size:0.9rem;color:{t['muted']};line-height:1.8'>{''.join(legend)}</div>"
        + (f"<div style='font-size:0.85rem;color:{t['muted']}'>{html.escape(caption)}</div>" if caption else "")
        + "</div>", unsafe_allow_html=True)


def stacked_bars(categories: list[str], series: list[tuple[str, list[int], str]], height: int | None = None,
                 legend: bool = True) -> go.Figure:
    """Horizontal stacked bars (one row per category), 2px surface gaps, counts inside segments wide enough."""
    t = tokens()
    fig = go.Figure()
    widest = max((sum(vals[i] for _, vals, _ in series) for i in range(len(categories))), default=1) or 1
    for name, vals, role in series:
        fig.add_bar(name=name, y=categories, x=vals, orientation="h", marker=dict(color=t[role], line=dict(color=t["bg"], width=2)),
                    text=[str(v) if v and v / widest >= 0.06 else "" for v in vals], textposition="inside", insidetextanchor="middle",
                    textfont=dict(color=ink(t[role]) if role not in ("pending", "na") else t["text"], family=FONT_STACK, size=13), hovertemplate=f"%{{y}} · {name}: %{{x}}<extra></extra>")
    for i, cat in enumerate(categories):  # total at the bar end when a segment is too short to carry its own count
        vals = [v[i] for _, v, _ in series]
        if any(v and v / widest < 0.06 for v in vals):
            fig.add_annotation(x=sum(vals), y=cat, text=str(sum(vals)), showarrow=False, xanchor="left", xshift=6,
                               font=dict(color=t["muted"], family=FONT_STACK, size=13))
    fig.update_layout(barmode="stack")
    fig.update_xaxes(visible=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticksuffix="  ")
    return style_figure(fig, height or 70 + 34 * len(categories), legend=legend)


def chip(text: str, role: str, solid: bool = False) -> str:
    """Inline chip (HTML): the role's tint and text color, or its solid fill; meaning also in the text itself."""
    t = tokens()
    if solid:
        bg, fg = t[role], ink(t[role])
    else:
        bg, fg = t.get(f"{role}_bg", t["bg2"]), t.get(f"{role}_text", t["text"])
    return (f"<span style='display:inline-block;background:{bg};color:{fg};border-radius:999px;padding:1px 9px;"
            f"margin:2px 4px 2px 0;font-size:0.9rem;white-space:nowrap'>{html.escape(text)}</span>")


PROJECT = ("ISEC", "Inteligencia para la Selección en Ensayos Clínicos")


def chrome_css(section_active: bool = False) -> str:
    """App bar in the institutional purple with a royal-blue rule, the project name and white navigation (≥ 8:1).

    section_active marks the dropdown section as current when one of its pages is open (Streamlit does not).
    stToolbarAction* are the Share/Fork/GitHub buttons Community Cloud adds (absent locally); their icons are
    background images, so they need a filter instead of a color.
    """
    bar, rule = "#671E75", PALETTE["light"]["blue"]
    nav = "header[data-testid='stHeader']"
    section = (f"{nav} [data-testid='stTopNavSection']{{background:rgba(255,255,255,.2)!important}}"
               f"{nav} [data-testid='stTopNavSection'] p{{color:#fff!important;font-weight:600}}") if section_active else ""
    return f"""<style>
{nav}{{background:{bar};box-shadow:inset 0 -3px 0 {rule}}}
[data-testid='stMainBlockContainer']{{padding-top:4.75rem}}
{nav} [data-testid='stToolbar']>div>div:first-child::after{{content:'{PROJECT[0]}';color:#fff;font-weight:700;
  font-size:1.3rem;letter-spacing:.06em;padding:0 12px 0 16px;align-self:center;white-space:nowrap}}
{nav} nav[data-testid='stTopNav']::before{{content:'{PROJECT[1]}';order:-1;align-self:center;white-space:nowrap;
  color:rgba(255,255,255,.88);font-size:1rem;border-left:1px solid rgba(255,255,255,.4);padding:2px 22px 2px 12px}}
{nav} a[data-testid='stTopNavLink'],{nav} [data-testid='stTopNavSection']{{background:transparent}}
{nav} a[data-testid='stTopNavLink'] span,{nav} [data-testid='stTopNavSection'],{nav} [data-testid='stTopNavSection'] p,
{nav} [data-testid='stMainMenuButton'],{nav} [data-testid='stExpandSidebarButton'],
{nav} [data-testid='stToolbarActionButton'] button,{nav} [data-testid='stToolbarActionButton'] button *,
{nav} [data-testid='stExpandSidebarButton'] *{{color:rgba(255,255,255,.9)!important}}
{nav} a[data-testid='stTopNavLink'][aria-current='page']{{background:rgba(255,255,255,.2)!important}}
{nav} a[data-testid='stTopNavLink'][aria-current='page'] span{{color:#fff!important}}
{nav} a[data-testid='stTopNavLink']:hover,{nav} [data-testid='stTopNavSection']:hover,
{nav} [data-testid='stToolbarActionButton'] button:hover,
{nav} [data-testid='stMainMenuButton']:hover,{nav} [data-testid='stExpandSidebarButton']:hover{{background:rgba(255,255,255,.14)!important}}
{nav} svg{{fill:currentColor}}
{nav} [data-testid='stToolbarActionButtonIcon']{{filter:brightness(0) invert(1);opacity:.9}}
{section}
@media (max-width:1180px){{{nav} nav[data-testid='stTopNav']::before{{display:none}}}}
@media (max-width:640px){{[data-testid='stButtonGroup']>div{{flex-wrap:wrap;row-gap:4px}}
  [data-testid='stMainBlockContainer']{{padding-top:4.5rem}}}}
</style>"""
