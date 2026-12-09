# src/analytics/parameter_rankings_analyzer.py
import os
import numpy as np
import pandas as pd
from src.analytics.statistics_analyzer import clean_numeric
from src.analytics.trend_analyzer import extract_row_date
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import openpyxl

def generate_parameter_rankings(df, config, output_dir):
    """
    Extracts Top 10 highest values for TDS, Hardness, and Chloride.
    Saves lists under output_dir/parameter_rankings.xlsx.
    """
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}
    
    # Target columns
    targets = {
        "Total Dissolved Solids": "TDS Rankings",
        "Total Hardness": "Hardness Rankings",
        "Chloride": "Chloride Rankings"
    }

    wb = openpyxl.Workbook()
    first_sheet = True

    # Common styling
    header_fill = PatternFill("solid", start_color="1F4E78")
    font_header = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    even_fill = PatternFill("solid", start_color="F2F5F9")
    odd_fill = PatternFill("solid", start_color="FFFFFF")

    # Resolve core details columns
    sample_id_col = df_cols_lower.get("sample id", "sample_id")
    pdf_name_col = df_cols_lower.get("pdf name", "pdf_name")

    for param_key, sheet_title in targets.items():
        from src.analytics.statistics_analyzer import resolve_column
        col_name = resolve_column(param_key, df_cols_lower)

        if not col_name:
            continue

        # Extract values
        df_rank = df.copy()
        df_rank["_clean_val"] = df_rank[col_name].apply(clean_numeric)
        df_rank = df_rank.dropna(subset=["_clean_val"])
        
        # Sort descending
        df_rank = df_rank.sort_values(by="_clean_val", ascending=False).head(10)
        
        # Build tabular rankings
        rank_data = []
        for rank_num, (_, row) in enumerate(df_rank.iterrows(), start=1):
            s_id = row.get(sample_id_col) or row.get("sample_id") or "N/A"
            pdf_n = row.get(pdf_name_col) or row.get("pdf_name") or "N/A"
            parsed_dt = extract_row_date(row, df_cols_lower)
            date_str = parsed_dt.strftime("%d-%m-%Y") if parsed_dt else "N/A"
            
            rank_data.append({
                "Rank": rank_num,
                "Sample ID": s_id,
                "PDF Name": pdf_n,
                "Date": date_str,
                f"{param_key} Value": row["_clean_val"]
            })

        rank_df = pd.DataFrame(rank_data)

        # Create sheet
        if first_sheet:
            ws = wb.active
            ws.title = sheet_title
            first_sheet = False
        else:
            ws = wb.create_sheet(title=sheet_title)

        ws.row_dimensions[1].height = 26
        
        # Headers
        for col_idx, h_name in enumerate(rank_df.columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=h_name)
            cell.font = font_header
            cell.fill = header_fill
            cell.alignment = center
            cell.border = border

        # Data rows
        for row_idx, (_, row_vals) in enumerate(rank_df.iterrows(), start=2):
            ws.row_dimensions[row_idx].height = 20
            fill = even_fill if row_idx % 2 == 0 else odd_fill
            
            # Highlight Top 3
            if row_vals["Rank"] <= 3:
                row_fill = PatternFill("solid", start_color="FEF2F2") # soft warning red
                rank_font = Font(name="Arial", size=10, bold=True, color="991B1B")
            else:
                row_fill = fill
                rank_font = body_font

            for col_idx, col_name in enumerate(rank_df.columns, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=row_vals[col_name])
                cell.border = border
                cell.fill = row_fill
                
                if col_name == "Rank":
                    cell.font = rank_font
                    cell.alignment = center
                elif col_name in ["Sample ID", "PDF Name"]:
                    cell.font = body_font
                    cell.alignment = left
                else:
                    cell.font = body_font
                    cell.alignment = center

        # Autofit columns
        for column_cells in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in column_cells)
            ws.column_dimensions[get_column_letter(column_cells[0].column)].width = max(max_len + 4, 12)
            
        ws.freeze_panes = "A2"

    excel_path = os.path.join(output_dir, "parameter_rankings.xlsx")
    try:
        wb.save(excel_path)
        print(f"[OK] Saved parameter rankings Excel report -> {excel_path}")
    except PermissionError:
        alt_path = excel_path.replace(".xlsx", "_copy.xlsx")
        wb.save(alt_path)
        print(f"[WARNING] Original parameter rankings path locked, saved copy -> {alt_path}")
        
    return excel_path
