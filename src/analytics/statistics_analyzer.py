# src/analytics/statistics_analyzer.py
import os
import re
import json
import numpy as np
import pandas as pd
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import openpyxl

def clean_numeric(val):
    if val is None or pd.isna(val):
        return None
    val_str = str(val).strip()
    if val_str.lower() in ["n/a", "na", "", "none", "nan", "null"]:
        return None
    # Strip symbols and comparison operators
    val_str = val_str.replace("<", "").replace(">", "").replace("=", "").strip()
    # Find first match of numeric decimal/integer
    match = re.search(r"[-+]?\d*\.\d+|\d+", val_str)
    if match:
        try:
            return float(match.group())
        except ValueError:
            return None
    return None

COLUMN_ALIASES = {
    "ph": ["ph", "4 p at 25c", "4 ph at 25c", "ph at 25c", "ph value", "apparent ph"],
    "total dissolved solids": ["total dissolved solids", "tds", "total dissolved solid"],
    "total hardness": ["total hardness", "hardness", "total hardness as caco3"],
    "electrical conductivity": ["electrical conductivity", "conductivity", "ec"],
    "turbidity": ["turbidity", "turbid"],
    "chloride": ["chloride", "chlorides"],
    "fluoride": ["fluoride", "fluorides"],
    "sulphate": ["sulphate", "sulphates", "sulfate", "sulfates"],
    "iron": ["iron", "fe"],
    "calcium": ["calcium", "ca"],
    "magnesium": ["magnesium", "mg"],
    "nitrate": ["nitrate", "nitrates"],
    "nitrite": ["nitrite", "nitrites"],
    "manganese": ["manganese", "mn"],
    "sodium": ["sodium", "na"],
    "potassium": ["potassium", "k"]
}

def resolve_column(param, df_cols_lower):
    param_clean = param.lower().replace("_", " ").strip()
    
    # 1. Direct checks
    for key in [param_clean, param.lower(), param]:
        if key in df_cols_lower:
            return df_cols_lower[key]
            
    # 2. Alias checks
    if param_clean in COLUMN_ALIASES:
        for alias in COLUMN_ALIASES[param_clean]:
            if alias in df_cols_lower:
                return df_cols_lower[alias]
                
    return None

def analyze_statistics(df, config, output_dir):
    """
    Computes statistical summary for numerical parameters.
    Saves Excel and JSON summaries under output_dir.
    """
    # 1. Read parameters of interest
    bis_standards = config.get("bis_standards", {})
    parameters = list(bis_standards.keys())

    # We map parameters to their matching columns (case/space-insensitive)
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}
    
    stats_data = []

    for param in parameters:
        col_name = resolve_column(param, df_cols_lower)
        
        if not col_name:
            # Column not in report
            continue
            
        # Clean series to numeric
        series = df[col_name].apply(clean_numeric)
        numeric_series = series.dropna()

        total_count = len(df)
        missing_count = total_count - len(numeric_series)
        pct_missing = round((missing_count / total_count) * 100, 2) if total_count > 0 else 100.0

        if len(numeric_series) == 0:
            # Parameter exists but has no numeric values
            stats_data.append({
                "Parameter": col_name,
                "Count": 0,
                "Mean": "N/A",
                "Median": "N/A",
                "Mode": "N/A",
                "Minimum": "N/A",
                "Maximum": "N/A",
                "Std Deviation": "N/A",
                "Variance": "N/A",
                "Missing Values": missing_count,
                "Percent Missing": pct_missing
            })
            continue

        mean_val = round(float(numeric_series.mean()), 4)
        median_val = round(float(numeric_series.median()), 4)
        
        # Calculate mode safely
        try:
            mode_series = numeric_series.mode()
            mode_val = round(float(mode_series.iloc[0]), 4) if not mode_series.empty else "N/A"
        except Exception:
            mode_val = "N/A"
            
        min_val = round(float(numeric_series.min()), 4)
        max_val = round(float(numeric_series.max()), 4)
        std_val = round(float(numeric_series.std()), 4) if len(numeric_series) > 1 else 0.0
        var_val = round(float(numeric_series.var()), 4) if len(numeric_series) > 1 else 0.0

        stats_data.append({
            "Parameter": col_name,
            "Count": len(numeric_series),
            "Mean": mean_val,
            "Median": median_val,
            "Mode": mode_val,
            "Minimum": min_val,
            "Maximum": max_val,
            "Std Deviation": std_val,
            "Variance": var_val,
            "Missing Values": missing_count,
            "Percent Missing": pct_missing
        })

    if not stats_data:
        print("[WARNING] No statistical columns identified.")
        return None

    stats_df = pd.DataFrame(stats_data)
    
    # 2. Save JSON Summary
    os.makedirs(output_dir, exist_ok=True)
    json_path = os.path.join(output_dir, "statistical_summary.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(stats_data, f, indent=4, default=str)
    print(f"[OK] Saved statistical JSON summary -> {json_path}")

    # 3. Save Excel Summary (Formatted)
    excel_path = os.path.join(output_dir, "statistical_summary.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Statistical Summary"

    # Styling constants
    header_fill = PatternFill("solid", start_color="1F4E78") # Deep Slate Blue
    font_header = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    
    even_fill = PatternFill("solid", start_color="F2F5F9")
    odd_fill = PatternFill("solid", start_color="FFFFFF")

    # Headers
    headers = list(stats_df.columns)
    ws.row_dimensions[1].height = 26
    for col_idx, h_text in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h_text)
        cell.font = font_header
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border

    # Data
    for row_idx, (_, row) in enumerate(stats_df.iterrows(), start=2):
        ws.row_dimensions[row_idx].height = 20
        fill = even_fill if row_idx % 2 == 0 else odd_fill
        
        for col_idx, col_name in enumerate(headers, start=1):
            val = row[col_name]
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = body_font
            cell.fill = fill
            cell.border = border
            
            if col_name == "Parameter":
                cell.alignment = left
            else:
                cell.alignment = center

    # Autofit
    for column_cells in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column_cells[0].column)
        for cell in column_cells:
            try:
                val_str = str(cell.value)
                if val_str:
                    max_length = max(max_length, len(val_str))
            except Exception:
                pass
        ws.column_dimensions[column_letter].width = min(max(max_length + 4, 12), 45)

    ws.freeze_panes = "B2"
    
    try:
        wb.save(excel_path)
        print(f"[OK] Saved statistical Excel summary -> {excel_path}")
    except PermissionError:
        alt_path = excel_path.replace(".xlsx", "_copy.xlsx")
        wb.save(alt_path)
        print(f"[WARNING] Original statistical summary path locked, saved copy -> {alt_path}")
        
    return stats_df
