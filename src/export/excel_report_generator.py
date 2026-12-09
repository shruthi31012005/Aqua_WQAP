# excel_generator.py
import json
import pandas as pd
import os
import openpyxl

from openpyxl.styles import (

    PatternFill,

    Font,

    Alignment,

    Border,

    Side
)

from openpyxl.utils import (
    get_column_letter
)


# =========================================================
# FIXED AND DYNAMIC COLUMN CONFIGURATION
# =========================================================

BASE_COLUMNS = [
    "pdf_name",
    "pdf_size",
    "num_pages",
    "extraction_mode",
    "sample_id",
    "report_no",
    "received_date",
    "received_time",
    "collection_date",
    "collection_time",
    "chem_lab_temp",
    "bio_lab_temp",
    "test_package_code",
]

PREDEFINED_PHYSICAL = [
    "apparent colour",
    "colour hazen units",
    "odour",
    "turbidity",
    "ph",
    "electrical conductivity",
    "total dissolved solids",
    "total suspended solids"
]

PREDEFINED_CHEMICAL = [
    "total alkalinity",
    "total hardness",
    "calcium",
    "magnesium",
    "ammonical nitrogen",
    "total chlorine",
    "nitrate",
    "nitrite",
    "chloride",
    "fluoride",
    "sulphate",
    "iron",
    "manganese",
    "sodium",
    "sodium adsorption ratio",
    "potassium",
    "phosphates",
    "total oil and grease",
    "silica"
]

# PREDEFINED MICROBIOLOGICAL PARAMETERS (subset of chemical ones)
PREDEFINED_MICROBIOLOGICAL = [
    "mfc total coliforms",
    "esa total coliforms",
    "mfc e coli",
    "esa e coli",
    "aerobic microbial count",
    "thermotolerant coliforms"
]

# Pretty header name mappings for a polished look
PRETTY_HEADER_MAP = {
    "ph": "pH",
    "device id": "System UUID",
    "device name": "System Name",
    "operating system": "Operating System",
    "tds": "TDS",
    "tss": "TSS",
    "mfc e coli": "MFC E. Coli",
    "esa e coli": "ESA E. Coli",
    "mfc total coliforms": "MFC Total Coliforms",
    "esa total coliforms": "ESA Total Coliforms",
    "pdf type": "PDF Type",
    "valid pdf": "Valid PDF",
    "pdf size mb": "PDF Size (MB)",
    "pdf size": "PDF Size",
    "pdf name": "PDF Name",
    "num pages": "Num Pages",
    "report no": "Report No.",
    "sample id": "Sample ID",
    "chem lab temp": "Chem Lab Temp (°C)",
    "bio lab temp": "Bio Lab Temp (°C)",
    "test package code": "Test Package Code",
    "received date": "Received Date",
    "received time": "Received Time",
    "collection date": "Collection Date",
    "collection time": "Collection Time",
    "extraction mode": "Extraction Mode",
    "sodium adsorption ratio": "Sodium Adsorption Ratio (SAR)",
    "sar": "SAR",
}

def get_pretty_header(col):
    col_lower = col.replace("_", " ").lower()
    if col_lower in PRETTY_HEADER_MAP:
        return PRETTY_HEADER_MAP[col_lower]
    return col.replace("_", " ").title()

