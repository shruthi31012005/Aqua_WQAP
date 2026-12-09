# src/analytics/compliance_analyzer.py
import os
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from src.analytics.statistics_analyzer import clean_numeric
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import openpyxl

def analyze_compliance(df, config, output_dir, chart_dir):
    """
    Evaluates water parameter values against acceptable & permissible thresholds.
    Generates violation counts, percentages, pie/bar charts, and excel reports.
    """
    bis_standards = config.get("bis_standards", {})
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}
    
    compliance_records = []
    total_samples = len(df)
    
    # Track which samples have violations (overall safety)
    sample_violations = np.zeros(total_samples, dtype=int)
    
    for param, limits in bis_standards.items():
        from src.analytics.statistics_analyzer import resolve_column
        col_name = resolve_column(param, df_cols_lower)
                
        if not col_name:
            continue
            
        series = df[col_name].apply(clean_numeric)
        
        acc_min = limits.get("acceptable_min")
        acc_max = limits.get("acceptable_max")
        per_min = limits.get("permissible_min")
        per_max = limits.get("permissible_max")
        
        violations_acc = 0
        violations_per = 0
        tested_count = 0
        
        for idx, val in enumerate(series):
            if val is None or pd.isna(val):
                continue
            tested_count += 1
            
            # Check acceptable limits
            violated = False
            if acc_min is not None and val < acc_min:
                violated = True
            if acc_max is not None and val > acc_max:
                violated = True
                
            if violated:
                violations_acc += 1
                sample_violations[idx] += 1
                
            # Check permissible limits
            violated_per = False
            p_min = per_min if per_min is not None else acc_min
            p_max = per_max if per_max is not None else acc_max
            if p_min is not None and val < p_min:
                violated_per = True
            if p_max is not None and val > p_max:
                violated_per = True
                
            if violated_per:
                violations_per += 1

        pct_violations_acc = round((violations_acc / tested_count) * 100, 2) if tested_count > 0 else 0.0
        pct_violations_per = round((violations_per / tested_count) * 100, 2) if tested_count > 0 else 0.0
        compliant_count = tested_count - violations_acc

        compliance_records.append({
            "Parameter": param.title(),
            "Column Name": col_name,
            "Acceptable Limit": f"{acc_min} - {acc_max}" if acc_min is not None else f"<= {acc_max}",
            "Permissible Limit": f"{per_min} - {per_max}" if per_min is not None else f"<= {per_max}",
            "Tested Samples": tested_count,
            "Acceptable Violations": violations_acc,
            "Acceptable Violation %": pct_violations_acc,
            "Permissible Violations": violations_per,
            "Permissible Violation %": pct_violations_per,
            "Compliant Samples": compliant_count,
            "Non-Compliant Samples": violations_acc
        })

    compliance_df = pd.DataFrame(compliance_records)

    # Calculate overall compliance (a sample is compliant if it has 0 acceptable violations)
    compliant_samples_total = int(np.sum(sample_violations == 0))
    non_compliant_samples_total = total_samples - compliant_samples_total
    overall_compliance_pct = round((compliant_samples_total / total_samples) * 100, 2) if total_samples > 0 else 100.0

    # 1. Compliance Visualizations
    os.makedirs(chart_dir, exist_ok=True)
    
    # Pie chart for overall compliance
    png_pie = os.path.join(chart_dir, "compliance_pie_chart.png")
    from src.analytics.visualization_engine import plot_compliance_pie, plot_violations_bar
    plot_compliance_pie(compliant_samples_total, non_compliant_samples_total, total_samples, png_pie)

    # Bar chart for violations by parameter
    valid_records = [r for r in compliance_records if r["Acceptable Violations"] > 0]
    valid_records.sort(key=lambda x: x["Acceptable Violations"], reverse=True)
    bar_params = [r["Parameter"] for r in valid_records]
    bar_counts = [r["Acceptable Violations"] for r in valid_records]
    
    png_bar = os.path.join(chart_dir, "compliance_violations_bar_chart.png")
    plot_violations_bar(bar_params, bar_counts, png_bar)

    # 2. Save compliance Excel summary report
    excel_path = os.path.join(output_dir, "compliance_report.xlsx")
    wb = openpyxl.Workbook()
    
    # Sheet 1: Parameter Compliance
    ws = wb.active
    ws.title = "Parameter Compliance"
    ws.row_dimensions[1].height = 26
    
    header_fill = PatternFill("solid", start_color="1F4E78")
    font_header = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    
    even_fill = PatternFill("solid", start_color="F2F5F9")
    odd_fill = PatternFill("solid", start_color="FFFFFF")

    headers = [h for h in compliance_df.columns if h != "Column Name"]
    for col_idx, h_name in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h_name)
        cell.font = font_header
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border
        
    for row_idx, (_, row) in enumerate(compliance_df.iterrows(), start=2):
        ws.row_dimensions[row_idx].height = 20
        fill = even_fill if row_idx % 2 == 0 else odd_fill
        
        # Check if parameter has violations
        has_v = row["Acceptable Violations"] > 0
        row_fill = PatternFill("solid", start_color="FEE2E2") if has_v else fill
        font_color = "991B1B" if has_v else "000000"
        cell_font = Font(name="Arial", size=10, bold=has_v, color=font_color)
        
        for col_idx, col_name in enumerate(headers, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=row[col_name])
            cell.border = border
            
            if col_name == "Parameter":
                cell.font = cell_font
                cell.fill = row_fill
                cell.alignment = left
            elif "Violation" in col_name and row[col_name] != 0 and col_name != "Permissible Limit":
                cell.font = cell_font
                cell.fill = row_fill
                cell.alignment = center
            else:
                cell.font = body_font
                cell.fill = fill
                cell.alignment = center

    # Autofit columns
    for column_cells in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in column_cells)
        ws.column_dimensions[get_column_letter(column_cells[0].column)].width = max(max_len + 4, 12)

    # Sheet 2: Overall Compliance Summary Card
    ws_summary = wb.create_sheet("Compliance Summary")
    ws_summary.row_dimensions[1].height = 24
    ws_summary.cell(row=1, column=1, value="Water Quality Summary Card").font = Font(name="Arial", size=12, bold=True)
    
    summary_metrics = [
        ("Total Water Samples Evaluated", total_samples),
        ("Fully Compliant Samples (Zero Violations)", compliant_samples_total),
        ("Non-Compliant Samples (At least One Violation)", non_compliant_samples_total),
        ("Overall Dataset Compliance Rate", f"{overall_compliance_pct}%")
    ]
    
    for idx, (lbl, val) in enumerate(summary_metrics, start=3):
        ws_summary.row_dimensions[idx].height = 20
        cell_lbl = ws_summary.cell(row=idx, column=1, value=lbl)
        cell_lbl.font = Font(name="Arial", size=10, bold=True)
        cell_val = ws_summary.cell(row=idx, column=2, value=val)
        cell_val.font = Font(name="Arial", size=10)
        
        # Color safety/danger
        if "Compliance Rate" in lbl:
            cell_val.font = Font(name="Arial", size=10, bold=True, color="065F46" if overall_compliance_pct >= 90 else "991B1B")

    ws_summary.column_dimensions["A"].width = 45
    ws_summary.column_dimensions["B"].width = 15
    ws.freeze_panes = "A2"

    try:
        wb.save(excel_path)
        print(f"[OK] Saved compliance Excel summary report -> {excel_path}")
    except PermissionError:
        alt_path = excel_path.replace(".xlsx", "_copy.xlsx")
        wb.save(alt_path)
        print(f"[WARNING] Original compliance path locked, saved copy -> {alt_path}")

    # 3. Save compliance JSON summary
    json_path = os.path.join(output_dir, "compliance_report.json")
    compliance_json = {
        "total_samples": total_samples,
        "compliant_samples": compliant_samples_total,
        "non_compliant_samples": non_compliant_samples_total,
        "overall_compliance_rate_pct": overall_compliance_pct,
        "parameter_compliance": compliance_records
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(compliance_json, f, indent=4)
    print(f"[OK] Saved compliance JSON report -> {json_path}")
    
    return compliance_json
