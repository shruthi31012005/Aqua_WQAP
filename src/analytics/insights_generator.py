# src/analytics/insights_generator.py
import os
import json
import numpy as np
import pandas as pd
from src.analytics.statistics_analyzer import clean_numeric, resolve_column

def calculate_water_quality_health_score(row, config, df_cols_lower):
    """
    Calculates a sample's Water Quality Health Score (0-100) based on
    pH, TDS, Total Hardness, Chloride, Fluoride, and Sulphate.
    """
    weights_dict = config.get("water_quality_score_weights", {})
    standards = config.get("bis_standards", {})

    total_weight = 0.0
    weighted_score_sum = 0.0

    for param, weight in weights_dict.items():
        # Resolve column in row
        col_name = resolve_column(param, df_cols_lower)

        if col_name is None or col_name not in row:
            continue

        raw_val = row[col_name]
        val = clean_numeric(raw_val)
        if val is None:
            continue

        # Get standards for the parameter
        limits = standards.get(param, {})
        acc_max = limits.get("acceptable_max")
        per_max = limits.get("permissible_max")
        acc_min = limits.get("acceptable_min")
        per_min = limits.get("permissible_min")

        q_i = 100.0 # Sub-score

        if param == "ph":
            # pH scoring
            a_min = acc_min if acc_min is not None else 6.5
            a_max = acc_max if acc_max is not None else 8.5
            if a_min <= val <= a_max:
                q_i = 100.0
            elif val < a_min:
                q_i = max(0.0, 100.0 - 100.0 * ((a_min - val) / 1.5))
            else:
                q_i = max(0.0, 100.0 - 100.0 * ((val - a_max) / 1.5))
        else:
            # Other parameters: TDS, Hardness, Chloride, Fluoride, Sulphate
            limit_acc = acc_max if acc_max is not None else 100.0
            limit_per = per_max if per_max is not None else limit_acc

            if val <= limit_acc:
                q_i = 100.0
            elif limit_acc < val <= limit_per:
                # Decay between 100 and 50
                denom = limit_per - limit_acc
                if denom > 0:
                    q_i = 100.0 - 50.0 * ((val - limit_acc) / denom)
                else:
                    q_i = 50.0
            else:
                # Decay from 50 to 0 (reaches 0 at 2 * limit_per)
                q_i = max(0.0, 50.0 - 50.0 * ((val - limit_per) / limit_per))

        weighted_score_sum += (q_i * weight)
        total_weight += weight

    if total_weight > 0:
        return round(weighted_score_sum / total_weight, 2)
    return None