def determine_category(col_name):
    col_lower = col_name.strip().lower()
    
    # Report Details (Metadata & Laboratory Information)
    metadata_keys = {
        "device name", "device id", "operating os", "operating system",
        "pdf_name", "pdf_size", "num_pages", "extraction_mode",
        "sample_id", "report_no", "received_date", "received_time",
        "collection_date", "collection_time", "chem_lab_temp", "bio_lab_temp",
        "test_package_code", "pdf_size_mb", "upload_time", "created_time"
    }
    # Check if the column is in metadata_keys or is a base column (e.g. from BASE_COLUMNS)
    if col_lower in metadata_keys or col_name in BASE_COLUMNS:
        return "Report Details"
        
    # Microbiological Parameters
    micro_keywords = ["coliform", "e coli", "e. coli", "microbial", "bacteria", "bacterial", "cfu", "mpn", "viable count", "plate count", "yeast", "mold", "tvc", "hpc", "amc", "esa", "mfc"]
    if col_lower in [x.lower() for x in PREDEFINED_MICROBIOLOGICAL] or any(kw in col_lower for kw in micro_keywords):
        return "Microbiological Parameters"
        
    # Physical Parameters
    physical_keywords = ["colour", "color", "turbidity", "conductivity", "tds", "tss", "solids", "odor", "odour", "temp", "temperature"]
    if col_lower in [x.lower() for x in PREDEFINED_PHYSICAL] or col_lower == "ph" or any(kw in col_lower for kw in physical_keywords):
        return "Physical Parameters"
        
    # Fallback: Chemical Parameters
    return "Chemical Parameters"

def sort_group_columns(cols, category):
    if category == "Report Details":
        # Order: System metadata first, then BASE_COLUMNS, then any others
        order = ["System Name", "System UUID", "Operating System"] + BASE_COLUMNS
        order_lower = [x.lower() for x in order]
        
        predefined = []
        others = []
        for col in cols:
            col_lower = col.lower()
            if col_lower in order_lower:
                predefined.append((order_lower.index(col_lower), col))
            else:
                others.append(col)
        predefined.sort()
        others.sort()
        return [item[1] for item in predefined] + others
        
    elif category == "Physical Parameters":
        order_lower = [x.lower() for x in PREDEFINED_PHYSICAL]
        
        predefined = []
        others = []
        for col in cols:
            col_lower = col.lower()
            if col_lower in order_lower:
                predefined.append((order_lower.index(col_lower), col))
            else:
                others.append(col)
        predefined.sort()
        others.sort()
        return [item[1] for item in predefined] + others
        
    elif category == "Chemical Parameters":
        # Predefined chemical list (excluding microbiological)
        chem_order = [x for x in PREDEFINED_CHEMICAL if x not in PREDEFINED_MICROBIOLOGICAL]
        order_lower = [x.lower() for x in chem_order]
        
        predefined = []
        others = []
        for col in cols:
            col_lower = col.lower()
            if col_lower in order_lower:
                predefined.append((order_lower.index(col_lower), col))
            else:
                others.append(col)
        predefined.sort()
        others.sort()
        return [item[1] for item in predefined] + others
        
    elif category == "Microbiological Parameters":
        order_lower = [x.lower() for x in PREDEFINED_MICROBIOLOGICAL]
        
        predefined = []
        others = []
        for col in cols:
            col_lower = col.lower()
            if col_lower in order_lower:
                predefined.append((order_lower.index(col_lower), col))
            else:
                others.append(col)
        predefined.sort()
        others.sort()
        return [item[1] for item in predefined] + others

def is_column_active(series):
    # Determine if column has at least one non-empty value in the batch
    cleaned = series.dropna().astype(str).str.strip()
    active_vals = cleaned[~cleaned.str.lower().isin(["", "n/a", "none", "nan", "null"])]
    return not active_vals.empty


# =========================================================
# FLATTEN FINAL REPORT
# =========================================================

