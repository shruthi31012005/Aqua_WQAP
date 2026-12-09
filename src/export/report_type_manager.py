# src/export/report_type_manager.py
import os
import json
import time
import pandas as pd
from src.config.config_manager import ConfigManager
from src.database.database_manager import log_application_message

_cached_report_types = None
_cached_report_type_counts = {}
_cached_mtime = None
_cached_size = None

def get_available_report_types():
    """
    Reads the Master Report Excel pdf and extracts all unique, non-null values
    from the 'Test Package Code' column. Results are cached and only re-scanned
    if the Master Report pdf changes.
    """
    global _cached_report_types, _cached_report_type_counts, _cached_mtime, _cached_size
    
    # 1. Fetch the master report path from configuration
    config = ConfigManager().get_config("report_config")
    master_report_path = config.get("master_report_path", "reports/master_reports/MasterWaterQualityReport.xlsx")
    
    # 2. Check if pdf exists
    if not os.path.exists(master_report_path):
        return []
        
    try:
        # Get current PDF stats
        mtime = os.path.getmtime(master_report_path)
        size = os.path.getsize(master_report_path)
        
        # Check cache validity
        if _cached_report_types is not None and _cached_mtime == mtime and _cached_size == size:
            return _cached_report_types
            
        # 3. Read the Excel sheet
        df = pd.read_excel(master_report_path)
        
        # 3.1 Debugging output: Print all available Excel columns (Requirement 4)
        print("MASTER REPORT COLUMNS:")
        print(df.columns.tolist())
        
        # 4. Check if a valid report type column is present via smart column detection (Requirement 2)
        possible_cols = [
            "Test Package Code",
            "test_package_code",
            "test package code",
            "Package Code",
            "Test Package",
            "Package",
            "Report Type",
            "report_type",
            "Report Code",
            "Test Code"
        ]
        target_col = None
        for col in possible_cols:
            found_cols = [c for c in df.columns if str(c).strip().lower() == col.lower()]
            if found_cols:
                target_col = found_cols[0]
                break
                
        # If the target column is not found in the first row (e.g., due to category spans / multi-row headers),
        # try reading with header=1 (using the second row in the Excel sheet as the header).
        if target_col is None:
            print("Target column not found in row 0 headers. Trying row 1 (header=1)...")
            try:
                df_header1 = pd.read_excel(master_report_path, header=1)
                for col in possible_cols:
                    found_cols = [c for c in df_header1.columns if str(c).strip().lower() == col.lower()]
                    if found_cols:
                        target_col = found_cols[0]
                        df = df_header1
                        break
            except Exception as e:
                print(f"Error reading Excel sheet with header=1: {e}")
                
        # 4.1 Debugging output: Print detected column (Requirement 5)
        print("Detected Report Type Column:", target_col)
                
        if target_col is None:
            available_cols = df.columns.tolist()
            err_msg = (
                f"No valid Report Type column found in Master Report. Checked options: {possible_cols}. "
                f"Available columns: {available_cols}."
            )
            print(err_msg)
            log_application_message(err_msg, level="ERROR")
            raise ValueError(err_msg)
            
        # 5. Extract unique, non-null values and count their occurrences
        counts_series = df[target_col].dropna().value_counts()
        
        discovered_types = []
        counts_dict = {}
        canonical_map = {}  # Maps lower_case code -> best capitalized version
        
        for val, count in counts_series.items():
            cleaned = str(val).strip()
            if not cleaned:
                continue
                
            lower_cleaned = cleaned.lower()
            if lower_cleaned in canonical_map:
                canonical_key = canonical_map[lower_cleaned]
                # Merge counts
                counts_dict[canonical_key] += int(count)
                
                # Dynamic canonicalization: prefer the casing with more uppercase characters (e.g. GPT over GpT)
                new_upper_count = sum(1 for c in cleaned if c.isupper())
                old_upper_count = sum(1 for c in canonical_key if c.isupper())
                if new_upper_count > old_upper_count:
                    # Swap the keys in counts_dict
                    counts_dict[cleaned] = counts_dict.pop(canonical_key)
                    # Replace in discovered_types
                    idx = discovered_types.index(canonical_key)
                    discovered_types[idx] = cleaned
                    # Update mapping
                    canonical_map[lower_cleaned] = cleaned
            else:
                canonical_map[lower_cleaned] = cleaned
                counts_dict[cleaned] = int(count)
                discovered_types.append(cleaned)
                    
        discovered_types.sort()
        
        # Cache results
        _cached_report_types = discovered_types
        _cached_report_type_counts = counts_dict
        _cached_mtime = mtime
        _cached_size = size
        
        log_application_message(f"Discovered {len(discovered_types)} unique report types from Master Report.", level="INFO")
        return discovered_types
        
    except ValueError as ve:
        # Reraise ValueError so the UI can detect column missing
        raise ve
    except Exception as e:
        log_application_message(f"Error reading report types from Master Report: {e}", level="ERROR")
        return []

