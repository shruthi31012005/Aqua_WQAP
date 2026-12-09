# src/analytics/visualization_engine.py
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Premium Palette matching Laboratory UI
COLOR_PRIMARY = "#1F4E78"    # Deep Slate Blue
COLOR_SECONDARY = "#2563EB"  # Azure Blue
COLOR_ACCENT = "#C65911"     # Dark Orange / Rust
COLOR_SUCCESS = "#10B981"    # Emerald Green
COLOR_WARNING = "#F59E0B"    # Amber
COLOR_FAILURE = "#EF4444"    # Red
COLOR_GRID = "#E2E8F0"       # Fine light gray

def set_style():
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["Arial", "Segoe UI", "DejaVu Sans"]
    plt.rcParams["axes.edgecolor"] = "#CBD5E1"
    plt.rcParams["axes.linewidth"] = 0.8

def save_plot(fig, out_path):
    """Saves figure as both PNG and PDF."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    pdf_path = os.path.splitext(out_path)[0] + ".pdf"
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)

def plot_histogram(data, param_name, out_path):
    set_style()
    fig, ax = plt.subplots(figsize=(6, 4.2))
    ax.hist(data, bins=15, color=COLOR_PRIMARY, edgecolor="#FFFFFF", alpha=0.85, rwidth=0.9)
    ax.set_title(f"{param_name} Distribution", fontsize=11, weight="bold", color="#0F172A")
    ax.set_xlabel("Value", fontsize=9)
    ax.set_ylabel("Frequency", fontsize=9)
    ax.grid(True, linestyle="--", color=COLOR_GRID, alpha=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save_plot(fig, out_path)

def plot_boxplot(data, param_name, out_path):
    set_style()
    fig, ax = plt.subplots(figsize=(3.5, 4.2))
    ax.boxplot(data, patch_artist=True, 
               boxprops=dict(facecolor="#F1F5F9", color=COLOR_PRIMARY, linewidth=1.2),
               medianprops=dict(color=COLOR_FAILURE, linewidth=1.5),
               whiskerprops=dict(color=COLOR_PRIMARY, linewidth=1.0),
               capprops=dict(color=COLOR_PRIMARY, linewidth=1.0),
               flierprops=dict(marker="o", markerfacecolor=COLOR_FAILURE, markeredgecolor="none", alpha=0.5))
    ax.set_title(f"{param_name} Boxplot", fontsize=11, weight="bold", color="#0F172A")
    ax.set_ylabel("Value", fontsize=9)
    ax.grid(True, axis="y", linestyle="--", color=COLOR_GRID, alpha=0.7)
    ax.set_xticklabels([param_name], fontsize=9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save_plot(fig, out_path)

def plot_trend_line(months, values, param_name, direction, out_path):
    set_style()
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    ax.plot(months, values, marker="o", color=COLOR_SECONDARY, linewidth=2.0, markersize=6)
    ax.set_title(f"{param_name} Monthly Trend ({direction})", fontsize=11, weight="bold", color="#0F172A")
    ax.set_xlabel("Month (YYYY-MM)", fontsize=9)
    ax.set_ylabel("Average Value", fontsize=9)
    ax.set_xticks(np.arange(len(months)))
    ax.set_xticklabels(months, rotation=35, ha="right", fontsize=8)
    ax.grid(True, linestyle="--", color=COLOR_GRID, alpha=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save_plot(fig, out_path)

def plot_compliance_pie(compliant, non_compliant, total, out_path):
    set_style()
    fig, ax = plt.subplots(figsize=(5.5, 4.8))
    labels = ["Compliant", "Non-Compliant"]
    sizes = [compliant, non_compliant]
    colors = [COLOR_SUCCESS, COLOR_FAILURE]
    explode = (0.08, 0) if non_compliant > 0 else (0, 0)
    
    wedges, texts, autotexts = ax.pie(sizes, explode=explode, labels=labels, colors=colors, 
                                      autopct="%1.1f%%", startangle=140, pctdistance=0.75,
                                      textprops=dict(color="#0F172A", size=10, weight="bold"))
    
    # Draw central circle to make a donut chart
    centre_circle = plt.Circle((0,0), 0.55, fc='white')
    fig.gca().add_artist(centre_circle)
    
    ax.set_title(f"Overall Sample Compliance (Total = {total})", fontsize=11, weight="bold", color="#0F172A")
    save_plot(fig, out_path)

def plot_violations_bar(parameters, counts, out_path):
    set_style()
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.bar(parameters, counts, color=COLOR_ACCENT, edgecolor="#FFFFFF", alpha=0.9, width=0.6)
    ax.set_title("BIS Limit Violations Count by Parameter", fontsize=11, weight="bold", color="#0F172A")
    ax.set_ylabel("Violations Count", fontsize=9)
    ax.set_xticks(np.arange(len(parameters)))
    ax.set_xticklabels(parameters, rotation=35, ha="right", fontsize=8)
    ax.grid(True, axis="y", linestyle="--", color=COLOR_GRID, alpha=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save_plot(fig, out_path)

def plot_correlation_heatmap(corr_matrix, out_path):
    set_style()
    cols = list(corr_matrix.columns)
    fig, ax = plt.subplots(figsize=(8, 7.5))
    
    # Fill NaN values with 0
    matrix_vals = corr_matrix.fillna(0.0).values
    
    im = ax.imshow(matrix_vals, cmap="coolwarm", vmin=-1.0, vmax=1.0)
    
    # Colorbar
    cbar = fig.colorbar(im, ax=ax, shrink=0.75)
    cbar.ax.tick_params(labelsize=8)
    
    ax.set_xticks(np.arange(len(cols)))
    ax.set_yticks(np.arange(len(cols)))
    ax.set_xticklabels(cols, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(cols, fontsize=8)
    
    # Annotate values
    for i in range(len(cols)):
        for j in range(len(cols)):
            val = matrix_vals[i, j]
            text_color = "black" if -0.3 < val < 0.3 else "white"
            ax.text(j, i, f"{val:.2f}", ha="center", va="center", color=text_color, fontsize=8, weight="bold")
            
    ax.set_title("Water Parameter Correlations (Pearson)", fontsize=11, weight="bold", color="#0F172A")
    save_plot(fig, out_path)