def flatten_report(json_data):
    row = {}

    # BASE FIELDS
    for field in BASE_COLUMNS:
        if field == "pdf_size":
            # Handle pdf_size: check for pdf_size (KB) or file_size (bytes) from consolidated_report
            if json_data.get("pdf_size") is not None:
                row[field] = json_data.get("pdf_size")
            elif json_data.get("file_size") is not None:
                # Convert bytes to KB for backwards compatibility
                row[field] = round(float(json_data.get("file_size")) / 1024, 2)
            else:
                row[field] = 0.0
        elif field == "pdf_name":
            row[field] = json_data.get("pdf_name") or json_data.get("file_name") or json_data.get("File Name") or ""
        elif field in ["chem_lab_temp", "bio_lab_temp"]:
            # Handle temperature fields that may be dictionaries (bottle-specific)
            temp_value = json_data.get(field)
            if isinstance(temp_value, dict):
                # Convert dict format {"B1": "32.9", "B2": "32.9"} to display string
                sorted_bottles = sorted(temp_value.items(), key=lambda x: int(x[0][1:]))
                display_str = ", ".join([f"{bottle}: {temp}°C" for bottle, temp in sorted_bottles])
                row[field] = display_str
            else:
                row[field] = temp_value if temp_value else ""
        else:
            row[field] = json_data.get(field)

    # PHYSICAL PARAMETERS
    physical = json_data.get("physical_parameters", {})
    for parameter, details in physical.items():
        if isinstance(details, dict):
            row[parameter] = details.get("value")

    # CHEMICAL PARAMETERS
    chemical = json_data.get("chemical_parameters", {})
    for parameter, details in chemical.items():
        if isinstance(details, dict):
            row[parameter] = details.get("value")

    return row


# =========================================================
# AUTO COLUMN WIDTH
# =========================================================

def auto_adjust_column_width(ws):
    for column_cells in ws.columns:
        max_length = 0
        column = column_cells[0].column
        column_letter = get_column_letter(column)

        for cell in column_cells:
            # Skip Row 1 (merged headers) for sizing to avoid over-stretching
            if ws.freeze_panes == "A3" and cell.row == 1:
                continue
            try:
                value = str(cell.value)
                if value:
                    max_length = max(max_length, len(value))
            except Exception:
                pass

        adjusted_width = min(max(max_length + 3, 12), 45)
        ws.column_dimensions[column_letter].width = adjusted_width


# =========================================================
# SAVE XLSX
# =========================================================