def get_report_type_count(code):
    """
    Returns the dynamic count of records matching the report type code from the Master Report.
    Returns 0 if the code is not found or when there's an error.
    """
    global _cached_report_types
    try:
        if _cached_report_types is None:
            get_available_report_types()
        return _cached_report_type_counts.get(str(code).strip(), 0)
    except Exception:
        return 0

def get_report_type_display_name(code):
    """
    Returns a display name for the report type code using configurations in configs/report_types.json.
    Format: 'GPT - Groundwater Potability Test'
    If code is missing from config, returns only the code.
    """
    if not code:
        return ""
        
    mapping = ConfigManager().get_config("report_types")
    cleaned_code = str(code).strip()
    
    # If the code is already a long descriptive name, return it as is
    # to avoid redundant concatenation (e.g., 'Groundwater Potability Tests (GPT) - Groundwater Potability Test')
    if len(cleaned_code) > 10:
        return cleaned_code
        
    # 1. Try exact match first
    mapping_lower = {k.strip().lower(): v for k, v in mapping.items()}
    if cleaned_code.lower() in mapping_lower:
        friendly_name = mapping_lower[cleaned_code.lower()]
        return f"{cleaned_code} - {friendly_name}"
        
    # 2. Try substring match (e.g., if key "GPT" is inside "Groundwater Potability Tests (GPT)")
    for key, friendly_name in mapping.items():
        k_stripped = key.strip()
        if k_stripped and k_stripped.lower() in cleaned_code.lower():
            return f"{cleaned_code} - {friendly_name}"
            
    return cleaned_code

def filter_records_by_report_type(dataframe, selected_types):
    """
    Filters rows in the dataframe matching selected report types.
    Logs debug information including timing, records counts, etc.
    """
    start_time = time.time()
    
    before_count = len(dataframe)
    
    try:
        discovered_count = len(get_available_report_types())
    except Exception:
        discovered_count = 0
        
    if not selected_types:
        duration = (time.time() - start_time) * 1000.0
        log_application_message(
            f"Filtering report types skipped (none selected). Records: {before_count} -> {before_count}. Time taken: {duration:.2f}ms",
            level="INFO"
        )
        return dataframe
        
    possible_cols = [
        "Test Package Code",
        "test_package_code",
        "test package code",
        "Package Code",
        "Test Package",
        "Package",
        "Report Type",
        "report_type",
        "Report Code",
        "Test Code"
    ]
    target_col = None
    for col in possible_cols:
        for df_col in dataframe.columns:
            if df_col.strip().lower() == col.lower():
                target_col = df_col
                break
        if target_col:
            break
            
    if target_col is None:
        duration = (time.time() - start_time) * 1000.0
        log_application_message(
            f"[WARNING] Test Package Code column not found in records. Filtering skipped. Records: {before_count} -> {before_count}. Time taken: {duration:.2f}ms",
            level="WARNING"
        )
        return dataframe
        
    selected_set = {str(t).strip().lower() for t in selected_types}
    
    mask = dataframe[target_col].astype(str).str.strip().str.lower().isin(selected_set)
    filtered_df = dataframe[mask]
    
    after_count = len(filtered_df)
    duration = (time.time() - start_time) * 1000.0
    
    log_msg = (
        f"Report Type Filtering Complete:\n"
        f"- Number of report types discovered: {discovered_count}\n"
        f"- Selected report types: {', '.join(selected_types)}\n"
        f"- Number of records before filtering: {before_count}\n"
        f"- Number of records after filtering: {after_count}\n"
        f"- Time taken for filtering: {duration:.2f}ms"
    )
    log_application_message(log_msg, level="INFO")
    
    return filtered_df
