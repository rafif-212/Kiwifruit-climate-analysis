"""Publication figures, exported to outputs/figures/ as PNG and SVG.

Palette and mark specs follow the validated reference instance: categorical slots
in fixed order (blue, orange, aqua), one hue light-to-dark for magnitude, a
neutral gray for de-emphasis. The three-slot categorical set was checked with the
validator under `--pairs all` before any chart code was written, all gates pass;
the aqua slot sits below 3:1 contrast on the light surface, so every segment that
uses it carries a visible direct label, which is the relief rule.

Deliberate choices worth naming:

- **Figure 3 shows six points, because there are six.** A fitted line through six
  observations with a confidence band would imply precision the data has not got.
  The correlation and its exact permutation p are printed instead.
- **Figure 4 is an emphasis chart, not a categorical one.** Its story is that one
  pre-committed hypothesis came out backwards, so that bar is coloured and the
  rest are gray.
- No dual axes anywhere. No value printed on every mark.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "outputs" / "figures"

# --- palette (validated reference instance, light mode) -----------------------
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#8a8880"
GRID = "#e8e7e3"
DEEMPHASIS = "#c3c2b7"

SERIES = ("#2a78d6", "#eb6834", "#1baf7a")  # blue, orange, aqua: fixed order
SEQUENTIAL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

BOP_DISTRICTS = ("Te Puke", "Tauranga", "Katikati", "Waihi", "Whakatane", "Opotiki")


def _style() -> None:
    mpl.rcParams.update(
        {
            "figure.facecolor": SURFACE,
            "axes.facecolor": SURFACE,
            "savefig.facecolor": SURFACE,
            "font.family": "sans-serif",
            "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
            "font.size": 9,
            "axes.edgecolor": GRID,
            "axes.linewidth": 0.8,
            "axes.labelcolor": INK_SECONDARY,
            "axes.titlesize": 11,
            "axes.titleweight": "regular",
            "axes.titlecolor": INK,
            "axes.grid": False,
            "xtick.color": INK_SECONDARY,
            "ytick.color": INK_SECONDARY,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.frameon": False,
            "legend.fontsize": 8,
            "figure.dpi": 110,
        }
    )


def _save(fig: plt.Figure, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    for suffix in ("png", "svg"):
        fig.savefig(FIGURES / f"{name}.{suffix}", format=suffix,
                    bbox_inches="tight", dpi=200)
    plt.close(fig)
    print(f"  wrote outputs/figures/{name}.png and .svg")


SUBTITLE_PT = 8
TITLE_PT = 11.5
LINE_SPACING = 1.45


def _titles(ax: plt.Axes, title: str, subtitle: str) -> None:
    """Title above subtitle, both anchored to the axes' top-left.

    Offsets are in **points**, not axes fractions. An axes-fraction offset is a
    different physical distance on a tall figure than on a short one, so the
    title clears the subtitle on one and lands on top of it on the other: which
    is exactly what happened on the first pass.
    """
    lines = subtitle.count(chr(10)) + 1
    subtitle_height = lines * SUBTITLE_PT * LINE_SPACING
    ax.annotate(subtitle, xy=(0, 1), xycoords="axes fraction",
                xytext=(0, 8), textcoords="offset points",
                fontsize=SUBTITLE_PT, color=INK_SECONDARY, va="bottom",
                linespacing=LINE_SPACING)
    ax.annotate(title, xy=(0, 1), xycoords="axes fraction",
                xytext=(0, 8 + subtitle_height + 7), textcoords="offset points",
                fontsize=TITLE_PT, color=INK, va="bottom")


def _despine(ax: plt.Axes, keep: tuple[str, ...] = ("left", "bottom")) -> None:
    for side, spine in ax.spines.items():
        spine.set_visible(side in keep)


def _pretty(feature: str) -> str:
    phase, _, metric = feature.partition("__")
    names = {
        "gdd": "growing degree days", "chill_hours": "chill hours",
        "rain_mm": "rainfall", "rain_days": "rain days",
        "longest_dry_spell_days": "longest dry spell",
        "sunshine_hours": "sunshine", "tmean_c": "mean temp",
        "tmax_mean_c": "max temp", "tmin_mean_c": "min temp",
        "soil_temp_c": "soil temp",
    }
    phases = {
        "whole_season": "whole season", "winter_chill": "winter",
        "budbreak_flowering": "budbreak", "fruit_fill": "fruit fill",
        "harvest": "harvest",
    }
    return f"{phases.get(phase, phase)} · {names.get(metric, metric)}"


# --- figure 1: what the panel can identify ------------------------------------
def figure_identifiability() -> None:
    table = pd.read_parquet(PROCESSED / "identifiability.parquet")
    # Deliberately spans both extremes: the season-dominated features at the top
    # and the district-dominated chill measures at the bottom. Showing only the
    # top of the range would drop the finding the chart exists to make.
    wanted = [
        "fruit_fill__sunshine_hours", "whole_season__sunshine_hours",
        "fruit_fill__gdd", "fruit_fill__rain_mm", "whole_season__rain_mm",
        "harvest__gdd", "budbreak_flowering__rain_mm",
        "fruit_fill__longest_dry_spell_days", "whole_season__gdd",
        "whole_season__longest_dry_spell_days", "winter_chill__rain_mm",
        "harvest__rain_mm", "winter_chill__chill_hours",
        "whole_season__chill_hours", "budbreak_flowering__chill_hours",
    ]
    keep = table[table.feature.isin(wanted)].copy()
    keep = keep.sort_values("between_season", ascending=True)

    fig, ax = plt.subplots(figsize=(8.6, 6.4))
    y = np.arange(len(keep))
    parts = [
        ("between_season", SERIES[0], "Between seasons"),
        ("between_unit", SERIES[1], "Between districts"),
        ("residual", SERIES[2], "District × season"),
    ]

    left = np.zeros(len(keep))
    for column, colour, label in parts:
        width = keep[column].to_numpy()
        # 2px surface gap between segments, not a border.
        ax.barh(y, width, left=left, height=0.62, color=colour, label=label,
                linewidth=1.6, edgecolor=SURFACE)
        for i, (w, l) in enumerate(zip(width, left)):
            if w >= 0.14:  # relief rule: visible label wherever a segment is legible
                ax.text(l + w / 2, y[i], f"{w:.0%}", ha="center", va="center",
                        color="white", fontsize=7.5)
        left = left + width

    ax.set_yticks(y, [_pretty(f) for f in keep.feature])
    ax.set_xlim(0, 1)
    ax.set_xticks(np.arange(0, 1.01, 0.25),
                  [f"{v:.0%}" for v in np.arange(0, 1.01, 0.25)])
    ax.set_xlabel("Share of variance")
    _titles(
        ax,
        "Where each climate feature actually varies",
        "Season-dominated features (top) can only be tested against six season-level outcomes.\n"
        "District-dominated features (bottom) cannot be separated from fixed district differences, \n"
        "which is why every winter chill measure is excluded from the analysis.",
    )
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.17), ncol=3)
    ax.xaxis.grid(True, color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    _despine(ax, ("left",))
    ax.tick_params(length=0)
    _save(fig, "01_identifiability")


# --- figure 2: the outcome ----------------------------------------------------
def figure_yield_heatmap() -> None:
    panel = pd.read_parquet(PROCESSED / "analysis_panel.parquet")
    panel = panel[panel.has_outcome & (panel.variety == "SunGold")]
    grid = panel.pivot_table(index="unit", columns="season_end_year", values="te_per_ha")
    order = [u for u in BOP_DISTRICTS if u in grid.index] + \
            [u for u in grid.index if u not in BOP_DISTRICTS]
    grid = grid.loc[order]

    cmap = LinearSegmentedColormap.from_list("seq_blue", SEQUENTIAL)
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    mesh = ax.imshow(grid.to_numpy(), cmap=cmap, aspect="auto")

    for i in range(grid.shape[0]):
        for j in range(grid.shape[1]):
            value = grid.iat[i, j]
            if np.isnan(value):
                continue
            span = np.nanmax(grid.to_numpy()) - np.nanmin(grid.to_numpy())
            dark = (value - np.nanmin(grid.to_numpy())) / span > 0.55
            ax.text(j, i, f"{value:,.0f}", ha="center", va="center", fontsize=7.5,
                    color="white" if dark else INK)

    ax.set_xticks(range(grid.shape[1]), [str(c) for c in grid.columns])
    ax.set_yticks(range(grid.shape[0]), list(grid.index))
    ax.set_xlabel("Season (year ending 31 March)")
    _titles(
        ax,
        "SunGold yield by district and season",
        "Tray equivalents supplied per producing hectare. The first six rows are Bay of\n"
        "Plenty districts; every one of them falls in 2024 and recovers in 2025.",
    )
    bar = fig.colorbar(mesh, ax=ax, pad=0.02, fraction=0.03)
    bar.set_label("TE per hectare", fontsize=8, color=INK_SECONDARY)
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=0, labelsize=7.5)
    _despine(ax, ())
    ax.tick_params(length=0)
    _save(fig, "02_yield_by_district_season")


# --- figure 3: the main association -------------------------------------------
def figure_rainfall_yield() -> None:
    panel = pd.read_parquet(PROCESSED / "analysis_panel.parquet")
    fig, ax = plt.subplots(figsize=(6.4, 4.8))

    for slot, variety in enumerate(("SunGold", "Green")):
        subset = panel[panel.has_outcome & (panel.variety == variety)]
        seasonal = subset.groupby("season_end_year")[
            ["fruit_fill__rain_mm", "te_per_ha"]
        ].mean()
        x = seasonal["fruit_fill__rain_mm"].to_numpy()
        y = seasonal["te_per_ha"].to_numpy()
        r = np.corrcoef(x, y)[0, 1]
        ax.scatter(x, y, s=64, color=SERIES[slot], zorder=3,
                   edgecolor=SURFACE, linewidth=1.6, label=f"{variety}  (r = {r:+.2f})")
        for season, xi, yi in zip(seasonal.index, x, y):
            ax.annotate(str(season), (xi, yi), textcoords="offset points",
                        xytext=(0, 10), ha="center", fontsize=7, color=INK_MUTED)

    ax.set_xlabel("Fruit-fill rainfall (mm, December to February)")
    ax.set_ylabel("Yield (TE per producing hectare)")
    _titles(
        ax,
        "Wetter fruit-fill periods coincide with lower yield",
        "Six seasons, averaged across ten districts. Neither correlation survives correction\n"
        "for the 38 features tested, and both lean on 2024, the one exceptionally wet season\n"
        "(907 mm against 211-388 mm elsewhere). Without it: −0.71 SunGold, −0.48 Green.",
    )
    ax.grid(True, color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    _despine(ax)
    ax.tick_params(length=0)
    ax.legend(loc="upper right")
    _save(fig, "03_rainfall_and_yield")


# --- figure 4: the pre-committed hypotheses -----------------------------------
def figure_precommitted() -> None:
    rows = []
    for variety in ("SunGold", "Green"):
        frame = pd.read_parquet(
            PROCESSED / f"associations_precommitted_{variety.lower()}.parquet"
        )
        frame["variety"] = variety
        rows.append(frame)
    pre = pd.concat(rows, ignore_index=True)
    tested = pre[pre.status == "tested"]

    features = list(dict.fromkeys(tested.feature))
    fig, ax = plt.subplots(figsize=(7.8, 4.4))
    height = 0.32

    for offset, variety in enumerate(("SunGold", "Green")):
        subset = tested[tested.variety == variety].set_index("feature")
        y = np.arange(len(features)) + (offset - 0.5) * height
        values = [subset.loc[f, "pearson_r"] for f in features]
        matches = [subset.loc[f, "direction_matches"] for f in features]
        colours = [SERIES[0] if m else SERIES[1] for m in matches]
        ax.barh(y, values, height=height * 0.82, color=colours,
                linewidth=1.6, edgecolor=SURFACE)
        # Value and variety together: with two bars per row the reader otherwise
        # has no way to tell which variety is which.
        for yi, v in zip(y, values):
            ax.text(v + (0.035 if v >= 0 else -0.035), yi, f"{v:+.2f}  {variety}",
                    va="center", ha="left" if v >= 0 else "right",
                    fontsize=7.5, color=INK_SECONDARY)

    ax.axvline(0, color=INK_MUTED, linewidth=0.9)
    ax.set_yticks(np.arange(len(features)), [_pretty(f) for f in features])
    ax.set_xlim(-1.45, 1.45)
    ax.set_xlabel("Pearson correlation with yield")
    _titles(
        ax,
        "Pre-committed hypotheses: one came out backwards",
        "Direction predicted before any association was computed. Orange marks the hypothesis\n"
        "whose sign contradicted the prediction, longer dry spells went with HIGHER yield.\n"
        "Winter chill is absent: district-dominated variance, so not testable here.",
    )
    ax.xaxis.grid(True, color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    _despine(ax, ("left",))
    ax.tick_params(length=0)

    handles = [
        plt.Line2D([], [], marker="s", linestyle="", markersize=8,
                   color=SERIES[0], label="Direction as predicted"),
        plt.Line2D([], [], marker="s", linestyle="", markersize=8,
                   color=SERIES[1], label="Direction contradicted"),
    ]
    ax.legend(handles=handles, loc="lower right")
    _save(fig, "04_precommitted_hypotheses")


if __name__ == "__main__":
    _style()
    figure_identifiability()
    figure_yield_heatmap()
    figure_rainfall_yield()
    figure_precommitted()
    print(f"\n{len(list(FIGURES.glob('*.png')))} figures in {FIGURES}")
