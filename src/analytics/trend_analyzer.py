# src/analytics/trend_analyzer.py
import os
import re
import json
import numpy as np
import pandas as pd
from src.analytics.statistics_analyzer import clean_numeric
from src.analytics.visualization_engine import plot_trend_line
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import openpyxl

def parse_date(date_val):
    if not date_val or pd.isna(date_val):
        return None
    date_str = str(date_val).strip()
    # Strip any time component if present
    date_str = date_str.split(" ")[0].strip()
    # Replace common separators
    date_str = date_str.replace("/", "-").strip()
    
    # Try formats
    for fmt in ["%d-%m-%Y", "%Y-%m-%d", "%m-%d-%Y", "%d-%b-%Y"]:
        try:
            return pd.to_datetime(date_str, format=fmt)
        except Exception:
            pass
            
    # Generic pandas parser fallback
    try:
        dt = pd.to_datetime(date_str, errors="coerce")
        if pd.notna(dt):
            return dt
    except Exception:
        pass
    return None

def extract_row_date(row, df_cols_lower):
    """
    Robust fallback: Collection Date -> Received Date -> Report Date -> None
    """
    fallbacks = ["collection date", "collection_date", "received date", "received_date", "report date", "report_date"]
    for date_key in fallbacks:
        col_name = df_cols_lower.get(date_key)
        if col_name and col_name in row and pd.notna(row[col_name]):
            parsed = parse_date(row[col_name])
            if parsed is not None:
                return parsed
    return None

def calculate_trend_classification(y_values):
    if len(y_values) <= 1:
        return 0.0, "Stable"
    x = np.arange(len(y_values))
    try:
        slope, _ = np.polyfit(x, y_values, 1)
    except Exception:
        slope = 0.0
        
    mean_val = np.mean(y_values)
    # Threshold for classification (1% of mean per month or 0.05 absolute)
    threshold = max(0.01 * abs(mean_val), 0.05) if mean_val != 0 else 0.05
    
    if slope > threshold:
        direction = "Increasing"
    elif slope < -threshold:
        direction = "Decreasing"
    else:
        direction = "Stable"
        
    return float(slope), direction

