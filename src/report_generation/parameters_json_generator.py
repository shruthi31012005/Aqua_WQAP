# parameters_json_generator.py
import json
import os

from src.parameter_extraction.parameter_normalizer import (

    normalize_parameter_name,

    should_skip_parameter
)

from src.parameter_extraction.parameter_classifier import (

    get_parameter_category
)

from src.parameter_extraction.parameter_table_parser import (
    group_rows,
    extract_table_row
)


# =========================================================
# PROCESS DIGITAL TABLE ROW
# =========================================================

def process_digital_row(row):

    if not row:
        return None

    # Get non-empty cells first, then take the first 4 (Sl, Parameter, Result, Units)
    # to completely avoid trailing toxicity ratings or reference limit columns
    non_empty_cells = []
    for cell in row:
        cell_str = str(cell).strip()
        if cell_str:
            non_empty_cells.append(cell_str)

    truncated_row = non_empty_cells[:4]

    transformed_row = [{"text": cell_str} for cell_str in truncated_row]

    if not transformed_row:

        return None

    return extract_table_row(transformed_row)

# =========================================================
# HELPERS TO PREVENT OVERWRITES & SKIP REF TABLES
# =========================================================

def is_valid_result_value(val, parameter_name=None, unit=None):
    if not val:
        return False
    val_str = str(val).strip().lower()
    if val_str == "" or val_str == "nan":
        return False
    if val_str == "none":
        param_clean = str(parameter_name).strip().lower() if parameter_name else ""
        if not ("odour" in param_clean or "odor" in param_clean or "taste" in param_clean):
            return False
        
    param_clean = str(parameter_name).strip().lower() if parameter_name else ""
    unit_clean = str(unit).strip().lower() if unit else ""
    
    # Ignore common units if they got misplaced in value
    units = {"mg/l", "ppm", "ntu", "ph", "ms/cm", "µs/cm", "us/cm", "hazen", "cfu/ml", "absent/present", "rating", "pcuhazen", "pcu"}
    if val_str in units or "/" in val_str:
        return False
        
    # Ignore limit text and toxicity keywords to filter out header rows
    limit_text = {
        "no relaxation", "not applicable", "ns", "nr", "acceptable", "permissible", "-",
        "low", "med", "high", "vhigh", "low med", "high vhigh", "none", "mod.", "severe"
    }
    if val_str in limit_text:
        return False
        
    # For qualitative parameters (apparent colour, odour) or rating units:
    # Any non-empty string that isn't a unit/limit text is a valid value!
    if "colour" in param_clean or "color" in param_clean or "appearance" in param_clean or "odour" in param_clean or "odor" in param_clean or "taste" in param_clean or unit_clean == "rating":
        return True
        
    # Standard valid qualitative values
    special_values = {
        "bdl", "nil", "nd", "absent", "present", "colourless", "odourless",
        "agreeable", "unobjectionable", "clear", "turbid", "pleasant", "neutral",
        "no growth", "no_growth", "growth",
        "not detected", "not_detected", "detected", "undetected",
        "negative", "positive", "compliant", "compliant (endotoxin negative)",
        "endotoxin negative", "satisfactory"
    }
    if val_str in special_values:
        return True
        
    if val_str.startswith("<") or val_str.startswith(">"):
        return True
        
    # Check for confidence interval format like 70(23,168) or 70 (23,168)
    import re
    if re.match(r'^\d+\s*\([\d\s,;\-\+]+\)$', val_str):
        return True
        
    # Check if numeric
    val_clean = val_str.replace(",", "")
    if val_clean.endswith("."):
        val_clean = val_clean[:-1].strip()
    try:
        float(val_clean)
        return True
    except ValueError:
        pass
        
    return False

def should_overwrite(existing_data, new_data, parameter_name=None):
    if not existing_data:
        return True
    existing_val = existing_data.get("value")
    existing_unit = existing_data.get("unit")
    new_val = new_data.get("value")
    new_unit = new_data.get("unit")
    
    if not is_valid_result_value(existing_val, parameter_name, existing_unit) and is_valid_result_value(new_val, parameter_name, new_unit):
        return True
        
    return False

