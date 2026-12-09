# src/analytics/water_quality_assessor.py
import os
import json
import numpy as np
import pandas as pd
import matplotlib
# Use headless Agg backend to ensure thread-safe plotting in background threads
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.image as mpimg
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from src.analytics.statistics_analyzer import clean_numeric, resolve_column

PACKAGE_RISK_MAP = {
    # BPT
    "Suitable for Drinking": "SAFE",
    "Requires Attention": "NEEDS MONITORING",
    "Not Suitable for Drinking": "UNSAFE",
    # CPT
    "Safe Drinking Water": "SAFE",
    "Requires Monitoring": "NEEDS MONITORING",
    "Unsafe for Drinking": "UNSAFE",
    # GPT
    "Potable Groundwater": "SAFE",
    "Marginal Groundwater": "NEEDS MONITORING",
    "Non-Potable Groundwater": "UNSAFE",
    # FCT
    "Microbiologically Safe": "SAFE",
    "Microbiologically Contaminated": "UNSAFE",
    # TTPFC
    "Good Chemical Quality": "SAFE",
    "Moderate Chemical Quality": "NEEDS MONITORING",
    "Poor Chemical Quality": "UNSAFE",
    # DLB
    "Suitable for Dialysis": "SAFE",
    "Requires Treatment": "NEEDS MONITORING",
    "Not Suitable for Dialysis": "UNSAFE",
    # ROP
    "RO Water Quality Acceptable": "SAFE",
    "RO Performance Warning": "NEEDS MONITORING",
    "RO Treatment Failure": "UNSAFE"
}

def detect_package_context_dynamically(all_tested_params, package_code_from_excel):
    pkg_str = str(package_code_from_excel).strip().upper()
    excel_hint = None
    if "GPT" in pkg_str or "GROUNDWATER" in pkg_str:
        excel_hint = "GPT"
    elif "ROP" in pkg_str or "RO PRODUCT" in pkg_str:
        excel_hint = "ROP"
    elif "DLB" in pkg_str or "DIALYSIS" in pkg_str:
        excel_hint = "DLB"
    elif "BPT" in pkg_str or "BASIC POTABILITY" in pkg_str:
        excel_hint = "BPT"
    elif "FCT" in pkg_str or "FAECAL" in pkg_str or "MICROBIOLOGICAL" in pkg_str:
        excel_hint = "FCT"
    elif "TTPFC" in pkg_str or "FRESHWATER" in pkg_str:
        excel_hint = "TTPFC"
    elif "CPT" in pkg_str or "COMPLETE POTABILITY" in pkg_str:
        excel_hint = "CPT"

    has_micro = any(p in all_tested_params for p in ["mfc total coliforms", "esa total coliforms", "mfc e coli", "esa e coli"])
    has_basic_chem = any(p in all_tested_params for p in ["ph", "total dissolved solids", "total hardness", "chloride"])
    has_advanced_chem = any(p in all_tested_params for p in ["fluoride", "nitrate", "nitrite", "sulphate", "iron"])

    if has_micro and not has_basic_chem:
        return "FCT"
    elif has_micro and has_basic_chem:
        return "CPT"
    elif excel_hint == "DLB" or (has_basic_chem and "total chlorine" in all_tested_params and not has_micro):
        return "DLB"
    elif excel_hint == "ROP":
        return "ROP"
    elif has_advanced_chem and not has_micro:
        if excel_hint == "TTPFC":
            return "TTPFC"
        return "GPT"
    elif has_basic_chem and not has_advanced_chem and not has_micro:
        if excel_hint == "TTPFC":
            return "TTPFC"
        return "BPT"
    
    return excel_hint or "BPT"

def evaluate_parameter_subscore(param, val, limits):
    """
    Calculates the sub-score (0-100) for a single parameter based on BIS acceptable & permissible limits.
    """
    if val is None:
        return 100.0

    acc_max = limits.get("acceptable_max")
    per_max = limits.get("permissible_max")
    acc_min = limits.get("acceptable_min")
    per_min = limits.get("permissible_min")

    # For microbiological/pathogenic parameters (limit is 0)
    if acc_max == 0.0:
        val_str = str(val).strip().lower()
        # Qualitative checks
        if val_str in ["absent", "not detected", "negative", "nil", "0", "0.0"]:
            return 100.0
        if val_str in ["present", "detected", "positive"]:
            return 0.0
        try:
            val_num = float(val)
            return 100.0 if val_num == 0.0 else 0.0
        except ValueError:
            return 0.0

    # Clean numeric check for other parameters
    try:
        val_num = float(val)
    except (ValueError, TypeError):
        # Fallback for non-numeric text in chemical parameters
        val_str = str(val).strip().lower()
        if val_str in ["absent", "not detected", "negative", "nil"]:
            return 100.0
        elif val_str in ["present", "detected", "positive"]:
            return 0.0
        return 100.0

    # pH scoring
    if param == "ph":
        a_min = acc_min if acc_min is not None else 6.5
        a_max = acc_max if acc_max is not None else 8.5
        if a_min <= val_num <= a_max:
            return 100.0
        elif val_num < a_min:
            return max(0.0, 100.0 - 100.0 * ((a_min - val_num) / 1.5))
        else:
            return max(0.0, 100.0 - 100.0 * ((val_num - a_max) / 1.5))

    # General decay-based scoring for physical and chemical parameters
    limit_acc = acc_max if acc_max is not None else 100.0
    limit_per = per_max if per_max is not None else limit_acc

    if val_num <= limit_acc:
        return 100.0
    elif limit_acc < val_num <= limit_per:
        # Linear decay between 100 and 50
        denom = limit_per - limit_acc
        if denom > 0:
            return 100.0 - 50.0 * ((val_num - limit_acc) / denom)
        else:
            return 50.0
    else:
        # Decay from 50 to 0 (reaches 0 at 2 * limit_per)
        return max(0.0, 50.0 - 50.0 * ((val_num - limit_per) / limit_per))