def generate_insights(df, config, output_dir):
    """
    Analyzes parameters, generates insights text + JSON, and saves files.
    """
    bis_standards = config.get("bis_standards", {})
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}
    
    # 1. Calculate health score for each row
    health_scores = []
    for _, row in df.iterrows():
        score = calculate_water_quality_health_score(row, config, df_cols_lower)
        health_scores.append(score)
    
    # Put scores back into dataframe for downstream tasks
    df["water_quality_health_score"] = health_scores
    valid_scores = [s for s in health_scores if s is not None]
    avg_health_score = round(float(np.mean(valid_scores)), 2) if valid_scores else 100.0

    insights = []
    text_lines = []

    text_lines.append("==================================================================")
    text_lines.append("AQUA WQAP AUTOMATED WATER QUALITY INSIGHTS")
    text_lines.append("==================================================================")
    text_lines.append(f"Average Water Quality Health Score: {avg_health_score} / 100\n")

    # Parameter Specific Insights
    # pH
    ph_col = resolve_column("ph", df_cols_lower)
    if ph_col:
        ph_series = df[ph_col].apply(clean_numeric).dropna()
        if not ph_series.empty:
            avg_ph = round(float(ph_series.mean()), 2)
            limits = bis_standards.get("ph", {})
            min_lim = limits.get("acceptable_min", 6.5)
            max_lim = limits.get("acceptable_max", 8.5)
            
            in_range = ph_series[(ph_series >= min_lim) & (ph_series <= max_lim)]
            pct_in_range = round((len(in_range) / len(ph_series)) * 100, 2)
            
            obs = f"Average pH is {avg_ph}. {pct_in_range}% of samples are within the acceptable BIS pH range ({min_lim} - {max_lim})."
            insights.append({"parameter": "ph", "insight": obs, "type": "info"})
            text_lines.append(f"• {obs}")

    # TDS
    tds_col = resolve_column("total dissolved solids", df_cols_lower)
    if tds_col:
        tds_series = df[tds_col].apply(clean_numeric).dropna()
        if not tds_series.empty:
            limits = bis_standards.get("total dissolved solids", {})
            acc_lim = limits.get("acceptable_max", 500)
            per_lim = limits.get("permissible_max", 2000)
            
            exceed_acc = len(tds_series[tds_series > acc_lim])
            exceed_per = len(tds_series[tds_series > per_lim])
            
            obs = f"{exceed_acc} samples exceed the acceptable TDS limit of {acc_lim} mg/L, with {exceed_per} sample(s) exceeding the permissible limit of {per_lim} mg/L."
            insights.append({"parameter": "total dissolved solids", "insight": obs, "type": "warning" if exceed_acc > 0 else "info"})
            text_lines.append(f"• {obs}")

    # Hardness
    hard_col = resolve_column("total hardness", df_cols_lower)
    if hard_col:
        hard_series = df[hard_col].apply(clean_numeric).dropna()
        if not hard_series.empty:
            limits = bis_standards.get("total hardness", {})
            acc_lim = limits.get("acceptable_max", 200)
            
            exceed_acc = len(hard_series[hard_series > acc_lim])
            pct_exceed = round((exceed_acc / len(hard_series)) * 100, 2)
            
            obs = f"Hardness levels are elevated (exceed acceptable limit of {acc_lim} mg/L) in {pct_exceed}% of samples ({exceed_acc} samples)."
            insights.append({"parameter": "total hardness", "insight": obs, "type": "warning" if pct_exceed > 15 else "info"})
            text_lines.append(f"• {obs}")

    # Electrical Conductivity variation
    ec_col = resolve_column("electrical conductivity", df_cols_lower)
    if ec_col:
        ec_series = df[ec_col].apply(clean_numeric).dropna()
        if not ec_series.empty and len(ec_series) > 1:
            cv = ec_series.std() / ec_series.mean() if ec_series.mean() > 0 else 0
            if cv > 0.4:
                obs = f"Electrical Conductivity shows high variation across reports (Coefficient of Variation: {round(cv, 2)})."
                insights.append({"parameter": "electrical conductivity", "insight": obs, "type": "info"})
                text_lines.append(f"• {obs}")

    # General Health Score Insight
    if valid_scores:
        low_score_count = sum(1 for s in valid_scores if s < 80)
        pct_low = round((low_score_count / len(valid_scores)) * 100, 2)
        if low_score_count > 0:
            obs = f"{low_score_count} samples ({pct_low}%) received a Water Quality Health Score below 80/100, indicating potential concern."
            insights.append({"parameter": "health_score", "insight": obs, "type": "danger"})
            text_lines.append(f"• {obs}")
        else:
            obs = "All analyzed samples represent excellent water quality with health scores above 80/100."
            insights.append({"parameter": "health_score", "insight": obs, "type": "success"})
            text_lines.append(f"• {obs}")

    # Write text report
    os.makedirs(output_dir, exist_ok=True)
    txt_path = os.path.join(output_dir, "insights_report.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(text_lines))
    print(f"[OK] Saved insights text report -> {txt_path}")

    # Write JSON report
    json_path = os.path.join(output_dir, "insights_report.json")
    insights_data = {
        "average_health_score": avg_health_score,
        "observations": insights
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(insights_data, f, indent=4)
    print(f"[OK] Saved insights JSON report -> {json_path}")

    return insights_data