def save_xlsx(df, path, category_spans=None):
    # EMPTY CHECK
    if df.empty:
        print("\nNO DATA AVAILABLE FOR EXCEL")
        return

    # CREATE OUTPUT DIRECTORY
    os.makedirs(os.path.dirname(path), exist_ok=True)

    # WORKBOOK
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Water Reports"

    # COLORS FOR CATEGORY HEADERS
    CATEGORY_COLORS = {
        "Report Details": {
            "row1_fill": PatternFill("solid", start_color="1F4E78"), # Deep Slate Blue
            "row2_fill": PatternFill("solid", start_color="2B659C")  # Medium Slate Blue
        },
        "Physical Parameters": {
            "row1_fill": PatternFill("solid", start_color="2F5597"), # Navy Blue
            "row2_fill": PatternFill("solid", start_color="41719C")  # Soft Steel Blue
        },
        "Chemical Parameters": {
            "row1_fill": PatternFill("solid", start_color="375623"), # Dark Olive Green
            "row2_fill": PatternFill("solid", start_color="548235")  # Sage Green
        },
        "Microbiological Parameters": {
            "row1_fill": PatternFill("solid", start_color="833C0C"), # Deep Rust
            "row2_fill": PatternFill("solid", start_color="C65911")  # Dark Orange
        }
    }

    default_colors = {
        "row1_fill": PatternFill("solid", start_color="7F7F7F"),
        "row2_fill": PatternFill("solid", start_color="A6A6A6")
    }

    even_fill = PatternFill("solid", start_color="F2F5F9")
    odd_fill = PatternFill("solid", start_color="FFFFFF")

    # FONTS & ALIGNMENTS
    font_row1 = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    font_row2 = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10)

    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left = Alignment(horizontal="left", vertical="center", wrap_text=True)

    # BORDERS
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # WRITE HEADERS
    if category_spans:
        # Set heights for headers
        ws.row_dimensions[1].height = 28
        ws.row_dimensions[2].height = 26

        # Write Row 1 and Row 2
        for cat_name, start_col, end_col in category_spans:
            colors = CATEGORY_COLORS.get(cat_name, default_colors)
            r1_fill = colors["row1_fill"]
            r2_fill = colors["row2_fill"]

            # Row 1 (Merged Category Header)
            ws.cell(row=1, column=start_col, value=cat_name)
            if end_col > start_col:
                ws.merge_cells(start_row=1, start_column=start_col, end_row=1, end_column=end_col)

            # Apply style to all cells in Row 1 span
            for col_idx in range(start_col, end_col + 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.font = font_row1
                cell.fill = r1_fill
                cell.alignment = center
                cell.border = border

            # Row 2 (Sub-headers)
            for col_idx in range(start_col, end_col + 1):
                col_name = df.columns[col_idx - 1]
                pretty_name = get_pretty_header(col_name)

                if "EMPTY" in col_name:
                    pretty_name = col_name
                    fill_to_use = PatternFill("solid", start_color="7F7F7F")
                else:
                    fill_to_use = r2_fill

                cell = ws.cell(row=2, column=col_idx, value=pretty_name)
                cell.font = font_row2
                cell.fill = fill_to_use
                cell.alignment = center
                cell.border = border

        ws.freeze_panes = "A3"
        data_start_row = 3
    else:
        # Fallback to single-level header
        ws.row_dimensions[1].height = 28
        header_fill = PatternFill("solid", start_color="1F4E79")

        for col_idx, col in enumerate(df.columns, start=1):
            if "EMPTY" in col:
                col_name = col
                current_header_fill = PatternFill("solid", start_color="7F7F7F")
            else:
                col_name = get_pretty_header(col)
                current_header_fill = header_fill

            cell = ws.cell(row=1, column=col_idx, value=col_name)
            cell.font = font_row2
            cell.fill = current_header_fill
            cell.alignment = center
            cell.border = border

        ws.freeze_panes = "A2"
        data_start_row = 2

    # WRITE DATA
    for row_index, (_, row) in enumerate(df.iterrows(), start=data_start_row):
        ws.row_dimensions[row_index].height = 20
        fill = even_fill if row_index % 2 == 0 else odd_fill

        for col_idx, col in enumerate(df.columns, start=1):
            value = row[col]
            cell = ws.cell(row=row_index, column=col_idx, value=value)
            cell.font = body_font
            cell.fill = fill
            cell.border = border

            # LONG TEXT ALIGNMENT
            if isinstance(value, str):
                if len(value) > 20:
                    cell.alignment = left
                else:
                    cell.alignment = center
            else:
                cell.alignment = center

    # AUTO WIDTH
    auto_adjust_column_width(ws)

    # =========================================================
    # ADD POWER BI COMPATIBLE SHEET
    # =========================================================
    ws_pbi = wb.create_sheet(title="PowerBI_Data")
    ws_pbi.row_dimensions[1].height = 26

    # Colors and font styles for the single header row
    header_fill_pbi = PatternFill("solid", start_color="1F4E78") # Deep Slate Blue
    font_header_pbi = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font_pbi = Font(name="Arial", size=10)

    center_pbi = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_pbi = Alignment(horizontal="left", vertical="center", wrap_text=True)

    thin_pbi = Side(style="thin", color="BFBFBF")
    border_pbi = Border(left=thin_pbi, right=thin_pbi, top=thin_pbi, bottom=thin_pbi)

    # Alternate row colors
    even_fill_pbi = PatternFill("solid", start_color="F2F5F9")
    odd_fill_pbi = PatternFill("solid", start_color="FFFFFF")

    # Write Row 1 (Headers)
    for col_idx, col in enumerate(df.columns, start=1):
        pretty_name = get_pretty_header(col)
        cell = ws_pbi.cell(row=1, column=col_idx, value=pretty_name)
        cell.font = font_header_pbi
        cell.fill = header_fill_pbi
        cell.alignment = center_pbi
        cell.border = border_pbi

    ws_pbi.freeze_panes = "A2"

    # Write Data
    for row_index, (_, row) in enumerate(df.iterrows(), start=2):
        ws_pbi.row_dimensions[row_index].height = 20
        fill = even_fill_pbi if row_index % 2 == 0 else odd_fill_pbi

        for col_idx, col in enumerate(df.columns, start=1):
            value = row[col]
            cell = ws_pbi.cell(row=row_index, column=col_idx, value=value)
            cell.font = body_font_pbi
            cell.fill = fill
            cell.border = border_pbi

            # Text alignment
            if isinstance(value, str):
                if len(value) > 20:
                    cell.alignment = left_pbi
                else:
                    cell.alignment = center_pbi
            else:
                cell.alignment = center_pbi

    # AUTO WIDTH for PowerBI sheet
    auto_adjust_column_width(ws_pbi)

    # SAVE WORKBOOK
    try:
        wb.save(path)
        print(f"\nMASTER EXCEL SAVED -> {path}")
    except PermissionError:
        print(f"\n[WARNING] Permission Denied: Could not save to '{path}'.")
        print("This usually happens because the Excel pdf is currently open in Microsoft Excel.")
        alt_path = path.replace(".xlsx", "_copy.xlsx")
        try:
            wb.save(alt_path)
            print(f"[OK] Successfully saved copy to alternative path -> {alt_path}")
            print("Please close Microsoft Excel and copy/rename this pdf or re-run the miner.")
        except Exception as alt_err:
            print(f"[ERROR] Also failed to save to alternative path '{alt_path}': {alt_err}")
            raise PermissionError(f"Could not save Excel pdf. Original error: [Errno 13] Permission denied for '{path}'. Please close the pdf if it is open in Excel!")


# =========================================================
# GENERATE EXCEL FROM JSON REPORTS
# =========================================================

def generate_excel_from_jsons(json_folder, output_excel):
    rows = []

    # READ REPORT FOLDERS
    if not os.path.exists(json_folder):
        print(f"\nJSON FOLDER NOT FOUND: {json_folder}")
        return pd.DataFrame()

    for folder in os.listdir(json_folder):
        folder_path = os.path.join(json_folder, folder)
        if not os.path.isdir(folder_path):
            continue

        json_path = os.path.join(folder_path, "consolidated_report.json")
        if not os.path.exists(json_path):
            continue

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            flattened = flatten_report(data)
            rows.append(flattened)
        except Exception as e:
            print("\nFAILED TO LOAD REPORT")
            print(json_path)
            print(str(e))

    # EMPTY CHECK
    if not rows:
        print("\nNO FINAL REPORTS FOUND")
        return pd.DataFrame()

    # DATAFRAME
    df = pd.DataFrame(rows)

    # DYNAMIC COLUMNS COMPILATION & PRUNING
    active_cols = [col for col in df.columns if is_column_active(df[col])]

    # Group columns by category
    grouped_cols = {
        "Report Details": [],
        "Physical Parameters": [],
        "Chemical Parameters": [],
        "Microbiological Parameters": []
    }

    for col in active_cols:
        cat = determine_category(col)
        grouped_cols[cat].append(col)

    # Sort each category and build the final column list and spans
    ordered_categories = [
        "Report Details",
        "Physical Parameters",
        "Chemical Parameters",
        "Microbiological Parameters"
    ]

    final_active_cols = []
    category_spans = []

    current_idx = 1
    for cat in ordered_categories:
        cols_in_cat = grouped_cols[cat]
        if not cols_in_cat:
            continue
        sorted_cols = sort_group_columns(cols_in_cat, cat)
        final_active_cols.extend(sorted_cols)

        start_idx = current_idx
        end_idx = current_idx + len(sorted_cols) - 1
        category_spans.append((cat, start_idx, end_idx))
        current_idx = end_idx + 1

    # Reindex df to active sorted columns
    df = df[final_active_cols]

    # SAVE EXCEL
    save_xlsx(df, output_excel, category_spans=category_spans)

    return df


if __name__ == "__main__":
    generate_excel_from_jsons(
        json_folder="processed_data/json",
        output_excel="reports/master_reports/MasterWaterQualityReport.xlsx"
    )

