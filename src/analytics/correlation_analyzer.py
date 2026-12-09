# src/analytics/correlation_analyzer.py
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from src.analytics.statistics_analyzer import clean_numeric
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import openpyxl

def analyze_correlations(df, config, output_dir, chart_dir):
    """
    Performs Pearson correlation analysis on water parameters.
    Applies a missing-value threshold (removes variables with > 50% missing values).
    Saves a correlation heatmap and writes correlation_analysis.xlsx.
    """
    bis_standards = config.get("bis_standards", {})
    parameters = list(bis_standards.keys())
    
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}
    
    # 1. Clean numeric series
    cleaned_df = pd.DataFrame()
    for param in parameters:
        from src.analytics.statistics_analyzer import resolve_column
        col_name = resolve_column(param, df_cols_lower)
        if col_name:
            series = df[col_name].apply(clean_numeric)
            cleaned_df[param.title()] = series

    if cleaned_df.empty:
        print("[WARNING] Correlation skipped: No valid parameter columns found.")
        return None

    # Filter out columns with > 50% missing values
    threshold_limit = 0.50
    valid_cols = []
    total_len = len(cleaned_df)
    
    for col in cleaned_df.columns:
        missing_count = cleaned_df[col].isna().sum()
        pct_missing = missing_count / total_len if total_len > 0 else 1.0
        if pct_missing <= threshold_limit:
            valid_cols.append(col)
            
    filtered_df = cleaned_df[valid_cols]
    
    if filtered_df.shape[1] < 2:
        print(f"[WARNING] Correlation skipped: Only {filtered_df.shape[1]} columns had <= 50% missing values.")
        return None

    # 2. Compute Pearson Correlation Matrix
    corr_matrix = filtered_df.corr(method="pearson")
    
    # Get thresholds from config
    th = config.get("correlation_thresholds", {})
    strong_pos = th.get("strong_positive", 0.70)
    mod_pos = th.get("moderate_positive", 0.50)
    strong_neg = th.get("strong_negative", -0.70)
    mod_neg = th.get("moderate_negative", -0.50)

    # Compile relationships list
    relationships = []
    cols = list(corr_matrix.columns)
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            c1 = cols[i]
            c2 = cols[j]
            r_val = corr_matrix.loc[c1, c2]
            
            if pd.isna(r_val):
                continue
                
            # Classify
            classification = "Weak"
            if r_val >= strong_pos:
                classification = "Strong Positive"
            elif mod_pos <= r_val < strong_pos:
                classification = "Moderate Positive"
            elif r_val <= strong_neg:
                classification = "Strong Negative"
            elif strong_neg < r_val <= mod_neg:
                classification = "Moderate Negative"
                
            if classification != "Weak":
                relationships.append({
                    "Parameter 1": c1,
                    "Parameter 2": c2,
                    "Correlation (r)": round(float(r_val), 4),
                    "Relationship": classification
                })

    relationships_df = pd.DataFrame(relationships)

    # 3. Save Correlation Heatmap
    png_heatmap = os.path.join(chart_dir, "correlation_heatmap.png")
    from src.analytics.visualization_engine import plot_correlation_heatmap
    plot_correlation_heatmap(corr_matrix, png_heatmap)
    
    # 4. Save Excel summary
    excel_path = os.path.join(output_dir, "correlation_analysis.xlsx")
    wb = openpyxl.Workbook()
    
    # Sheet 1: Correlation Matrix Table
    ws_mat = wb.active
    ws_mat.title = "Correlation Matrix"
    ws_mat.row_dimensions[1].height = 26
    
    header_fill = PatternFill("solid", start_color="1F4E78")
    font_header = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    
    # Header cells (first column is label, then columns list)
    cell = ws_mat.cell(row=1, column=1, value="Parameters")
    cell.font = font_header
    cell.fill = PatternFill("solid", start_color="1B1D26") # Slightly darker
    cell.border = border
    cell.alignment = left
    
    for idx, col_name in enumerate(cols, start=2):
        cell = ws_mat.cell(row=1, column=idx, value=col_name)
        cell.font = font_header
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border

    # Fill Matrix Values
    even_fill = PatternFill("solid", start_color="F2F5F9")
    odd_fill = PatternFill("solid", start_color="FFFFFF")
    
    for row_idx, r_name in enumerate(cols, start=2):
        ws_mat.row_dimensions[row_idx].height = 20
        fill = even_fill if row_idx % 2 == 0 else odd_fill
        
        # Row header label
        cell = ws_mat.cell(row=row_idx, column=1, value=r_name)
        cell.font = Font(name="Arial", size=10, bold=True)
        cell.fill = PatternFill("solid", start_color="E2E8F0")
        cell.border = border
        cell.alignment = left
        
        for col_idx, col_name in enumerate(cols, start=2):
            val = corr_matrix.loc[r_name, col_name]
            cell = ws_mat.cell(row=row_idx, column=col_idx)
            cell.border = border
            cell.alignment = center
            cell.font = body_font
            
            if pd.isna(val):
                cell.value = "N/A"
                cell.fill = fill
            else:
                cell.value = round(float(val), 4)
                # Conditional background highlights based on correlation strength
                if val >= strong_pos:
                    cell.fill = PatternFill("solid", start_color="D1FAE5") # Soft green
                    cell.font = Font(name="Arial", size=10, bold=True, color="065F46")
                elif val <= strong_neg:
                    cell.fill = PatternFill("solid", start_color="FEE2E2") # Soft red
                    cell.font = Font(name="Arial", size=10, bold=True, color="991B1B")
                else:
                    cell.fill = fill

    # Autofit Matrix Sheet
    for column_cells in ws_mat.columns:
        max_len = max(len(str(cell.value or "")) for cell in column_cells)
        ws_mat.column_dimensions[get_column_letter(column_cells[0].column)].width = max(max_len + 4, 12)

    # Sheet 2: Relationships List
    ws_rel = wb.create_sheet(title="Significant Relationships")
    ws_rel.row_dimensions[1].height = 26
    
    rel_headers = ["Parameter 1", "Parameter 2", "Correlation (r)", "Relationship Strength"]
    for col_idx, h in enumerate(rel_headers, start=1):
        cell = ws_rel.cell(row=1, column=col_idx, value=h)
        cell.font = font_header
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border
        
    for r_idx, (_, row) in enumerate(relationships_df.iterrows(), start=2):
        ws_rel.row_dimensions[r_idx].height = 20
        fill = even_fill if r_idx % 2 == 0 else odd_fill
        
        rel_type = row["Relationship"]
        if "Positive" in rel_type:
            font_color = "065F46"
            cell_fill = PatternFill("solid", start_color="E6FDF4") if "Strong" in rel_type else fill
        else:
            font_color = "991B1B"
            cell_fill = PatternFill("solid", start_color="FEF2F2") if "Strong" in rel_type else fill
            
        c_font = Font(name="Arial", size=10, bold="Strong" in rel_type, color=font_color)
        
        c1 = ws_rel.cell(row=r_idx, column=1, value=row["Parameter 1"])
        c1.font = body_font; c1.fill = fill; c1.border = border; c1.alignment = left
        
        c2 = ws_rel.cell(row=r_idx, column=2, value=row["Parameter 2"])
        c2.font = body_font; c2.fill = fill; c2.border = border; c2.alignment = left
        
        c3 = ws_rel.cell(row=r_idx, column=3, value=row["Correlation (r)"])
        c3.font = c_font; c3.fill = cell_fill; c3.border = border; c3.alignment = center
        
        c4 = ws_rel.cell(row=r_idx, column=4, value=rel_type)
        c4.font = c_font; c4.fill = cell_fill; c4.border = border; c4.alignment = center

    # Autofit Relationship Sheet
    for column_cells in ws_rel.columns:
        max_len = max(len(str(cell.value or "")) for cell in column_cells)
        ws_rel.column_dimensions[get_column_letter(column_cells[0].column)].width = max(max_len + 4, 15)

    ws_mat.freeze_panes = "B2"
    ws_rel.freeze_panes = "A2"

    try:
        wb.save(excel_path)
        print(f"[OK] Saved correlation Excel analysis -> {excel_path}")
    except PermissionError:
        alt_path = excel_path.replace(".xlsx", "_copy.xlsx")
        wb.save(alt_path)
        print(f"[WARNING] Original correlation path locked, saved copy -> {alt_path}")
        
    return {
        "matrix": corr_matrix.to_dict(),
        "relationships": relationships
    }
