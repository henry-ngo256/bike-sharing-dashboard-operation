# pyright: reportUnknownMemberType=false
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.spines import Spine

PALETTE: dict[str, str] = {
    "primary": "#2563eb",
    "secondary": "#0ea5e9",
    "accent": "#f59e0b",
    "success": "#10b981",
    "danger": "#ef4444",
    "muted": "#64748b",
    "bg": "#f8fafc",
}


def _new_figure(figsize: tuple[float, float]) -> tuple[Figure, Axes]:
    """Create a typed (Figure, Axes) pair with a white background."""
    fig: Figure
    ax: Axes
    fig, ax = plt.subplots(figsize=figsize)
    fig.set_facecolor("white")
    return fig, ax


def _style_axes(ax: Axes) -> None:
    """Apply clean, consistent styling to a Matplotlib Axes object."""
    ax.set_facecolor("white")
    for side in ("top", "right"):
        spine: Spine = ax.spines[side]
        spine.set_visible(False)
    for side in ("left", "bottom"):
        spine = ax.spines[side]
        spine.set_color("#cbd5e1")
    ax.tick_params(colors="#475569", labelsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.35, color="#94a3b8")
    ax.set_axisbelow(True)


def _save_and_close(fig: Figure, output_path: Path) -> None:
    """Save figure to disk and release Matplotlib memory."""
    fig.tight_layout(pad=1.5)
    fig.savefig(str(output_path), dpi=130, facecolor="white")
    plt.close(fig)


def plot_hourly_profile(analysis: dict[str, Any], output_path: Path) -> str:
    """Plot average hourly demand for total, registered, and casual riders."""
    hourly: list[dict[str, Any]] = analysis.get("hourly_profile", [])
    fig, ax = _new_figure((9.0, 4.5))
    _style_axes(ax)

    if not hourly:
        ax.text(0.5, 0.5, "No hourly data available", ha="center", va="center", color=PALETTE["muted"])
        _save_and_close(fig, output_path)
        return output_path.name

    hours: list[int] = [int(item["hour"]) for item in hourly]
    mean_cnt: list[float] = [float(item["mean_cnt"]) for item in hourly]
    mean_reg: list[float] = [float(item["mean_registered"]) for item in hourly]
    mean_cas: list[float] = [float(item["mean_casual"]) for item in hourly]

    ax.plot(hours, mean_cnt, color=PALETTE["primary"], linewidth=2.4, marker="o", markersize=4, label="Total (Mean)")
    ax.plot(hours, mean_reg, color=PALETTE["success"], linewidth=1.8, linestyle="--", label="Registered")
    ax.plot(hours, mean_cas, color=PALETTE["accent"], linewidth=1.8, linestyle=":", label="Casual")
    ax.fill_between(hours, mean_cnt, alpha=0.10, color=PALETTE["primary"])

    ax.set_title("Average Hourly Bike Demand", fontsize=12, fontweight="bold", color="#0f172a", pad=12)
    ax.set_xlabel("Hour of Day", fontsize=10, color="#334155")
    ax.set_ylabel("Average Rentals / Hour", fontsize=10, color="#334155")
    ax.set_xticks(hours)
    ax.set_xticklabels([f"{h:02d}" for h in hours])
    ax.legend(frameon=False, loc="upper left", fontsize=9)

    _save_and_close(fig, output_path)
    return output_path.name


