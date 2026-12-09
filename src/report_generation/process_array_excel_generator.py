# process_array_excel_generator.py
import os
import json
import socket
import platform
import pandas as pd

from src.database.performance_monitor import get_device_id

from openpyxl import load_workbook
from openpyxl.styles import (

    Font,

    PatternFill,

    Alignment,

    Border,

    Side
)

from openpyxl.utils import get_column_letter


def format_pdf_date(date_str):
    if not date_str or not isinstance(date_str, str):
        return ""
    if date_str.startswith("D:"):
        date_str = date_str[2:]
    
    date_str = date_str.strip()
    if len(date_str) >= 8 and date_str[:8].isdigit():
        year = date_str[0:4]
        month = date_str[4:6]
        day = date_str[6:8]
        
        hour = "00"
        minute = "00"
        second = "00"
        
        if len(date_str) >= 14 and date_str[8:14].isdigit():
            hour = date_str[8:10]
            minute = date_str[10:12]
            second = date_str[12:14]
            
        tz = ""
        if "+" in date_str:
            tz_part = date_str.split("+")[1].replace("'", "")
            tz = f" +{tz_part}"
        elif "-" in date_str:
            tz_part = date_str.split("-")[1].replace("'", "")
            tz = f" -{tz_part}"
            
        return f"{year}-{month}-{day} {hour}:{minute}:{second}{tz}"
    return date_str


def normalize_processing_pipeline(raw_value):
    if not raw_value:
        return ""
    normalized = str(raw_value).strip().lower().replace(" ", "_")
    if normalized in ["digital_pipeline", "save_as_pipeline"]:
        return "save_as_pipeline"
    if normalized in ["scanned_pipeline", "print_as_pipeline"]:
        return "print_as_pipeline"
    return str(raw_value)


def normalize_extraction_mode(raw_value):
    if not raw_value:
        return ""
    normalized = str(raw_value).strip().lower()
    if normalized in ["digital", "direct", "direct_extraction", "direct extraction"]:
        return "direct extraction"
    if normalized in ["ocr", "ocr_extraction", "ocr extraction"]:
        return "ocr extraction"
    return str(raw_value)


# =========================================================
# GENERATE PROCESS ARRAY EXCEL
# =========================================================