def analyze_trends(df, config, output_dir, chart_dir):
    """
    Aggregates reports monthly, calculates trends and saves excel + charts.
    """
    # Parameters to track
    parameters = ["pH", "Total Dissolved Solids", "Total Hardness", "Chloride"]
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}
    
    # 1. Add date fallback column
    row_dates = []
    for _, row in df.iterrows():
        dt = extract_row_date(row, df_cols_lower)
        row_dates.append(dt)
        
    df_temp = df.copy()
    df_temp["_parsed_date"] = row_dates
    # Drop rows without dates
    df_temp = df_temp.dropna(subset=["_parsed_date"])
    
    if df_temp.empty:
        print("[WARNING] Trend Analysis skipped: No valid dates found.")
        return None

    # Group by month string (YYYY-MM)
    df_temp["_year_month"] = df_temp["_parsed_date"].dt.strftime("%Y-%m")
    
    # Process each parameter
    from src.analytics.statistics_analyzer import resolve_column
    param_col_mapping = {}
    for param in parameters:
        col_name = resolve_column(param, df_cols_lower)
        if col_name:
            param_col_mapping[param] = col_name

    # Clean numeric columns in df_temp
    for param, col in param_col_mapping.items():
        df_temp[col] = df_temp[col].apply(clean_numeric)

    # Monthly aggregation
    grouped = df_temp.groupby("_year_month")
    
    # Build a dictionary to collect monthly averages
    months = sorted(list(grouped.groups.keys()))
    monthly_data = {"Year-Month": months}
    
    for param, col in param_col_mapping.items():
        monthly_data[param] = [round(float(grouped[col].mean().loc[m]), 4) if pd.notna(grouped[col].mean().loc[m]) else np.nan for m in months]

    monthly_df = pd.DataFrame(monthly_data)
    # Fill nan values with forward/backward fill to prevent breaks in calculations
    monthly_df = monthly_df.bfill().ffill()

    # Calculate MoM metrics and compile final results
    trend_metrics = {}
    
    for param in param_col_mapping.keys():
        values = monthly_df[param].values
        mom_changes = [0.0]
        growth_pcts = [0.0]
        
        for i in range(1, len(values)):
            prev = values[i-1]
            curr = values[i]
            change = curr - prev
            growth = (change / prev) * 100.0 if prev and not pd.isna(prev) else 0.0
            
            mom_changes.append(round(change, 4))
            growth_pcts.append(round(growth, 2))
            
        slope, direction = calculate_trend_classification(values)
        
        trend_metrics[param] = {
            "slope": slope,
            "direction": direction,
            "values": values,
            "mom": mom_changes,
            "growth": growth_pcts
        }

    # 2. Save Trend Visualizations
    trend_chart_dir = os.path.join(chart_dir, "trends")
    os.makedirs(trend_chart_dir, exist_ok=True)
    
    for param, metrics in trend_metrics.items():
        png_trend = os.path.join(trend_chart_dir, f"{param.replace(' ', '_').lower()}_trend.png")
        plot_trend_line(monthly_df["Year-Month"].tolist(), list(metrics["values"]), param, metrics["direction"], png_trend)

    # 3. Write Excel output
    excel_path = os.path.join(output_dir, "trend_analysis.xlsx")
    wb = openpyxl.Workbook()
    
    # Sheet 1: Monthly Averages
    ws_avg = wb.active
    ws_avg.title = "Monthly Averages"
    
    # Styling
    header_fill = PatternFill("solid", start_color="1F4E78")
    font_header = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    even_fill = PatternFill("solid", start_color="F2F5F9")
    odd_fill = PatternFill("solid", start_color="FFFFFF")

    # Header Row
    ws_avg.row_dimensions[1].height = 26
    for col_idx, col_name in enumerate(monthly_df.columns, start=1):
        cell = ws_avg.cell(row=1, column=col_idx, value=col_name)
        cell.font = font_header
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border
        
    # Data Rows
    for row_idx, (_, row) in enumerate(monthly_df.iterrows(), start=2):
        ws_avg.row_dimensions[row_idx].height = 20
        fill = even_fill if row_idx % 2 == 0 else odd_fill
        for col_idx, col_name in enumerate(monthly_df.columns, start=1):
            cell = ws_avg.cell(row=row_idx, column=col_idx, value=row[col_name])
            cell.font = body_font
            cell.fill = fill
            cell.border = border
            cell.alignment = center

    # Autofit ws_avg
    for column_cells in ws_avg.columns:
        max_len = max(len(str(cell.value or "")) for cell in column_cells)
        ws_avg.column_dimensions[get_column_letter(column_cells[0].column)].width = max(max_len + 4, 12)

    # Sheet 2: Trend Metrics
    ws_metrics = wb.create_sheet(title="Trend Classifications")
    ws_metrics.row_dimensions[1].height = 26
    
    metrics_headers = ["Parameter", "Slope Rate", "Trend Direction"]
    for col_idx, h in enumerate(metrics_headers, start=1):
        cell = ws_metrics.cell(row=1, column=col_idx, value=h)
        cell.font = font_header
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border

    row_i = 2
    for param, metrics in trend_metrics.items():
        ws_metrics.row_dimensions[row_i].height = 20
        fill = even_fill if row_i % 2 == 0 else odd_fill
        
        # Color specific to direction
        direction = metrics["direction"]
        dir_color = "FFFFFF"
        if direction == "Increasing":
            dir_fill = PatternFill("solid", start_color="FEE2E2") # Light red warning
            font_color = "991B1B"
        elif direction == "Decreasing":
            dir_fill = PatternFill("solid", start_color="D1FAE5") # Light green safety
            font_color = "065F46"
        else:
            dir_fill = fill
            font_color = "000000"
            
        c_param = ws_metrics.cell(row=row_i, column=1, value=param)
        c_param.font = body_font
        c_param.fill = fill
        c_param.border = border
        c_param.alignment = Alignment(horizontal="left", vertical="center")
        
        c_slope = ws_metrics.cell(row=row_i, column=2, value=round(metrics["slope"], 4))
        c_slope.font = body_font
        c_slope.fill = fill
        c_slope.border = border
        c_slope.alignment = center

        c_dir = ws_metrics.cell(row=row_i, column=3, value=direction)
        c_dir.font = Font(name="Arial", size=10, bold=True, color=font_color)
        c_dir.fill = dir_fill
        c_dir.border = border
        c_dir.alignment = center
        
        row_i += 1

    # Autofit ws_metrics
    for column_cells in ws_metrics.columns:
        max_len = max(len(str(cell.value or "")) for cell in column_cells)
        ws_metrics.column_dimensions[get_column_letter(column_cells[0].column)].width = max(max_len + 4, 15)

    ws_avg.freeze_panes = "A2"
    ws_metrics.freeze_panes = "A2"

    try:
        wb.save(excel_path)
        print(f"[OK] Saved trend analysis Excel report -> {excel_path}")
    except PermissionError:
        alt_path = excel_path.replace(".xlsx", "_copy.xlsx")
        wb.save(alt_path)
        print(f"[WARNING] Original trend path locked, saved copy -> {alt_path}")

    # Compile json
    json_path = os.path.join(output_dir, "trend_analysis.json")
    json_metrics = {
        "months": months,
        "parameters": {
            param: {
                "slope": metrics["slope"],
                "direction": metrics["direction"],
                "monthly_averages": list(metrics["values"]),
                "mom_changes": metrics["mom"],
                "growth_percentages": metrics["growth"]
            }
            for param, metrics in trend_metrics.items()
        }
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(json_metrics, f, indent=4)
        
    return json_metrics