def assess_sample(row, config, df_cols_lower):
    """
    Performs a complete, package-aware water quality assessment for a single sample row.
    Dynamically classifies sample context, evaluates only relevant parameters, assigns safety classification
    and scientific status labels, calculates confidence, grades water, and generates a mathematically
    exact score breakdown and targeted recommendations.
    """
    bis_standards = config.get("bis_standards", {})
    weights_dict = config.get("water_quality_score_weights", {})
    contamination_sources = config.get("contamination_sources", {})

    sample_id = row.get(resolve_column("sample_id", df_cols_lower) or "sample_id", "N/A")
    report_no = row.get(resolve_column("report_no", df_cols_lower) or "report_no", "N/A")
    pdf_name = row.get(resolve_column("pdf_name", df_cols_lower) or "pdf_name", "")

    # 1. Determine package context dynamically
    all_tested_in_row = []
    for param in bis_standards.keys():
        col_name = resolve_column(param, df_cols_lower)
        if col_name and col_name in row:
            raw_val = row[col_name]
            if not pd.isna(raw_val) and str(raw_val).strip() != "" and str(raw_val).strip().upper() != "N/A":
                all_tested_in_row.append(param)
    for param in ["electrical conductivity", "total chlorine"]:
        col_name = resolve_column(param, df_cols_lower)
        if col_name and col_name in row:
            raw_val = row[col_name]
            if not pd.isna(raw_val) and str(raw_val).strip() != "" and str(raw_val).strip().upper() != "N/A":
                all_tested_in_row.append(param)

    raw_pkg_code = row.get(resolve_column("test_package_code", df_cols_lower) or "test_package_code", "BPT")
    package_context = detect_package_context_dynamically(all_tested_in_row, raw_pkg_code)

    package_names = {
        "BPT": "Basic Potability Tests (BPT)",
        "CPT": "Complete Potability Tests (CPT)",
        "GPT": "Groundwater Potability Tests (GPT)",
        "FCT": "Faecal Contamination Tests (FCT)",
        "TTPFC": "Freshwater Chemical Parameters (TTPFC)",
        "DLB": "Dialysis Water Basics (DLB)",
        "ROP": "RO Product Water Profile (ROP)"
    }
    detected_package_type = package_names.get(package_context, "Basic Potability Tests (BPT)")

    evaluation_params = []
    standards_to_use = {}
    
    if package_context == "BPT":
        evaluation_params = ["ph", "total dissolved solids", "total hardness", "chloride", "turbidity"]
        standards_to_use = {p: bis_standards[p] for p in evaluation_params if p in bis_standards}
    elif package_context == "CPT":
        evaluation_params = list(bis_standards.keys())
        standards_to_use = bis_standards
    elif package_context == "GPT":
        evaluation_params = ["fluoride", "nitrate", "iron", "total hardness", "total dissolved solids", "chloride", "sulphate"]
        standards_to_use = {p: bis_standards[p] for p in evaluation_params if p in bis_standards}
    elif package_context == "FCT":
        evaluation_params = ["mfc total coliforms", "esa total coliforms", "mfc e coli", "esa e coli"]
        standards_to_use = {p: bis_standards[p] for p in evaluation_params if p in bis_standards}
    elif package_context == "TTPFC":
        evaluation_params = [p for p in bis_standards.keys() if p not in ["mfc total coliforms", "esa total coliforms", "mfc e coli", "esa e coli"]]
        standards_to_use = {p: bis_standards[p] for p in evaluation_params if p in bis_standards}
    elif package_context == "DLB":
        evaluation_params = ["electrical conductivity", "total hardness", "total chlorine"]
        standards_to_use = {
            "electrical conductivity": {"acceptable_max": 100.0, "permissible_max": 100.0, "unit": "uS/cm"},
            "total hardness": {"acceptable_max": 2.0, "permissible_max": 2.0, "unit": "mg/L"},
            "total chlorine": {"acceptable_max": 0.1, "permissible_max": 0.1, "unit": "mg/L"}
        }
    elif package_context == "ROP":
        evaluation_params = ["total dissolved solids", "electrical conductivity"]
        standards_to_use = {
            "total dissolved solids": {"acceptable_max": 150.0, "permissible_max": 500.0, "unit": "mg/L"},
            "electrical conductivity": {"acceptable_max": 300.0, "permissible_max": 1000.0, "unit": "uS/cm"}
        }

    tested_params = {}
    passed_params = []
    failed_params = []

    total_weight = 0.0
    weighted_score_sum = 0.0
    parameter_scores = {}

    # 2. Evaluate each parameter relevant to the package
    for param in evaluation_params:
        col_name = resolve_column(param, df_cols_lower)
        if not col_name or col_name not in row:
            continue

        raw_val = row[col_name]
        if pd.isna(raw_val) or str(raw_val).strip() == "" or str(raw_val).strip().upper() == "N/A":
            continue

        numeric_val = clean_numeric(raw_val)
        limits = standards_to_use.get(param, {"acceptable_max": 100.0, "unit": ""})
        
        tested_params[param] = {
            "raw": raw_val,
            "numeric": numeric_val,
            "limits": limits
        }

        # Calculate sub-score
        if package_context == "ROP" and param == "total dissolved solids":
            if numeric_val is not None:
                if 20.0 <= numeric_val <= 150.0:
                    subscore = 100.0
                elif numeric_val < 20.0:
                    subscore = max(0.0, 100.0 - 4.0 * (20.0 - numeric_val))
                else:
                    subscore = evaluate_parameter_subscore(param, raw_val, limits)
            else:
                subscore = 100.0
        else:
            subscore = evaluate_parameter_subscore(param, raw_val, limits)
            
        parameter_scores[param] = subscore

        # Accumulate weighted score
        weight = weights_dict.get(param, 0.10)
        weighted_score_sum += (subscore * weight)
        total_weight += weight

        # Evaluate compliance
        acc_max = limits.get("acceptable_max")
        per_max = limits.get("permissible_max")
        acc_min = limits.get("acceptable_min")
        per_min = limits.get("permissible_min")

        is_failed = False
        exceedance_pct = 0.0
        severity = "None"
        violation_reason = ""

        if acc_max == 0.0:
            val_str = str(raw_val).strip().lower()
            if val_str not in ["absent", "not detected", "negative", "nil", "0", "0.0"]:
                is_failed = True
                exceedance_pct = 999.0
                severity = "Significant"
                violation_reason = f"Pathogens detected (Limit: 0 CFU/100mL)"
        else:
            if numeric_val is not None:
                if package_context == "ROP" and param == "total dissolved solids":
                    if numeric_val < 20.0:
                        is_failed = True
                        exceedance_pct = round(((20.0 - numeric_val) / 20.0) * 100, 2)
                        severity = "Minor/Borderline"
                        violation_reason = f"TDS is {numeric_val} mg/L, indicating over-demineralization (Target: >= 20 mg/L)"
                    elif numeric_val > 150.0:
                        is_failed = True
                        exceedance_pct = round(((numeric_val - 150.0) / 150.0) * 100, 2)
                        if numeric_val > 500.0:
                            severity = "Significant"
                            violation_reason = f"RO Treatment Failure: TDS of {numeric_val} mg/L exceeds permissible limit of 500 mg/L"
                        else:
                            severity = "Minor/Borderline"
                            violation_reason = f"RO Performance Warning: TDS of {numeric_val} mg/L exceeds target of 150 mg/L"
                else:
                    if acc_max is not None and numeric_val > acc_max:
                        is_failed = True
                        exceedance_pct = round(((numeric_val - acc_max) / acc_max) * 100, 2)
                        if per_max is not None and numeric_val > per_max:
                            severity = "Significant"
                            violation_reason = f"Exceeds permissible limit of {per_max} {limits.get('unit', '')} by {exceedance_pct}%"
                        else:
                            severity = "Minor/Borderline"
                            violation_reason = f"Exceeds acceptable limit of {acc_max} {limits.get('unit', '')} by {exceedance_pct}%"
                    
                    if acc_min is not None and numeric_val < acc_min:
                        is_failed = True
                        exceedance_pct = round(((acc_min - numeric_val) / acc_min) * 100, 2)
                        if per_min is not None and numeric_val < per_min:
                            severity = "Significant"
                            violation_reason = f"Below permissible minimum of {per_min} by {exceedance_pct}%"
                        else:
                            severity = "Minor/Borderline"
                            violation_reason = f"Below acceptable minimum of {acc_min} by {exceedance_pct}%"

        if is_failed:
            failed_params.append({
                "parameter": param,
                "value": raw_val,
                "limit_acc": f"{acc_min} - {acc_max}" if (acc_min is not None and param == "ph") else (f">= 20" if (package_context=="ROP" and param=="total dissolved solids" and numeric_val is not None and numeric_val < 20) else f"<= {acc_max}"),
                "limit_per": f"{per_min} - {per_max}" if (per_min is not None and param == "ph") else f"<= {per_max}",
                "exceedance_pct": exceedance_pct,
                "severity": severity,
                "reason": violation_reason
            })
        else:
            passed_params.append(param)

    # 3. Calculate final Health Score
    health_score = round(weighted_score_sum / total_weight, 2) if total_weight > 0.0 else 100.0

    # 4. Assessment Confidence Rating
    tested_count = len(tested_params)
    if tested_count >= 8:
        confidence = "High"
    elif tested_count >= 4:
        confidence = "Medium"
    else:
        confidence = "Low"
    confidence_reason = f"Assessment based on {tested_count} tested parameters."

    # 5. Package-Specific Safety Status & Mapped Risk Level
    has_significant = any(f["severity"] == "Significant" for f in failed_params)
    has_minor = any(f["severity"] == "Minor/Borderline" for f in failed_params)

    if package_context == "BPT":
        if has_significant:
            safety_status = "Not Suitable for Drinking"
            risk_level = "UNSAFE"
            suitability = "Not Suitable for Drinking"
        elif has_minor:
            safety_status = "Requires Attention"
            risk_level = "NEEDS MONITORING"
            suitability = "Suitable with Monitoring"
        else:
            safety_status = "Suitable for Drinking"
            risk_level = "SAFE"
            suitability = "Suitable for Drinking"
            
    elif package_context == "CPT":
        if has_significant:
            safety_status = "Unsafe for Drinking"
            risk_level = "UNSAFE"
            suitability = "Not Suitable for Drinking"
        elif has_minor:
            safety_status = "Requires Monitoring"
            risk_level = "NEEDS MONITORING"
            suitability = "Suitable with Monitoring"
        else:
            safety_status = "Safe Drinking Water"
            risk_level = "SAFE"
            suitability = "Suitable for Drinking"
            
    elif package_context == "GPT":
        if has_significant:
            safety_status = "Non-Potable Groundwater"
            risk_level = "UNSAFE"
            suitability = "Not Suitable for Drinking"
        elif has_minor:
            safety_status = "Marginal Groundwater"
            risk_level = "NEEDS MONITORING"
            suitability = "Suitable with Monitoring"
        else:
            safety_status = "Potable Groundwater"
            risk_level = "SAFE"
            suitability = "Suitable for Drinking"
            
    elif package_context == "FCT":
        if has_significant or has_minor or len(failed_params) > 0:
            safety_status = "Microbiologically Contaminated"
            risk_level = "UNSAFE"
            suitability = "Not Suitable for Drinking"
        else:
            safety_status = "Microbiologically Safe"
            risk_level = "SAFE"
            suitability = "Microbiologically Safe"
            
    elif package_context == "TTPFC":
        if has_significant:
            safety_status = "Poor Chemical Quality"
            risk_level = "UNSAFE"
            suitability = "Poor Chemical Quality"
        elif has_minor:
            safety_status = "Moderate Chemical Quality"
            risk_level = "NEEDS MONITORING"
            suitability = "Moderate Chemical Quality"
        else:
            safety_status = "Good Chemical Quality"
            risk_level = "SAFE"
            suitability = "Good Chemical Quality"
            
    elif package_context == "DLB":
        if has_significant:
            safety_status = "Not Suitable for Dialysis"
            risk_level = "UNSAFE"
            suitability = "Not Suitable for Dialysis"
        elif has_minor:
            safety_status = "Requires Treatment"
            risk_level = "NEEDS MONITORING"
            suitability = "Requires Medical Treatment"
        else:
            safety_status = "Suitable for Dialysis"
            risk_level = "SAFE"
            suitability = "Suitable for Dialysis"
            
    elif package_context == "ROP":
        if has_significant:
            safety_status = "RO Treatment Failure"
            risk_level = "UNSAFE"
            suitability = "Not Suitable for Drinking"
        elif has_minor:
            safety_status = "RO Performance Warning"
            risk_level = "NEEDS MONITORING"
            suitability = "Suitable with Monitoring"
        else:
            safety_status = "RO Water Quality Acceptable"
            risk_level = "SAFE"
            suitability = "Suitable for Drinking"

    # 6. Water Quality Grading
    if health_score >= 90.0:
        grade = "Grade A"
        grade_desc = "Excellent"
    elif health_score >= 80.0:
        grade = "Grade B"
        grade_desc = "Good"
    elif health_score >= 65.0:
        grade = "Grade C"
        grade_desc = "Acceptable"
    elif health_score >= 50.0:
        grade = "Grade D"
        grade_desc = "Poor"
    else:
        grade = "Grade F"
        grade_desc = "Unsafe"

    # 7. Mathematically Exact Health Score Breakdown (Penalty Attribution)
    penalties = []
    if total_weight > 0.0:
        for param, subscore in parameter_scores.items():
            if subscore < 100.0:
                weight = weights_dict.get(param, 0.10)
                penalty_val = round(-(100.0 - subscore) * (weight / total_weight), 2)
                penalties.append({
                    "parameter": param.title(),
                    "subscore": round(subscore, 1),
                    "penalty": penalty_val
                })
    penalties.sort(key=lambda x: x["penalty"])

    # 8. Scope Statement Builder
    if package_context == "FCT":
        scope_statement = "Microbiological testing only. Chemical safety cannot be determined because chemical parameters were not tested."
    elif package_context == "BPT":
        scope_statement = "Basic drinking water quality screening. Compares basic physical and chemical parameters. Microbiological safety is not verified."
    elif package_context == "GPT":
        scope_statement = "Groundwater drinking suitability evaluation. Focuses on deep-well mineral hazards. Microbiological pathogens were not tested."
    elif package_context == "TTPFC":
        scope_statement = "Freshwater chemical quality assessment. Drinking water suitability cannot be confirmed without microbiological assessment."
    elif package_context == "DLB":
        scope_statement = "Medical dialysis water evaluation. Not intended for general drinking water certification."
    elif package_context == "ROP":
        scope_statement = "Reverse Osmosis treatment performance evaluation. Assesses TDS reduction and membrane integrity."
    elif package_context == "CPT":
        scope_statement = "Comprehensive drinking water suitability evaluation. Assesses both chemical potability and microbiological safety."
    else:
        scope_statement = "Water quality assessment."

    # 9. Dynamic Recommendation & Usage Engine
    suitable_uses = []
    not_recommended_uses = []
    
    if risk_level == "SAFE":
        if package_context in ["BPT", "CPT", "ROP"]:
            suitable_uses = ["Drinking", "Cooking", "Household Use", "Personal Hygiene"]
        elif package_context == "GPT":
            suitable_uses = ["Drinking", "Cooking", "Domestic Use", "Irrigation"]
        elif package_context == "FCT":
            suitable_uses = ["Domestic Use", "Irrigation", "Industrial Processing"]
            not_recommended_uses = ["Direct Drinking (Chemical safety not verified)"]
        elif package_context == "TTPFC":
            suitable_uses = ["Agriculture", "Environmental Monitoring", "Industrial Intake"]
            not_recommended_uses = ["Direct Drinking (Microbiological and potability safety not verified)"]
        elif package_context == "DLB":
            suitable_uses = ["Medical Dialysis", "Clinical Cleaning"]
            
    elif risk_level == "NEEDS MONITORING":
        if package_context in ["BPT", "CPT", "ROP"]:
            suitable_uses = ["Cooking", "Household Use", "Irrigation"]
            not_recommended_uses = ["Unmonitored Drinking (Requires attention)"]
        elif package_context == "GPT":
            suitable_uses = ["Domestic Use", "Irrigation", "Livestock watering"]
            not_recommended_uses = ["Unmonitored Drinking (Requires mineral softener/treatment)"]
        elif package_context == "TTPFC":
            suitable_uses = ["Restricted Agriculture", "Industrial cooling"]
            not_recommended_uses = ["Direct Drinking", "Sensitive Crops Irrigation"]
        elif package_context == "DLB":
            suitable_uses = ["Household cleaning (non-medical)"]
            not_recommended_uses = ["Medical Dialysis (Requires active treatment/demineralization)"]
            
    else:  # UNSAFE
        if package_context in ["BPT", "CPT", "ROP"]:
            suitable_uses = ["Irrigation", "Construction (non-contact)"]
            not_recommended_uses = ["✗ Drinking", "✗ Cooking", "✗ Personal Hygiene"]
        elif package_context == "GPT":
            suitable_uses = ["Irrigation", "Cleaning"]
            not_recommended_uses = ["✗ Direct Drinking", "✗ Cooking"]
        elif package_context == "FCT":
            suitable_uses = ["Industrial washing (non-contact)"]
            not_recommended_uses = ["✗ Direct Drinking", "✗ Cooking", "✗ Personal Hygiene (Bacterial pathogen risk)"]
        elif package_context == "TTPFC":
            suitable_uses = ["Waste disposal transport"]
            not_recommended_uses = ["✗ Direct Drinking", "✗ Agriculture (Crop damage risk)"]
        elif package_context == "DLB":
            suitable_uses = ["None"]
            not_recommended_uses = ["✗ Medical Dialysis (High chemical hazard)"]

    if failed_params:
        for f in failed_params:
            p_name = f["parameter"].title()
            p_val = f["value"]
            limits = standards_to_use.get(f["parameter"], {})
            unit_str = f" {limits.get('unit')}" if limits.get("unit") else ""
            
            reason_phrase = f"✗ {p_name} is {p_val}{unit_str} (exceeds limit of {f['limit_acc']}{unit_str})"
            if reason_phrase not in not_recommended_uses:
                not_recommended_uses.append(reason_phrase)

    # 10. Dynamic Root Cause & Geologic Source Mapping
    why_explanations = []
    root_cause_reason = ""
    
    if risk_level == "SAFE":
        root_cause_reason = f"All tested parameters comply with standards for {detected_package_type}."
        for param in passed_params:
            limits = standards_to_use.get(param, {})
            p_val = tested_params[param]["raw"]
            unit_str = f" {limits.get('unit')}" if limits.get("unit") else ""
            acc_max = limits.get("acceptable_max")
            acc_min = limits.get("acceptable_min")
            
            if acc_max == 0.0:
                why_explanations.append(f"✓ {param.title()} is Absent (compliant with pathogen standards).")
            elif acc_min is not None:
                why_explanations.append(f"✓ {param.title()} is {p_val}{unit_str} (acceptable: {acc_min} - {acc_max}).")
            else:
                why_explanations.append(f"✓ {param.title()} is {p_val}{unit_str} (acceptable: <= {acc_max}).")
    else:
        failed_params.sort(key=lambda x: x["exceedance_pct"], reverse=True)
        
        primary = failed_params[0]
        secondary_list = failed_params[1:]
        
        primary_title = primary["parameter"].title()
        primary_pct_str = f"{primary['exceedance_pct']}%" if primary["exceedance_pct"] != 999.0 else "Critical Presence"
        
        root_cause_reason = f"{primary_title} exceeds the standard by {primary_pct_str}. "
        if secondary_list:
            sec_phrases = []
            for sec in secondary_list[:2]:
                sec_pct_str = f"{sec['exceedance_pct']}%" if sec["exceedance_pct"] != 999.0 else "Critical Presence"
                sec_phrases.append(f"{sec['parameter'].title()} exceeds by {sec_pct_str}")
            root_cause_reason += "Secondary issues: " + ", ".join(sec_phrases) + "."
            
        for f in failed_params:
            p_name = f["parameter"].title()
            p_val = f["value"]
            limits = standards_to_use.get(f["parameter"], {})
            unit_str = f" {limits.get('unit')}" if limits.get("unit") else ""
            pct_str = f" ({f['exceedance_pct']}% above threshold)" if f["exceedance_pct"] != 999.0 else " (Critical Pathogen Violation)"
            
            why_explanations.append(f"• {p_name} measured {p_val}{unit_str}, exceeding acceptable limit of {f['limit_acc']}{unit_str}{pct_str}.")

    # 11. Purification Recommendations
    recommendations = []
    possible_sources = []
    possible_causes = []

    if failed_params:
        for idx, f in enumerate(failed_params):
            p_code = f["parameter"]
            p_name = p_code.title()
            source_info = contamination_sources.get(p_code, {
                "source": "Localized pipe corrosion or mineral dissolution",
                "cause": "Runoff or aquifer mineral leaching",
                "recommendation": "Install a sediment filter and carbon block filtration system."
            })
            
            possible_sources.append(source_info["source"])
            possible_causes.append(source_info["cause"])
            
            prefix = "Primary Action" if idx == 0 else f"Secondary Action ({p_name})"
            recommendations.append({
                "concern": p_name,
                "action": f"{prefix}: {source_info['recommendation']}"
            })
    else:
        if package_context in ["BPT", "CPT", "ROP"]:
            recommendations.append({
                "concern": "None",
                "action": "Primary Action: No filtration treatment required. Periodic seasonal monitoring is recommended."
            })
            possible_sources.append("Protected municipal water supply or groundwater aquifer")
            possible_causes.append("Natural balanced mineral dissolution")
        elif package_context == "GPT":
            recommendations.append({
                "concern": "None",
                "action": "Primary Action: Groundwater aquifer is stable and safe. Monitor seasonally for geological mineral changes."
            })
            possible_sources.append("Stable groundwater aquifer")
            possible_causes.append("Natural mineral leaching")
        elif package_context == "FCT":
            recommendations.append({
                "concern": "None",
                "action": "Primary Action: No pathogen disinfection required. Monitor microbiological safety periodically."
            })
            possible_sources.append("Microbiologically protected aquifer")
            possible_causes.append("No organic wastewater runoff")
        elif package_context == "DLB":
            recommendations.append({
                "concern": "None",
                "action": "Primary Action: Dialysis water quality is compliant. Ensure continuous carbon pre-filtration."
            })
            possible_sources.append("Purified dialysis water feed")
            possible_causes.append("Effective demineralization treatment")
        else:
            recommendations.append({
                "concern": "None",
                "action": "Primary Action: Water is compliant with chemical specifications."
            })
            possible_sources.append("Compliant environmental water source")
            possible_causes.append("Natural biological balance")

    distinct_sources = ", ".join(list(dict.fromkeys(possible_sources)))
    distinct_causes = ", ".join(list(dict.fromkeys(possible_causes)))

    return {
        "sample_id": sample_id,
        "report_no": report_no,
        "pdf_name": pdf_name,
        "health_score": health_score,
        "grade": grade,
        "grade_desc": grade_desc,
        "safety_status": safety_status,
        "confidence": confidence,
        "confidence_reason": confidence_reason,
        "suitability": suitability,
        "tested_count": tested_count,
        "passed_count": len(passed_params),
        "failed_count": len(failed_params),
        "failed_parameters": failed_params,
        "passed_parameters": passed_params,
        "penalties": penalties,
        "root_cause": root_cause_reason,
        "why_explanations": why_explanations,
        "recommendations": recommendations,
        "possible_sources": distinct_sources,
        "possible_causes": distinct_causes,
        "detected_package_type": detected_package_type,
        "package_context": package_context,
        "risk_level": risk_level,
        "scope_statement": scope_statement,
        "suitable_uses": suitable_uses,
        "not_recommended_uses": not_recommended_uses
    }