def should_skip_table(table):
    all_text = ""
    if "ocr_data" in table:
        all_text = " ".join([str(item.get("text", "")) for item in table.get("ocr_data", [])]).lower()
    elif "table_data" in table:
        table_rows = table.get("table_data", [])
        for row in table_rows:
            all_text += " " + " ".join([str(cell) for cell in row])
        all_text = all_text.lower()
    
    # 1. Conversion factor reference tables
    if "conversion factor" in all_text or "conversion formula" in all_text:
        return True
    if "atomic weight" in all_text and "valence" in all_text:
        return True
        
    # 2. Computation tables (e.g. SAR calculation)
    if "computation of" in all_text and "sodium adsorption ratio" in all_text:
        return True
    if "computation of" in all_text and "sar" in all_text:
        return True
    if "meq/l" in all_text and "conversion factor" in all_text:
        return True
        
    # 3. Feed vs Product water comparison tables
    if "feed water" in all_text and "product water" in all_text:
        return True
    if "ro feed" in all_text and "ro product" in all_text:
        return True
        
    # 4. Notes and recommendations reference tables
    if "remarks" in all_text and ("max. limit" in all_text or "satisfactory" in all_text):
        return True
        
    return False

# =========================================================
# EXTRACT BACTERIAL ENDOTOXIN PARAMETER (BET)
# =========================================================
def extract_bet_parameter(table):
    import re
    # Search all text in the table to extract units and limits
    all_cells = []
    if "ocr_data" in table:
        rows = group_rows(table.get("ocr_data", []))
        for row in rows:
            cells = [str(item.get("text", "")).strip() for item in row if str(item.get("text", "")).strip()]
            if cells:
                all_cells.append(cells)
    elif "table_data" in table:
        for row in table.get("table_data", []):
            cells = [str(c).strip() for c in row if str(c).strip()]
            if cells:
                all_cells.append(cells)
                
    result_value = None
    result_unit = ""
    limit_value = ""
    
    # 1. Look for limit values like "< 0.25 EU/ml" in any cell
    for cells in all_cells:
        for cell in cells:
            match = re.search(r'([<>=]\s*\d+(?:\.\d+)?\s*[a-zA-Z\(\)/]+)', cell)
            if match:
                limit_value = match.group(1).strip()
            elif "< 0.25" in cell:
                limit_value = "< 0.25 EU/ml"
                
    # 2. Look for result (Negative/Positive/Compliant) and unit (Endotoxin Units)
    has_compliant = False
    has_endotoxin_negative = False
    has_negative = False
    has_positive = False
    
    for cells in all_cells:
        for cell in cells:
            cell_lower = cell.lower()
            if "compliant" in cell_lower:
                has_compliant = True
            if "endotoxin negative" in cell_lower:
                has_endotoxin_negative = True
            # Check for exact negative or positive, or sub-matches
            if cell_lower == "negative" or cell_lower == "negative." or cell_lower == "(endotoxin negative)":
                has_negative = True
            elif "negative" in cell_lower:
                has_negative = True
            if cell_lower == "positive" or "positive" in cell_lower:
                has_positive = True

    if has_compliant and has_endotoxin_negative:
        result_value = "Compliant (Endotoxin Negative)"
    elif has_negative:
        result_value = "Negative"
    elif has_positive:
        result_value = "Positive"
    elif has_compliant:
        result_value = "Compliant (Endotoxin Negative)"
    elif has_endotoxin_negative:
        result_value = "Compliant (Endotoxin Negative)"

    # Get the unit cell
    for cells in all_cells:
        for idx, cell in enumerate(cells):
            cell_lower = cell.lower()
            if "endotoxin units" in cell_lower or "(eu)" in cell_lower or "eu/ml" in cell_lower:
                result_unit = cell
                break
        if result_unit:
            break
            
    # Standard clean up/normalization for unit
    if result_unit:
        if result_unit.strip() == "Endotoxin Units":
            result_unit = "Endotoxin Units (EU) / ml"
        elif "eu/ml" in result_unit.lower() or "eu / ml" in result_unit.lower() or "eu/ml" in result_unit.lower() or "eu /ml" in result_unit.lower():
            result_unit = "Endotoxin Units (EU) / ml"
    else:
        result_unit = "Endotoxin Units (EU) / ml"
        
    if result_value:
        return {
            "parameter": "Bacterial Endotoxin Test",
            "value": result_value,
            "unit": result_unit,
            "acceptable_limit": limit_value or "< 0.25 EU/ml",
            "permissible_limit": limit_value or "< 0.25 EU/ml",
            "confidence": 1.0
        }
    return None

