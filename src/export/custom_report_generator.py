# custom_excel.py
import os
import json
import pandas as pd
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from src.export.excel_report_generator import (
    BASE_COLUMNS,
    PREDEFINED_PHYSICAL,
    PREDEFINED_CHEMICAL,
    flatten_report,
    save_xlsx
)

def generate_custom_excel(selected_parameters, output_path, json_folder="processed_data/json", selected_report_types=None):
    """
    Generates a styled Excel sheet containing only the BASE_COLUMNS and selected_parameters.
    """
    rows = []
    
    if not os.path.exists(json_folder):
        print(f"JSON folder not found: {json_folder}")
        return False

    # 1. Read all final report JSONs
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
                
            # Flatten report to a row dictionary
            flattened = flatten_report(data)
            rows.append(flattened)
        except Exception as e:
            print(f"Failed to load JSON report {json_path}: {e}")
            
    if not rows:
        print("No final reports found for custom Excel generation")
        return False
        
    # 2. Build DataFrame
    df = pd.DataFrame(rows)
    
    # 2.1 Filter by selected report types
    from src.export.report_type_manager import filter_records_by_report_type
    df = filter_records_by_report_type(df, selected_report_types)
    
    # 3. Determine column ordering dynamically using determine_category & sort_group_columns
    from src.export.excel_report_generator import determine_category, sort_group_columns, save_xlsx
    
    # Group columns by category
    grouped_cols = {
        "Report Details": [],
        "Physical Parameters": [],
        "Chemical Parameters": [],
        "Microbiological Parameters": []
    }
    
    for col in selected_parameters:
        cat = determine_category(col)
        grouped_cols[cat].append(col)
            
    ordered_categories = [
        "Report Details",
        "Physical Parameters",
        "Chemical Parameters",
        "Microbiological Parameters"
    ]
    
    final_columns = []
    category_spans = []
    
    current_idx = 1
    for cat in ordered_categories:
        cols_in_cat = grouped_cols[cat]
        if not cols_in_cat:
            continue
        sorted_cols = sort_group_columns(cols_in_cat, cat)
        final_columns.extend(sorted_cols)
        
        start_idx = current_idx
        end_idx = current_idx + len(sorted_cols) - 1
        category_spans.append((cat, start_idx, end_idx))
        current_idx = end_idx + 1
        
    # Force columns to exist in dataframe
    for col in final_columns:
        if col not in df.columns:
            df[col] = None
            
    # Subset to reordered columns
    df_subset = df[final_columns]
    
    # Helper to check if a value is empty (None, NaN, "", " ", "N/A", "NA" case-insensitively and trimmed)
    def is_empty_value(val):
        if val is None:
            return True
        if pd.isna(val):
            return True
        if isinstance(val, str):
            v = val.strip()
            if v == "" or v.upper() in ("N/A", "NA"):
                return True
        return False

    # Calculate populated and empty columns counts for logging
    populated_count = 0
    empty_count = 0
    for col in final_columns:
        is_empty = True
        for val in df_subset[col]:
            if not is_empty_value(val):
                is_empty = False
                break
        if is_empty:
            empty_count += 1
        else:
            populated_count += 1
            
    # Add logging (Requirement 8)
    print(f"Columns with values: {populated_count}")
    print(f"Columns with no data: {empty_count}")
    try:
        from src.database.database_manager import log_application_message
        log_application_message(
            f"Compiled Custom Excel Report: {len(final_columns)} columns ({populated_count} populated, {empty_count} empty) -> {output_path}",
            "INFO"
        )
    except Exception as e:
        print(f"Failed to log to database: {e}")
        
    # 4. Save and style Excel with category spans
    save_xlsx(df_subset, output_path, category_spans=category_spans)
    return True
