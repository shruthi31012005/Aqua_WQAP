# src/analytics/distribution_analyzer.py
import os
import json
import numpy as np
import pandas as pd
from src.analytics.statistics_analyzer import clean_numeric
from src.analytics.visualization_engine import plot_histogram, plot_boxplot

def get_skewness_label(skew_val):
    if pd.isna(skew_val):
        return "Unknown"
    if skew_val > 0.5:
        return "Right Skewed"
    elif skew_val < -0.5:
        return "Left Skewed"
    else:
        return "Normal Distribution"

def analyze_distributions(df, config, output_dir, chart_dir):
    """
    Analyzes skewness and detects outliers. Generates histograms and boxplots.
    """
    parameters = ["pH", "Total Dissolved Solids", "Turbidity", "Total Hardness", "Chloride", "Fluoride", "Sulphate", "Iron"]
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}
    
    dist_summary = []
    text_lines = []
    
    text_lines.append("==================================================================")
    text_lines.append("WATER QUALITY PARAMETERS DISTRIBUTION & OUTLIERS REPORT")
    text_lines.append("==================================================================")

    # Folders
    dist_chart_dir = os.path.join(chart_dir, "distributions")
    os.makedirs(dist_chart_dir, exist_ok=True)
    
    from src.analytics.statistics_analyzer import resolve_column
    for param in parameters:
        col_name = resolve_column(param, df_cols_lower)
                
        if not col_name:
            continue
            
        series = df[col_name].apply(clean_numeric).dropna()
        if len(series) < 3:
            # Not enough data for distributions
            continue

        # 1. Skewness
        # Calculate skewness
        try:
            from scipy.stats import skew
            skew_val = float(skew(series))
        except Exception:
            # Fallback manual skewness logic if scipy fails
            mean = series.mean()
            std = series.std()
            if std > 0:
                skew_val = float(((series - mean) ** 3).mean() / (std ** 3))
            else:
                skew_val = 0.0
                
        skew_label = get_skewness_label(skew_val)

        # 2. Outliers
        # IQR method
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        iqr_outliers = series[(series < lower_bound) | (series > upper_bound)]
        
        # Z-score method
        mean_val = series.mean()
        std_val = series.std()
        if std_val > 0:
            z_scores = (series - mean_val) / std_val
            z_outliers = series[z_scores.abs() > 3]
        else:
            z_outliers = pd.Series([], dtype=float)

        outlier_present = not iqr_outliers.empty or not z_outliers.empty
        outlier_desc = (
            f"Detected {len(iqr_outliers)} outlier(s) using IQR, "
            f"{len(z_outliers)} using Z-score."
        ) if outlier_present else "No outliers detected."

        dist_summary.append({
            "parameter": param,
            "column": col_name,
            "skewness": round(skew_val, 4),
            "skewness_classification": skew_label,
            "iqr_outliers_count": len(iqr_outliers),
            "z_outliers_count": len(z_outliers),
            "outlier_presence": outlier_present
        })

        text_lines.append(f"\nParameter: {param} ({col_name})")
        text_lines.append(f"  - Skewness: {round(skew_val, 4)} ({skew_label})")
        text_lines.append(f"  - Outliers: {outlier_desc}")
        if not iqr_outliers.empty:
            text_lines.append(f"  - IQR Outlier Values: {list(iqr_outliers.round(2).values)}")

        # 3. Visualizations (Histogram and Boxplot)
        png_hist = os.path.join(dist_chart_dir, f"{param.replace(' ', '_').lower()}_histogram.png")
        plot_histogram(series, param, png_hist)

        png_box = os.path.join(dist_chart_dir, f"{param.replace(' ', '_').lower()}_boxplot.png")
        plot_boxplot(series, param, png_box)

    # Save summary report
    txt_path = os.path.join(output_dir, "distribution_summary.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(text_lines))
    print(f"[OK] Saved distribution summary text report -> {txt_path}")

    # Save summary JSON
    json_path = os.path.join(output_dir, "distribution_summary.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(dist_summary, f, indent=4)
    print(f"[OK] Saved distribution summary JSON -> {json_path}")

    return dist_summary