# =========================================================
# GENERATE STRUCTURED PARAMETERS JSON
# =========================================================

def generate_structured_parameters_json(

    combined_data_path,

    output_path
):

    print("\nGENERATING STRUCTURED PARAMETERS JSON")

    with open(

        combined_data_path,

        "r",

        encoding="utf-8"
    ) as f:

        combined_data = json.load(f)

    # =====================================================
    # OUTPUT STRUCTURE
    # =====================================================

    physical_parameters = {}

    chemical_parameters = {}

    extraction_summary = {

        "total_rows": 0,

        "physical_count": 0,

        "chemical_count": 0,

        "skipped_rows": 0
    }

    # =====================================================
    # PROCESS TABLES
    # =====================================================

    if isinstance(combined_data, dict) and "tables" in combined_data:
        tables = combined_data["tables"]
    elif isinstance(combined_data, list):
        tables = combined_data
    else:
        tables = []

    last_ocr_method = None
    last_method = None

    # Check if this is a BET report
    metadata_path = os.path.join(os.path.dirname(output_path), "report_metadata.json")
    is_bet_report = False
    if os.path.exists(metadata_path):
        try:
            with open(metadata_path, "r", encoding="utf-8") as f_meta:
                meta = json.load(f_meta)
                package_code = str(meta.get("test_package_code", "")).lower()
                if (
                    "bacterial endotoxin" in package_code
                    or "bet" in package_code
                ):
                    is_bet_report = True

                # OCR-content fallback
                for table in tables:
                    text_blob = ""

                    if "ocr_data" in table:
                        text_blob = " ".join(
                            item.get("text", "")
                            for item in table.get("ocr_data", [])
                        ).lower()

                    if (
                        "endotoxin" in text_blob
                        or "endotoxin negative" in text_blob
                        or "bacterial endotoxin" in text_blob
                    ):
                        is_bet_report = True
                        break
        except Exception:
            pass

    for table in tables:
        if should_skip_table(table):
            print(f"[INFO] Skipping calculation/comparison/notes table on page {table.get('page_number', 'unknown')}")
            continue

        if is_bet_report:
            extracted = extract_bet_parameter(table)
            if extracted:
                normalized = "bacterial endotoxin test"
                category = "chemical"
                parameter_data = {
                    "value": extracted["value"],
                    "unit": extracted["unit"],
                    "acceptable_limit": extracted["acceptable_limit"],
                    "permissible_limit": extracted["permissible_limit"],
                    "confidence": 1.0
                }
                chemical_parameters[normalized] = parameter_data
                extraction_summary["chemical_count"] += 1
                extraction_summary["total_rows"] += 1
                continue


        # =================================================
        # SCANNED PDF OCR TABLES
        # =================================================

        if "ocr_data" in table:

            ocr_data = table.get(

                "ocr_data",

                []
            )

            rows = group_rows(
                ocr_data
            )

            for row in rows:

                extraction_summary[
                    "total_rows"
                ] += 1

                extracted = extract_table_row(
                    row
                )

                if extracted is None:

                    extraction_summary[
                        "skipped_rows"
                    ] += 1

                    continue

                parameter = extracted[
                    "parameter"
                ]

                if should_skip_parameter(
                    parameter
                ):

                    extraction_summary[
                        "skipped_rows"
                    ] += 1

                    continue

                normalized = (

                    normalize_parameter_name(
                        parameter,
                        extracted.get("unit", "")
                    )
                )

                if not is_valid_result_value(extracted["value"], normalized, extracted.get("unit")):
                    extraction_summary["skipped_rows"] += 1
                    continue

                # Spanned method propagation for OCR rows
                if "coliform" in normalized.lower():
                    if "mfc" in normalized.lower():
                        last_ocr_method = "MFC"
                    elif "esa" in normalized.lower():
                        last_ocr_method = "ESA"
                elif ("e. coli" in normalized.lower() or normalized.lower() == "e coli") and last_ocr_method:
                    normalized = f"{last_ocr_method.lower()} e coli"

                category = (
                    get_parameter_category(
                        normalized
                    )
                )

                parameter_data = {

                    "value":
                        extracted["value"],

                    "unit":
                        extracted["unit"],

                    "acceptable_limit":
                        extracted[
                            "acceptable_limit"
                        ],

                    "permissible_limit":
                        extracted[
                            "permissible_limit"
                        ],

                    "confidence":
                        extracted.get(
                            "confidence",
                            0
                        )
                }

                # --------------------------------------------
                # PHYSICAL
                # --------------------------------------------

                if category == "physical":
                    existing = physical_parameters.get(normalized)
                    if should_overwrite(existing, parameter_data, normalized):
                        physical_parameters[
                            normalized
                        ] = parameter_data

                        extraction_summary[
                            "physical_count"
                        ] += 1

                # --------------------------------------------
                # CHEMICAL
                # --------------------------------------------

                elif category == "chemical":
                    existing = chemical_parameters.get(normalized)
                    if should_overwrite(existing, parameter_data, normalized):
                        chemical_parameters[
                            normalized
                        ] = parameter_data

                        extraction_summary[
                            "chemical_count"
                        ] += 1

        # =================================================
        elif "table_data" in table:

            table_rows = table.get(

                "table_data",

                []
            )

            for row in table_rows:
                # Spanned method propagation for E. coli
                if isinstance(row, (list, tuple)) and len(row) >= 3:
                    method_cell = str(row[1]).strip()
                    param_cell = str(row[2]).strip().lower()
                    if "coliform" in param_cell and method_cell != "":
                        last_method = method_cell
                    elif ("e. coli" in param_cell or "e.coli" in param_cell or "coli" in param_cell) and method_cell == "" and last_method:
                        row = list(row)
                        row[1] = last_method

                extraction_summary[
                    "total_rows"
                ] += 1

                extracted = process_digital_row(
                    row
                )

                if extracted is None:

                    extraction_summary[
                        "skipped_rows"
                    ] += 1

                    continue

                parameter = extracted[
                    "parameter"
                ]

                if should_skip_parameter(
                    parameter
                ):

                    extraction_summary[
                        "skipped_rows"
                    ] += 1

                    continue

                normalized = (

                    normalize_parameter_name(
                        parameter,
                        extracted.get("unit", "")
                    )
                )

                if not is_valid_result_value(extracted["value"], normalized, extracted.get("unit")):
                    extraction_summary["skipped_rows"] += 1
                    continue

                category = (
                    get_parameter_category(
                        normalized
                    )
                )

                parameter_data = {

                    "value":
                        extracted["value"],

                    "unit":
                        extracted["unit"],

                    "acceptable_limit":
                        extracted[
                            "acceptable_limit"
                        ],

                    "permissible_limit":
                        extracted[
                            "permissible_limit"
                        ],

                    "confidence":
                        1.0
                }

                # --------------------------------------------
                # PHYSICAL
                # --------------------------------------------

                if category == "physical":
                    existing = physical_parameters.get(normalized)
                    if should_overwrite(existing, parameter_data, normalized):
                        physical_parameters[
                            normalized
                        ] = parameter_data

                        extraction_summary[
                            "physical_count"
                        ] += 1

                # --------------------------------------------
                # CHEMICAL
                # --------------------------------------------

                elif category == "chemical":
                    existing = chemical_parameters.get(normalized)
                    if should_overwrite(existing, parameter_data, normalized):
                        chemical_parameters[
                            normalized
                        ] = parameter_data

                        extraction_summary[
                            "chemical_count"
                        ] += 1

    # =====================================================
    # FINAL STRUCTURE
    # =====================================================

    structured_json = {

        "extraction_summary":
            extraction_summary,

        "physical_parameters":
            physical_parameters,

        "chemical_parameters":
            chemical_parameters
    }

    # =====================================================
    # CREATE OUTPUT DIRECTORY
    # =====================================================

    os.makedirs(

        os.path.dirname(output_path),

        exist_ok=True
    )

    # =====================================================
    # SAVE JSON
    # =====================================================

    with open(

        output_path,

        "w",

        encoding="utf-8"
    ) as f:

        json.dump(

            structured_json,

            f,

            indent=4,

            ensure_ascii=False
        )

    print("\nSTRUCTURED PARAMETERS JSON SAVED")

    print(output_path)

    return structured_json