def plot_season_demand(analysis: dict[str, Any], output_path: Path) -> str:
    """Plot average rental demand by season."""
    seasons: list[dict[str, Any]] = analysis.get("by_season", [])
    fig, ax = _new_figure((7.5, 4.2))
    _style_axes(ax)

    if not seasons:
        ax.text(0.5, 0.5, "No seasonal data available", ha="center", va="center", color=PALETTE["muted"])
        _save_and_close(fig, output_path)
        return output_path.name

    labels: list[str] = [str(item["label"]) for item in seasons]
    means: list[float] = [float(item["mean_cnt"]) for item in seasons]
    bar_colors: list[str] = ["#10b981", "#f59e0b", "#ea580c", "#3b82f6"][: len(labels)]

    bar_container = ax.bar(labels, means, color=bar_colors, width=0.55, edgecolor="none")
    max_val = max(means) if means else 1.0
    for patch in bar_container.patches:
        height = float(patch.get_height())
        ax.text(
            float(patch.get_x()) + float(patch.get_width()) / 2.0,
            height + max_val * 0.02,
            f"{height:.1f}",
            ha="center",
            va="bottom",
            fontsize=9,
            color="#1e293b",
            fontweight="medium",
        )

    ax.set_title("Average Bike Demand by Season", fontsize=12, fontweight="bold", color="#0f172a", pad=12)
    ax.set_ylabel("Average Rentals / Hour", fontsize=10, color="#334155")
    ax.set_ylim(0, max(1.0, max_val * 1.18))

    _save_and_close(fig, output_path)
    return output_path.name


def plot_weather_impact(analysis: dict[str, Any], output_path: Path) -> str:
    """Plot average rental demand across weather conditions."""
    weather_rows: list[dict[str, Any]] = analysis.get("by_weather", [])
    fig, ax = _new_figure((8.0, 4.2))
    _style_axes(ax)

    if not weather_rows:
        ax.text(0.5, 0.5, "No weather data available", ha="center", va="center", color=PALETTE["muted"])
        _save_and_close(fig, output_path)
        return output_path.name

    labels: list[str] = [str(item["label"]) for item in weather_rows]
    means: list[float] = [float(item["mean_cnt"]) for item in weather_rows]
    colors: list[str] = ["#0ea5e9", "#64748b", "#f97316", "#ef4444"][: len(labels)]

    x_positions = list(range(len(labels)))
    bar_container = ax.bar(x_positions, means, color=colors, width=0.55)
    max_val = max(means) if means else 1.0
    for patch in bar_container.patches:
        height = float(patch.get_height())
        ax.text(
            float(patch.get_x()) + float(patch.get_width()) / 2.0,
            height + max_val * 0.02,
            f"{height:.1f}",
            ha="center",
            va="bottom",
            fontsize=9,
            color="#1e293b",
        )

    ax.set_title("Impact of Weather Conditions on Demand", fontsize=12, fontweight="bold", color="#0f172a", pad=12)
    ax.set_ylabel("Average Rentals / Hour", fontsize=10, color="#334155")
    ax.set_xticks(x_positions)
    ax.set_xticklabels(labels, rotation=10, ha="right")
    ax.set_ylim(0, max(1.0, max_val * 1.18))

    _save_and_close(fig, output_path)
    return output_path.name


def plot_workingday_split(analysis: dict[str, Any], output_path: Path) -> str:
    """Plot grouped bar chart comparing casual vs. registered riders on working vs. non-working days."""
    rows: list[dict[str, Any]] = analysis.get("workingday_comparison", [])
    fig, ax = _new_figure((7.5, 4.2))
    _style_axes(ax)

    if not rows:
        ax.text(0.5, 0.5, "No working day data available", ha="center", va="center", color=PALETTE["muted"])
        _save_and_close(fig, output_path)
        return output_path.name

    labels: list[str] = [str(item["label"]) for item in rows]
    casual_vals: list[float] = [float(item["mean_casual"]) for item in rows]
    reg_vals: list[float] = [float(item["mean_registered"]) for item in rows]

    width = 0.34
    x_positions = list(range(len(labels)))
    left_positions = [x - width / 2.0 for x in x_positions]
    right_positions = [x + width / 2.0 for x in x_positions]

    bars_cas = ax.bar(left_positions, casual_vals, width=width, color=PALETTE["accent"], label="Casual")
    bars_reg = ax.bar(right_positions, reg_vals, width=width, color=PALETTE["primary"], label="Registered")

    max_val = max(casual_vals + reg_vals) if (casual_vals or reg_vals) else 1.0
    for patch in (*bars_cas.patches, *bars_reg.patches):
        height = float(patch.get_height())
        ax.text(
            float(patch.get_x()) + float(patch.get_width()) / 2.0,
            height + max_val * 0.02,
            f"{height:.1f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color="#1e293b",
        )

    ax.set_title(
        "Casual vs. Registered Demand: Working Day vs. Weekend",
        fontsize=11.5,
        fontweight="bold",
        color="#0f172a",
        pad=12,
    )
    ax.set_ylabel("Average Rentals / Hour", fontsize=10, color="#334155")
    ax.set_xticks(x_positions)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, max(1.0, max_val * 1.2))
    ax.legend(frameon=False, loc="upper right", fontsize=9)

    _save_and_close(fig, output_path)
    return output_path.name