def save_process_array_to_excel(records, output_excel_path):
    if not records:
        return None
    
    # DATAFRAME
    df = pd.DataFrame(records)
    
    # OUTPUT DIRECTORY
    os.makedirs(os.path.dirname(output_excel_path), exist_ok=True)
    
    # SAVE EXCEL
    df.to_excel(output_excel_path, index=False)
    
    # LOAD WORKBOOK
    workbook = load_workbook(output_excel_path)
    worksheet = workbook.active
    
    # STYLES
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=12)
    center_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin")
    )
    
    # FORMAT HEADER
    for cell in worksheet[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_alignment
        cell.border = thin_border
        
    # FORMAT DATA CELLS
    for row in worksheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = center_alignment
            cell.border = thin_border
            
    # AUTO COLUMN WIDTH
    for column_cells in worksheet.columns:
        max_length = 0
        column = column_cells[0].column
        column_letter = get_column_letter(column)
        for cell in column_cells:
            try:
                cell_value = str(cell.value)
                if len(cell_value) > max_length:
                    max_length = len(cell_value)
            except Exception:
                pass
        adjusted_width = min(max_length + 5, 50)
        worksheet.column_dimensions[column_letter].width = adjusted_width
        
    # FREEZE HEADER
    worksheet.freeze_panes = "A2"
    
    # ROW HEIGHT
    worksheet.row_dimensions[1].height = 30
    
    # SAVE FORMATTED EXCEL
    try:
        workbook.save(output_excel_path)
        print(f"\nPROCESS ARRAY EXCEL SAVED -> {output_excel_path}")
    except PermissionError:
        print(f"\n[WARNING] Permission Denied: Could not save to '{output_excel_path}'.")
        print("This usually happens because the Excel file is currently open in Microsoft Excel.")
        alt_path = output_excel_path.replace(".xlsx", "_copy.xlsx")
        try:
            workbook.save(alt_path)
            print(f"[OK] Successfully saved copy to alternative path -> {alt_path}")
        except Exception as alt_err:
            print(f"[ERROR] Also failed to save to alternative path '{alt_path}': {alt_err}")
            raise PermissionError(f"Could not save Excel file. Original error: Permission denied for '{output_excel_path}'. Please close the file if it is open in Excel!")
            
    return df


def generate_process_array_excel(
    process_array_json,
    output_excel_path,
    batch_id=None,
    master_output_path=None
):
    # =====================================================
    # LOAD JSON
    # =====================================================
    with open(
        process_array_json,
        "r",
        encoding="utf-8"
    ) as f:
        process_array = json.load(f)

    # =====================================================
    # EXTRACT IMPORTANT FIELDS
    # =====================================================
    records = []

    for item in process_array:
        complete_metadata = item.get("complete_metadata", {})
        standard_metadata = complete_metadata.get("standard_metadata", {})

        # Resolve Sample ID and Report Number dynamically from consolidated_report.json if it exists
        clean_name = os.path.splitext(item.get("file_name", ""))[0]
        final_json_path = os.path.join("processed_data/json", clean_name, "consolidated_report.json")
        sample_id = "N/A"
        report_no = "N/A"
        proc_status = "Awaiting Extraction"
        
        if os.path.exists(final_json_path):
            try:
                with open(final_json_path, "r", encoding="utf-8") as f:
                    f_data = json.load(f)
                    sample_id = f_data.get("sample_id") or f_data.get("Sample ID") or "N/A"
                    report_no = f_data.get("report_no") or f_data.get("Report No") or "N/A"
                    proc_status = "Completed"
            except Exception:
                pass
                
        if not item.get("is_valid_pdf", False):
            proc_status = "Rejected"

        is_duplicate = item.get("is_duplicate", False)
        if is_duplicate:
            proc_status = "Skipped"

        pdf_type_raw = item.get("pdf_type")
        if pdf_type_raw == "save_as_pdfs":
            classification = "Save As PDF"
        elif pdf_type_raw == "print_to_pdfs":
            classification = "Print To PDF"
        elif pdf_type_raw:
            classification = pdf_type_raw.replace("_pdf", "").title()
        else:
            classification = "Unknown"

        record = {
            "System Name": socket.gethostname(),
            "System UUID": get_device_id(),
            "Operating System": f"{platform.system()} {platform.release()}",
            "Batch ID": item.get("batch_id", "N/A"),
            "PDF Name": item.get("file_name"),
            "Classification": classification,
            "Valid PDF": item.get("is_valid_pdf"),
            "PDF Size (KB)": round(
                float(item.get("file_size_mb", 0)) * 1024,
                2
            ) if item.get("file_size_mb") is not None else 0.0,
            "Extraction Mode": normalize_extraction_mode(item.get("extraction_mode")),
            "Document Category": item.get("document_category"),
            "PDF Type": item.get("pdf_type"),
            "PDF Origin": item.get("pdf_origin"),
            "Processing Pipeline": normalize_processing_pipeline(item.get("processing_pipeline")),
            "Title": standard_metadata.get("title", ""),
            "Author": standard_metadata.get("author", ""),
            "Creator": standard_metadata.get("creator", ""),
            "Producer": standard_metadata.get("producer", ""),
            "Creation Date": format_pdf_date(
                standard_metadata.get("creationDate")
            ) if standard_metadata.get("creationDate") else "",
            "Modified Date": format_pdf_date(
                standard_metadata.get("modDate")
            ) if standard_metadata.get("modDate") else "",
        }
        records.append(record)

    # =====================================================
    # SAVE MASTER PROCESS ARRAY
    # =====================================================
    master_path = master_output_path or output_excel_path
    if master_output_path is None:
        if "ProcessedFileMetadata_Master.xlsx" not in master_path and "ProcessedFileMetadata.xlsx" in master_path:
            master_path = master_path.replace("ProcessedFileMetadata.xlsx", "ProcessedFileMetadata_Master.xlsx")
        elif "ProcessedFileMetadata_Master.xlsx" not in master_path:
            master_path = os.path.join(os.path.dirname(output_excel_path), "ProcessedFileMetadata_Master.xlsx")
        
    master_df = save_process_array_to_excel(records, master_path)

    # =====================================================
    # SAVE BATCH PROCESS ARRAY
    # =====================================================
    if batch_id:
        batch_records = [r for r in records if r.get("Batch ID") == batch_id]
        if batch_records:
            batch_path = output_excel_path
            save_process_array_to_excel(batch_records, batch_path)

    return master_df