def run_quality_assessment(df, config, output_dir):
    """
    Main entry point for water quality assessments.
    Iterates over all rows, aggregates metrics, ranks samples, compiles the narrative story,
    and saves Excel, JSON, and PDF reports.
    """
    os.makedirs(output_dir, exist_ok=True)
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}

    # 1. Process each sample row
    assessments = []
    for _, row in df.iterrows():
        try:
            assessment = assess_sample(row, config, df_cols_lower)
            assessments.append(assessment)
        except Exception as e:
            print(f"[ERROR] Failed to assess row: {e}")

    if not assessments:
        print("[ERROR] No successful water quality assessments completed.")
        return None

    total_samples = len(assessments)
    
    # 2. Count safety classifications
    safe_count = sum(1 for a in assessments if a["risk_level"] == "SAFE")
    monitoring_count = sum(1 for a in assessments if a["risk_level"] == "NEEDS MONITORING")
    unsafe_count = sum(1 for a in assessments if a["risk_level"] == "UNSAFE")
    
    safe_pct = round((safe_count / total_samples) * 100, 1) if total_samples > 0 else 100.0

    # 3. Parameter Impact & Violation counts
    violation_counts = {}
    total_violations_pool = 0
    for a in assessments:
        for f in a["failed_parameters"]:
            param_title = f["parameter"].title()
            violation_counts[param_title] = violation_counts.get(param_title, 0) + 1
            total_violations_pool += 1

    parameter_impacts = []
    for param, count in sorted(violation_counts.items(), key=lambda x: x[1], reverse=True):
        contribution_pct = round((count / total_violations_pool) * 100, 2) if total_violations_pool > 0 else 0.0
        parameter_impacts.append({
            "parameter": param,
            "violations": count,
            "contribution_pct": contribution_pct
        })

    # Identify Most Common Issue KPI
    most_common_issue = "None"
    most_common_count = 0
    if parameter_impacts:
        most_common_issue = parameter_impacts[0]["parameter"]
        most_common_count = parameter_impacts[0]["violations"]

    # 4. Rank Samples (Safest & Highest Risk)
    # Safest: Sort by Score desc, then Passed count desc, then Failed count asc
    safest_sorted = sorted(assessments, key=lambda x: (-x["health_score"], -x["passed_count"], x["failed_count"]))
    top_5_safest = safest_sorted[:5]
    
    # Highest Risk: Sort by Score asc, then Failed count desc, then Passed count asc
    highest_risk_sorted = sorted(assessments, key=lambda x: (x["health_score"], -x["failed_count"], x["passed_count"]))
    top_5_highest_risk = highest_risk_sorted[:5]

    # Best (Safest) and Worst (Highest Risk) individual callouts
    best_sample_callout = safest_sorted[0] if safest_sorted else None
    worst_sample_callout = highest_risk_sorted[0] if highest_risk_sorted else None

    # 5. Dynamic Dataset Narrative (Water Quality Story)
    avg_score = round(float(np.mean([a["health_score"] for a in assessments])), 1)
    if avg_score >= 90.0:
        dataset_quality_class = "Excellent"
    elif avg_score >= 80.0:
        dataset_quality_class = "Good"
    elif avg_score >= 65.0:
        dataset_quality_class = "Moderate"
    elif avg_score >= 50.0:
        dataset_quality_class = "Poor"
    else:
        dataset_quality_class = "Unsafe"

    # Compile dynamic paragraphs
    non_compliant_count = monitoring_count + unsafe_count
    common_issue_clause = ""
    if most_common_issue != "None" and non_compliant_count > 0:
        affected_pct = round((most_common_count / non_compliant_count) * 100, 1)
        common_issue_clause = f"The most common water quality issue in the dataset is elevated {most_common_issue}, affecting {affected_pct}% of all non-compliant samples. "

    geologic_clause = ""
    if most_common_issue in ["Tds", "Total Dissolved Solids", "Total Hardness", "Hardness", "Calcium", "Magnesium"]:
        geologic_clause = "Water quality concerns are primarily associated with dissolved geologic solids and mineral hardness leaching into aquifers. "
    elif most_common_issue in ["Nitrate", "Nitrite", "Mfc Total Coliforms", "Esa Total Coliforms", "Mfc E Coli"]:
        geologic_clause = "Water quality concerns are primarily linked to surface runoff, agricultural leaching, or organic sewage infiltration. "

    story = (
        f"A total of {total_samples} water samples were analyzed in this processing batch. "
        f"Among these, {safe_count} samples ({safe_pct}%) fully comply with BIS drinking water standards and are classified as completely Safe. "
        f"{monitoring_count} samples require additional monitoring due to borderline/minor parameter exceedances, while "
        f"{unsafe_count} samples are classified as Unsafe due to significant limit violations or bacterial presence.\n\n"
        f"{common_issue_clause}{geologic_clause}"
        f"Overall, the dataset's average Water Quality Health Score is calculated at {avg_score} out of 100. "
        f"This classifies the overall dataset water quality condition as {dataset_quality_class} with localized areas of concern."
    )

    # 6. Critical Sample Alerts
    critical_alerts = []
    for a in assessments:
        if a["risk_level"] == "UNSAFE" and a["health_score"] < 70.0:
            critical_alerts.append({
                "sample_id": a["sample_id"],
                "health_score": a["health_score"],
                "grade": a["grade"],
                "violations": [f["parameter"].title() for f in a["failed_parameters"]],
                "root_cause": a["root_cause"],
                "recommendation": a["recommendations"][0]["action"] if a["recommendations"] else "No specific action logged."
            })

    # 7. Distributions (Grades & Suitability)
    grade_dist = {"Grade A": 0, "Grade B": 0, "Grade C": 0, "Grade D": 0, "Grade F": 0}
    suitability_dist = {"Suitable for Drinking": 0, "Suitable with Monitoring": 0, "Not Suitable for Drinking": 0}
    for a in assessments:
        grade_dist[a["grade"]] = grade_dist.get(a["grade"], 0) + 1
        suitability_dist[a["suitability"]] = suitability_dist.get(a["suitability"], 0) + 1

    # =================================================================
    # SAVE OUTPUT 1: sample_quality_scores.xlsx
    # =================================================================
    scores_path = os.path.join(output_dir, "sample_quality_scores.xlsx")
    try:
        score_rows = []
        for a in assessments:
            score_rows.append({
                "Sample ID": a["sample_id"],
                "Report No.": a["report_no"],
                "PDF Name": a["pdf_name"],
                "Health Score": a["health_score"],
                "Grade": a["grade"],
                "Safety Status": a["safety_status"],
                "Confidence": a["confidence"]
            })
        # Count package contexts to find primary assessment type
        context_counts = {}
        for a in assessments:
            ctx = a.get("package_context", "BPT")
            context_counts[ctx] = context_counts.get(ctx, 0) + 1
        primary_context = max(context_counts, key=context_counts.get) if context_counts else "BPT"
        
        package_names_display = {
            "BPT": "Drinking Water Screening",
            "CPT": "Comprehensive Potability Assessment",
            "GPT": "Groundwater Potability Assessment",
            "FCT": "Microbiological Safety Assessment",
            "TTPFC": "Freshwater Quality Assessment",
            "DLB": "Dialysis Water Assessment",
            "ROP": "RO Performance Assessment"
        }
        primary_assessment_name = package_names_display.get(primary_context, "Drinking Water Screening")

        pd.DataFrame(score_rows).to_excel(scores_path, index=False)
        print(f"[OK] Saved sample health scores Excel -> {scores_path}")
    except Exception as e:
        print(f"[ERROR] Failed to save sample_quality_scores.xlsx: {e}")

    # =================================================================
    # SAVE OUTPUT 2: water_quality_assessment.json
    # =================================================================
    json_path = os.path.join(output_dir, "water_quality_assessment.json")
    assessment_data = {
        "generated_at": pd.Timestamp.now().isoformat(),
        "total_samples": total_samples,
        "kpis": {
            "safe_count": safe_count,
            "monitoring_count": monitoring_count,
            "unsafe_count": unsafe_count,
            "safe_percentage": safe_pct,
            "average_health_score": avg_score,
            "overall_grade": dataset_quality_class,
            "most_common_issue": most_common_issue,
            "most_common_issue_samples": most_common_count,
            "primary_assessment_type": primary_assessment_name
        },
        "water_quality_story": story,
        "safest_samples": [{
            "sample_id": s["sample_id"], "score": s["health_score"], "grade": s["grade"], "status": s["safety_status"], "suitability": s["suitability"]
        } for s in top_5_safest],
        "highest_risk_samples": [{
            "sample_id": s["sample_id"], "score": s["health_score"], "grade": s["grade"], "status": s["safety_status"], "suitability": s["suitability"]
        } for s in top_5_highest_risk],
        "parameter_violations_impact": parameter_impacts,
        "critical_alerts": critical_alerts,
        "detailed_assessments": assessments
    }
    try:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(assessment_data, f, indent=4, ensure_ascii=False)
        print(f"[OK] Saved water quality assessment JSON -> {json_path}")
    except Exception as e:
        print(f"[ERROR] Failed to save water_quality_assessment.json: {e}")

    # =================================================================
    # SAVE OUTPUT 3: water_quality_assessment.xlsx (Styled rows)
    # =================================================================
    excel_path = os.path.join(output_dir, "water_quality_assessment.xlsx")
    try:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Sample Assessments"
        ws.row_dimensions[1].height = 28

        # Openpyxl styling setup
        header_fill = PatternFill("solid", start_color="1F4E78")
        font_header = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        left_align = Alignment(horizontal="left", vertical="center", wrap_text=True)
        thin_side = Side(style="thin", color="BFBFBF")
        cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        # Row Fills based on safety status
        safe_fill = PatternFill("solid", start_color="D1FAE5") # Light Green
        monitoring_fill = PatternFill("solid", start_color="FEF3C7") # Light Yellow
        unsafe_fill = PatternFill("solid", start_color="FEE2E2") # Light Red

        headers = [
            "Sample ID", "Tested", "Passed", "Failed", "Health Score", 
            "Grade", "Safety Status", "Confidence", "Suitability", 
            "Violation Reasons", "Probable Source", "Cause", "Recommendation"
        ]

        for col_idx, h_text in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=h_text)
            cell.font = font_header
            cell.fill = header_fill
            cell.alignment = center_align
            cell.border = cell_border

        for row_idx, a in enumerate(assessments, start=2):
            ws.row_dimensions[row_idx].height = 22
            
            # Select row fill
            status = a["safety_status"]
            risk_l = a.get("risk_level", "UNSAFE")
            if risk_l == "SAFE":
                row_fill = safe_fill
            elif risk_l == "NEEDS MONITORING":
                row_fill = monitoring_fill
            else:
                row_fill = unsafe_fill

            # Format list values
            recs_text = "; ".join([r["action"] for r in a["recommendations"]])
            whys_text = "; ".join(a["why_explanations"])

            row_data = [
                a["sample_id"],
                a["tested_count"],
                a["passed_count"],
                a["failed_count"],
                a["health_score"],
                a["grade"],
                a["safety_status"],
                a["confidence"],
                a["suitability"],
                whys_text,
                a["possible_sources"],
                a["possible_causes"],
                recs_text
            ]

            for col_idx, val in enumerate(row_data, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=val)
                cell.font = Font(name="Arial", size=9)
                cell.fill = row_fill
                cell.border = cell_border
                
                # Alignments
                if col_idx in [1, 5, 6, 7, 8, 9]:
                    cell.alignment = center_align
                    if col_idx == 7: # bold safety status
                        cell.font = Font(name="Arial", size=9, bold=True, color="065F46" if risk_l=="SAFE" else ("92400E" if risk_l=="NEEDS MONITORING" else "991B1B"))
                else:
                    cell.alignment = left_align

        # Autoadjust widths
        for column_cells in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in column_cells)
            col_letter = get_column_letter(column_cells[0].column)
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 11), 38)

        ws.freeze_panes = "A2"
        wb.save(excel_path)
        print(f"[OK] Saved styled water quality assessment Excel -> {excel_path}")
    except Exception as e:
        print(f"[ERROR] Failed to save water_quality_assessment.xlsx: {e}")

    # =================================================================
    # SAVE OUTPUT 4: Visual Charts & water_quality_assessment.pdf
    # =================================================================
    chart_dir = os.path.join(output_dir, "charts")
    os.makedirs(chart_dir, exist_ok=True)
    
    # Chart 1: Drinking Water Suitability Donut Chart
    png_suitability = os.path.join(chart_dir, "suitability_donut_chart.png")
    try:
        fig, ax = plt.subplots(figsize=(5, 4.5))
        labels = list(suitability_dist.keys())
        sizes = list(suitability_dist.values())
        colors = ["#10B981", "#F59E0B", "#EF4444"] # Green, Orange, Red
        
        # Filter out 0-size elements to prevent rendering labels for empty sectors
        pie_labels = [f"{lbl}\n({sz})" for lbl, sz in zip(labels, sizes) if sz > 0]
        pie_sizes = [sz for sz in sizes if sz > 0]
        pie_colors = [c for c, sz in zip(colors, sizes) if sz > 0]

        if pie_sizes:
            wedges, texts, autotexts = ax.pie(
                pie_sizes, labels=pie_labels, colors=pie_colors, 
                autopct="%1.1f%%", startangle=90, pctdistance=0.75,
                textprops=dict(color="#0F172A", fontsize=8.5, weight="bold")
            )
            # Draw center white circle to make it a donut
            centre_circle = plt.Circle((0,0), 0.50, fc='white')
            fig.gca().add_artist(centre_circle)
        else:
            ax.text(0.5, 0.5, "No Data Available", ha="center", va="center")

        ax.axis('equal')  
        plt.title("Drinking Water Suitability Distribution", fontsize=10, weight="bold", color="#1F4E78", pad=15)
        plt.tight_layout()
        plt.savefig(png_suitability, dpi=150)
        plt.close()
    except Exception as e:
        print(f"[ERROR] Suitability donut chart failed: {e}")

    # Chart 2: Water Quality Grade Distribution Bar Chart
    png_grades = os.path.join(chart_dir, "grade_distribution_chart.png")
    try:
        fig, ax = plt.subplots(figsize=(5, 4.5))
        grades = list(grade_dist.keys())
        counts = list(grade_dist.values())
        colors = ["#10B981", "#3B82F6", "#F59E0B", "#EF4444", "#7F1D1D"] # Green, Blue, Orange, LightRed, DarkRed
        
        bars = ax.bar(grades, counts, color=colors, edgecolor="#E2E8F0", width=0.55)
        ax.set_ylabel("Number of Samples", fontsize=9, weight="bold", color="#475569")
        ax.set_title("Water Quality Grade Distribution", fontsize=10, weight="bold", color="#1F4E78", pad=15)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_color('#CBD5E1')
        ax.spines['bottom'].set_color('#CBD5E1')
        ax.tick_params(axis='both', colors='#475569', labelsize=8.5)
        
        # Add labels on top of bars
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax.annotate(f'{int(height)}',
                            xy=(bar.get_x() + bar.get_width() / 2, height),
                            xytext=(0, 3),  # 3 points vertical offset
                            textcoords="offset points",
                            ha='center', va='bottom', fontsize=9, weight="bold")
                            
        plt.tight_layout()
        plt.savefig(png_grades, dpi=150)
        plt.close()
    except Exception as e:
        print(f"[ERROR] Grade bar chart failed: {e}")

    # Chart 3: Parameter Impact (Violation Contribution) Pie/Bar Chart
    png_impact = os.path.join(chart_dir, "parameter_impact_chart.png")
    try:
        fig, ax = plt.subplots(figsize=(6, 4.5))
        if parameter_impacts:
            impact_labels = [f"{i['parameter']}\n({i['violations']} violations)" for i in parameter_impacts[:5]]
            impact_sizes = [i["contribution_pct"] for i in parameter_impacts[:5]]
            
            # If there are more than 5, group into "Others"
            if len(parameter_impacts) > 5:
                others_count = sum(i["violations"] for i in parameter_impacts[5:])
                others_pct = sum(i["contribution_pct"] for i in parameter_impacts[5:])
                impact_labels.append(f"Others\n({others_count} violations)")
                impact_sizes.append(others_pct)

            ax.pie(
                impact_sizes, labels=impact_labels, autopct="%1.1f%%", startangle=140,
                textprops=dict(color="#0F172A", fontsize=8, weight="bold"),
                colors=["#EF4444", "#F59E0B", "#3B82F6", "#8B5CF6", "#EC4899", "#64748B"]
            )
        else:
            ax.text(0.5, 0.5, "No Limit Violations Detected\nAll Parameters Compliant", ha="center", va="center", fontsize=10, weight="bold", color="#059669")
            ax.axis('off')

        ax.axis('equal')
        plt.title("Parameter Violation Impact Contribution %", fontsize=10, weight="bold", color="#1F4E78", pad=15)
        plt.tight_layout()
        plt.savefig(png_impact, dpi=150)
        plt.close()
    except Exception as e:
        print(f"[ERROR] Parameter impact chart failed: {e}")

    # Compile the Dynamic, publication-quality PDF report!
    pdf_path = os.path.join(output_dir, "water_quality_assessment.pdf")
    try:
        plt.rcParams["font.family"] = "sans-serif"
        plt.rcParams["font.sans-serif"] = ["Arial", "Segoe UI", "DejaVu Sans"]

        with PdfPages(pdf_path) as pdf:
            # ----------------------------------------------------
            # PAGE 1: COVER PAGE & WATER QUALITY STORY
            # ----------------------------------------------------
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.axis("off")
            
            # Background decoration
            fig.patch.set_facecolor("#FFFFFF")
            ax.fill_between([0, 1], [0.88, 0.88], [0.98, 0.98], color="#1F4E78", transform=ax.transAxes)
            fig.text(0.5, 0.925, "WATER QUALITY INTELLIGENCE REPORT", color="white", fontsize=16, weight="bold", ha="center")
            fig.text(0.5, 0.895, "Assessment & Decision Support Analytics Summary", color="#DBEAFE", fontsize=10, ha="center")

            # Metadata Info
            meta_y = 0.84
            fig.text(0.1, meta_y, f"Generated: {pd.Timestamp.now().strftime('%B %d, %Y %I:%M %p')}", fontsize=8.5, color="#64748B")
            fig.text(0.1, meta_y - 0.02, f"Total Reports Analyzed: {total_samples}", fontsize=8.5, color="#64748B")
            fig.text(0.9, meta_y, "BIS standards: IS 10500 : 2012", fontsize=8.5, color="#64748B", ha="right")
            fig.text(0.9, meta_y - 0.02, "Scope: Tested Parameters Only", fontsize=8.5, color="#64748B", ha="right")

            ax.plot([0.1, 0.9], [0.80, 0.80], color="#E2E8F0", transform=ax.transAxes, linewidth=1)

            # KPIs Row
            fig.text(0.1, 0.76, "DATASET KEY METRICS", fontsize=10, weight="bold", color="#1F4E78")
            kpi_y = 0.67
            
            # Safe samples
            fig.text(0.1, kpi_y, "Safe Samples\n(Compliant)", fontsize=8, color="#475569")
            fig.text(0.1, kpi_y - 0.035, f"{safe_count}", fontsize=15, weight="bold", color="#059669")
            
            # Monitoring samples
            fig.text(0.3, kpi_y, "Needs Monitoring\n(Borderline)", fontsize=8, color="#475569")
            fig.text(0.3, kpi_y - 0.035, f"{monitoring_count}", fontsize=15, weight="bold", color="#D97706")
            
            # Unsafe samples
            fig.text(0.52, kpi_y, "Unsafe Samples\n(Pathogen/Exceed)", fontsize=8, color="#475569")
            fig.text(0.52, kpi_y - 0.035, f"{unsafe_count}", fontsize=15, weight="bold", color="#EF4444" if unsafe_count>0 else "#059669")
            
            # Most Common Issue
            fig.text(0.74, kpi_y, "Most Common\nIssue", fontsize=8, color="#475569")
            issue_disp = most_common_issue.replace("Total ", "") if len(most_common_issue) > 12 else most_common_issue
            fig.text(0.74, kpi_y - 0.035, f"{issue_disp}", fontsize=12, weight="bold", color="#991B1B" if most_common_count > 0 else "#059669")
            fig.text(0.74, kpi_y - 0.05, f"({most_common_count} samples)" if most_common_count > 0 else "None", fontsize=7.5, color="#64748B")

            ax.plot([0.1, 0.9], [0.60, 0.60], color="#E2E8F0", transform=ax.transAxes, linewidth=1)

            # Water Quality Story (Narrative)
            fig.text(0.1, 0.56, "WATER QUALITY STORY (DATASET NARRATIVE)", fontsize=10, weight="bold", color="#1F4E78")
            
            story_paragraphs = story.split("\n\n")
            narrative_y = 0.52
            for p in story_paragraphs:
                # Wrap lines
                words = p.split()
                lines = []
                curr_line = []
                for w in words:
                    if len(" ".join(curr_line + [w])) > 85:
                        lines.append(" ".join(curr_line))
                        curr_line = [w]
                    else:
                        curr_line.append(w)
                lines.append(" ".join(curr_line))
                
                for line in lines:
                    fig.text(0.1, narrative_y, line, fontsize=9.5, color="#1E293B", linespacing=1.4)
                    narrative_y -= 0.021
                narrative_y -= 0.01

            # Footnote
            fig.text(0.5, 0.03, "Page 1 of 4  |  AquaWQAP Decision Support Platform", fontsize=8, color="#94A3B8", ha="center")
            pdf.savefig(fig, dpi=150)
            plt.close(fig)

            # ----------------------------------------------------
            # PAGE 2: VISUAL CHART DISTRIBUTIONS
            # ----------------------------------------------------
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.axis("off")
            
            fig.text(0.1, 0.94, "WATER QUALITY ASSESSMENT VISUALIZATIONS", fontsize=12, weight="bold", color="#1F4E78")
            ax.plot([0.1, 0.9], [0.92, 0.92], color="#E2E8F0", transform=ax.transAxes, linewidth=1)

            # Embed suitability donut (Top Left)
            if os.path.exists(png_suitability):
                img = mpimg.imread(png_suitability)
                new_ax = fig.add_axes([0.08, 0.50, 0.40, 0.38])
                new_ax.imshow(img)
                new_ax.axis("off")

            # Embed grade distribution bar (Top Right)
            if os.path.exists(png_grades):
                img = mpimg.imread(png_grades)
                new_ax = fig.add_axes([0.52, 0.50, 0.40, 0.38])
                new_ax.imshow(img)
                new_ax.axis("off")

            # Embed parameter impact pie (Bottom Center)
            if os.path.exists(png_impact):
                img = mpimg.imread(png_impact)
                new_ax = fig.add_axes([0.22, 0.10, 0.56, 0.38])
                new_ax.imshow(img)
                new_ax.axis("off")

            # Footer
            fig.text(0.5, 0.03, "Page 2 of 4  |  AquaWQAP Decision Support Platform", fontsize=8, color="#94A3B8", ha="center")
            pdf.savefig(fig, dpi=150)
            plt.close(fig)

            # ----------------------------------------------------
            # PAGE 3: SAFEST & HIGHEST RISK SAMPLES & CRITICAL ALERTS
            # ----------------------------------------------------
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.axis("off")

            fig.text(0.1, 0.94, "SAFEST, HIGHEST RISK & CRITICAL ALERTS", fontsize=12, weight="bold", color="#1F4E78")
            ax.plot([0.1, 0.9], [0.92, 0.92], color="#E2E8F0", transform=ax.transAxes, linewidth=1)

            # Top 3 Safest Samples
            fig.text(0.1, 0.88, "Top Safest Water Samples (Highest Health Scores)", fontsize=10, weight="bold", color="#059669")
            safe_y = 0.85
            for idx, s in enumerate(top_5_safest[:3]):
                num_t = s["tested_count"]
                num_p = s["passed_count"]
                text = f"{idx+1}. Sample ID: {s['sample_id']}  |  Score: {s['health_score']}/100 ({s['grade']})  |  Status: {s['safety_status']}\n   Reason: All {num_p} of {num_t} tested parameters comply with BIS standards."
                fig.text(0.1, safe_y, text, fontsize=8.5, color="#1E293B")
                safe_y -= 0.042

            # Top 3 Highest Risk Samples
            fig.text(0.1, 0.70, "Top Highest Risk Water Samples (Lowest Health Scores)", fontsize=10, weight="bold", color="#991B1B")
            risk_y = 0.67
            for idx, s in enumerate(top_5_highest_risk[:3]):
                num_t = s["tested_count"]
                num_f = s["failed_count"]
                text = f"{idx+1}. Sample ID: {s['sample_id']}  |  Score: {s['health_score']}/100 ({s['grade']})  |  Status: {s['safety_status']}\n   Reason: {num_f} parameters exceed limits. {s['root_cause']}"
                
                # Wrap text if long
                if len(text) > 115:
                    text = text[:112] + "..."
                fig.text(0.1, risk_y, text, fontsize=8.5, color="#1E293B")
                risk_y -= 0.042

            ax.plot([0.1, 0.9], [0.52, 0.52], color="#E2E8F0", transform=ax.transAxes, linewidth=1)

            # Critical Alerts Section
            fig.text(0.1, 0.48, "⚠️ CRITICAL HEALTH ALERTS (ACTION REQUIRED)", fontsize=10, weight="bold", color="#C65911")
            
            alert_y = 0.44
            if critical_alerts:
                for idx, alert in enumerate(critical_alerts[:2]): # show top 2 critical alerts
                    # Draw a warning bounding box
                    box_rect = fig.add_axes([0.1, alert_y - 0.12, 0.8, 0.13])
                    box_rect.set_facecolor("#FEF2F2")
                    box_rect.spines['top'].set_color('#FECACA')
                    box_rect.spines['bottom'].set_color('#FECACA')
                    box_rect.spines['left'].set_color('#FECACA')
                    box_rect.spines['right'].set_color('#FECACA')
                    box_rect.xaxis.set_visible(False)
                    box_rect.yaxis.set_visible(False)
                    
                    fig.text(0.12, alert_y - 0.015, f"CRITICAL HAZARD DETECTED: Sample ID {alert['sample_id']}", fontsize=8.5, weight="bold", color="#991B1B")
                    fig.text(0.12, alert_y - 0.035, f"Score: {alert['health_score']}/100 ({alert['grade']})  |  Violations: {', '.join(alert['violations'])}", fontsize=8, color="#7F1D1D")
                    
                    cause_txt = f"Cause: {alert['root_cause']}"
                    if len(cause_txt) > 90: cause_txt = cause_txt[:87] + "..."
                    fig.text(0.12, alert_y - 0.065, cause_txt, fontsize=8, color="#475569")
                    
                    rec_txt = f"Recommendation: {alert['recommendation']}"
                    if len(rec_txt) > 90: rec_txt = rec_txt[:87] + "..."
                    fig.text(0.12, alert_y - 0.09, rec_txt, fontsize=8, color="#1E293B", weight="bold")
                    
                    alert_y -= 0.16
            else:
                fig.text(0.12, alert_y, "✓ No critical water quality hazards (scores < 70 and Unsafe) detected in this dataset.", fontsize=9, color="#059669", style="italic")

            # Footer
            fig.text(0.5, 0.03, "Page 3 of 4  |  AquaWQAP Decision Support Platform", fontsize=8, color="#94A3B8", ha="center")
            pdf.savefig(fig, dpi=150)
            plt.close(fig)

            # ----------------------------------------------------
            # PAGE 4: DETAILED SAMPLE DIRECTORY (GRID TABLE)
            # ----------------------------------------------------
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.axis("off")
            
            fig.text(0.1, 0.94, "SAMPLE ANALYSIS DIRECTORY & CLINICAL ASSESSMENT", fontsize=12, weight="bold", color="#1F4E78")
            ax.plot([0.1, 0.9], [0.92, 0.92], color="#E2E8F0", transform=ax.transAxes, linewidth=1)

            # Build matrix table of top 18 samples to show directory in PDF
            dir_table = [["Sample ID", "Score", "Grade", "Safety Status", "Confidence", "Drinking Suitability"]]
            for a in assessments[:18]:
                dir_table.append([
                    a["sample_id"],
                    f"{a['health_score']}",
                    a["grade"].replace("Grade ", ""),
                    a["safety_status"],
                    a["confidence"],
                    a["suitability"].replace("Suitable", "Suit.")
                ])
                
            t_ax = fig.add_axes([0.1, 0.10, 0.8, 0.78])
            t_ax.axis("off")
            tbl = t_ax.table(cellText=dir_table, loc="center", cellLoc="center")
            tbl.auto_set_font_size(False)
            tbl.set_fontsize(8)
            tbl.scale(1.0, 1.4)
            
            # Table headers style
            for col in range(6):
                cell = tbl[0, col]
                cell.set_text_props(weight="bold", color="white")
                cell.set_facecolor("#1F4E78")
                
            # Row coloring based on safety status
            for r_idx in range(1, len(dir_table)):
                status_val = dir_table[r_idx][3]
                risk_l = PACKAGE_RISK_MAP.get(status_val, "UNSAFE")
                row_color = "#D1FAE5" if risk_l == "SAFE" else ("#FEF3C7" if risk_l == "NEEDS MONITORING" else "#FEE2E2")
                for c_idx in range(6):
                    tbl[r_idx, c_idx].set_facecolor(row_color)

            # Footer
            fig.text(0.5, 0.03, "Page 4 of 4  |  AquaWQAP Decision Support Platform", fontsize=8, color="#94A3B8", ha="center")
            pdf.savefig(fig, dpi=150)
            plt.close(fig)

        print(f"[OK] Saved publication-quality water quality assessment PDF -> {pdf_path}")
    except Exception as e:
        print(f"[ERROR] PDF generation failed: {e}")
        import traceback
        traceback.print_exc()

    return assessment_data

if __name__ == "__main__":
    # Test script entry point
    pass