def plot_top_hours(analysis: dict[str, Any], output_path: Path) -> str:
    """Plot horizontal bar chart of the top peak hours with overall mean reference line."""
    top_hours: list[dict[str, Any]] = analysis.get("top_hours", [])
    overall_mean: float = float(analysis.get("overall", {}).get("mean", 0.0))

    fig, ax = _new_figure((7.8, 4.0))
    _style_axes(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", linestyle="--", alpha=0.35, color="#94a3b8")

    if not top_hours:
        ax.text(0.5, 0.5, "No peak hour data available", ha="center", va="center", color=PALETTE["muted"])
        _save_and_close(fig, output_path)
        return output_path.name

    labels: list[str] = [str(item["label"]) for item in top_hours]
    values: list[float] = [float(item["mean_cnt"]) for item in top_hours]
    y_positions = list(range(len(labels)))

    bar_container = ax.barh(y_positions, values, color=PALETTE["primary"], height=0.55)
    ax.set_yticks(y_positions)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()

    max_val = max(values) if values else 1.0
    for patch in bar_container.patches:
        width_val = float(patch.get_width())
        ax.text(
            width_val + max_val * 0.015,
            float(patch.get_y()) + float(patch.get_height()) / 2.0,
            f"{width_val:.1f}",
            ha="left",
            va="center",
            fontsize=9,
            color="#1e293b",
        )

    if overall_mean > 0:
        ax.axvline(overall_mean, color=PALETTE["danger"], linestyle="--", linewidth=1.6)

    legend_handles: list[Artist] = [
        Patch(facecolor=PALETTE["primary"], label="Top Peak Hour Mean"),
        Line2D(
            [0],
            [0],
            color=PALETTE["danger"],
            linestyle="--",
            linewidth=1.6,
            label=f"Overall Mean ({overall_mean:.1f})",
        ),
    ]
    ax.legend(handles=legend_handles, frameon=False, loc="lower right", fontsize=8.5)

    ax.set_title("Top 5 Peak Rental Hours", fontsize=12, fontweight="bold", color="#0f172a", pad=12)
    ax.set_xlabel("Average Rentals / Hour", fontsize=10, color="#334155")
    ax.set_xlim(0, max(1.0, max_val * 1.18))

    _save_and_close(fig, output_path)
    return output_path.name


def generate_all_charts(analysis: dict[str, Any], output_dir: Path) -> dict[str, str]:
    """Generate all dashboard PNG charts and return their filenames keyed by chart ID."""
    output_dir.mkdir(parents=True, exist_ok=True)
    return {
        "hourly_profile": plot_hourly_profile(analysis, output_dir / "hourly_profile.png"),
        "season_demand": plot_season_demand(analysis, output_dir / "season_demand.png"),
        "weather_impact": plot_weather_impact(analysis, output_dir / "weather_impact.png"),
        "workingday_split": plot_workingday_split(analysis, output_dir / "workingday_split.png"),
        "top_hours": plot_top_hours(analysis, output_dir / "top_hours.png"),
    }