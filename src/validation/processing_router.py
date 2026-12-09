# processing_router.py
import os
import json
import traceback
import gc
import shutil

# Global LIMS Metadata Versions
APP_VERSION = "3.0.0"
PIPELINE_VERSION = "2.1.0"
OCR_MODEL_VERSION = "PaddleOCR_v4"


from src.validation.file_validator import (

    validate_pdf,

    move_file
)

from src.digital_pipeline.digital_pdf_processor import (

    process_digital_pdf
)

from src.scanned_pipeline.scanned_pdf_processor import (

    process_scanned_pdf
)


# =========================================================
# DYNAMIC CONFIG LOADER
# =========================================================

def get_config_val(config_name, key, default):
    paths = [
        os.path.join("configs", f"{config_name}.json"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs", f"{config_name}.json")
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f).get(key, default)
            except Exception as e:
                print(f"Error loading {config_name}.json: {e}")
    return default

TRUE_PDF_DIR = get_config_val("paths", "true_pdf_dir", "data/valid_pdfs")
FALSE_PDF_DIR = get_config_val("paths", "false_pdf_dir", "data/false_pdfs")

DIGITAL_TRUE_DIR = os.path.join(

    TRUE_PDF_DIR,

    "save_as_pdfs"
)

SCANNED_TRUE_DIR = os.path.join(

    TRUE_PDF_DIR,

    "print_to_pdfs"
)


# =========================================================
# CREATE REQUIRED DIRECTORIES
# =========================================================

os.makedirs(TRUE_PDF_DIR, exist_ok=True)

os.makedirs(FALSE_PDF_DIR, exist_ok=True)

os.makedirs(DIGITAL_TRUE_DIR, exist_ok=True)

os.makedirs(SCANNED_TRUE_DIR, exist_ok=True)


# =========================================================
# CHECK FOR EMPTY RESULTS
# =========================================================

def check_if_empty_results(final_report):
    """
    Checks if a parsed final report has zero valid test results in the "Result" column.
    """
    if not final_report:
        return True
        
    physical = final_report.get("physical_parameters", {})
    chemical = final_report.get("chemical_parameters", {})
    
    total_valid_values = 0
    
    def is_valid_result(val):
        if not val:
            return False
        val_str = str(val).strip().lower()
        if val_str == "" or val_str == "nan" or val_str == "none":
            return False
            
        # Ignore common units if they got misplaced in value
        units = {
            "mg/l", "ppm", "ntu", "ph", "ms/cm", "µs/cm", "us/cm", "hazen", "cfu/ml", "absent/present",
            "μs/cm", "s/cm", "ug/l", "mg / l", "colony forming units cfu/ml", "cfu / ml", "colony forming units",
            "rating", "6.5 to 8.5", "no relaxation", "6.5 to 8.5 no relaxation", "agreeable", "unobjectionable",
            "mg/l as caco3", "cfu/100ml", "cfu / 100 ml", "cfu / ml", "uf06ds/cm", "uf0b0c", "°c", "c",
            "acceptable", "permissible", "agreeable rating", "agreeable rating cfu/ml", "agreeable rating cfu"
        }
        if val_str in units or "/" in val_str:
            return False
            
        # Check for multi-character unit keywords as distinct words
        import re
        for u in units:
            if len(u) > 1 and re.search(r"\b" + re.escape(u) + r"\b", val_str):
                return False
            
        # Ignore limit text
        limit_text = {"no relaxation", "not applicable", "ns", "nr", "acceptable", "permissible"}
        if val_str in limit_text:
            return False
            
        # Reject placeholder symbols
        import re
        if re.match(r"^[_\-\*\?\.\s/]+$", val_str):
            return False
            
        # Re-use is_valid_value logic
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
            
        # If it's a number
        val_clean = val_str.replace(",", "")
        try:
            float(val_clean)
            return True
        except ValueError:
            pass
            
        return False

    for param, details in physical.items():
        if isinstance(details, dict):
            val = details.get("value")
            if is_valid_result(val):
                total_valid_values += 1
                
    for param, details in chemical.items():
        if isinstance(details, dict):
            val = details.get("value")
            if is_valid_result(val):
                total_valid_values += 1
                
    print(f"\n[CHECK] Total valid result values found: {total_valid_values}")
    return total_valid_values < 1


def check_is_partially_extracted(file_name):
    """
    Checks if a processed report's JSON is missing any standard parameters
    that are present in the raw extracted tables of the PDF.
    """
    if not file_name:
        return True
    clean_name = os.path.splitext(file_name)[0]
    json_dir = os.path.join("processed_data", "json", clean_name)
    tables_path = os.path.join(json_dir, "extracted_tables.json")
    param_path = os.path.join(json_dir, "parameter_data.json")
    if not os.path.exists(param_path) or not os.path.exists(tables_path):
        from src.report_generation.report_json_generator import reconstruct_json_from_db
        if reconstruct_json_from_db(json_dir):
            return False
        return True
        
    try:
        import re
        from src.parameter_extraction.parameter_normalizer import normalize_parameter_name, should_skip_parameter, ConfigLoader
        
        # Load standard parameters list dynamically
        phys_set, chem_set = ConfigLoader.get_parameters()
        all_standard_params = phys_set | chem_set
        
        # Load parsed parameters
        with open(param_path, "r", encoding="utf-8") as f:
            parsed_data = json.load(f)
        phys = parsed_data.get("physical_parameters", {})
        chem = parsed_data.get("chemical_parameters", {})
        all_extracted_keys = set(phys.keys()) | set(chem.keys())
        
        # Load raw tables
        with open(tables_path, "r", encoding="utf-8") as f:
            tables = json.load(f)
            
        for table in tables:
            rows = []
            if "table_data" in table:
                rows = table.get("table_data", [])
            elif "ocr_data" in table:
                from src.parameter_extraction.parameter_table_parser import group_rows
                rows = group_rows(table.get("ocr_data", []))
                
            for row in rows:
                param_text = None
                if isinstance(row, list) and len(row) > 0:
                    first_cell = row[0]
                    if isinstance(first_cell, dict):
                        from src.parameter_extraction.parameter_table_parser import extract_table_row
                        extracted_row = extract_table_row(row)
                        if extracted_row:
                            param_text = extracted_row.get("parameter")
                    else:
                        non_empty = [str(c).strip() for c in row if str(c).strip()]
                        if non_empty:
                            first_token = non_empty[0]
                            is_serial = False
                            if first_token.isdigit() or re.match(r'^\d+[\.\)\-]?$', first_token):
                                is_serial = True
                            elif first_token.lower() in ["sl no", "s.no", "sl.no", "s no", "sl. no.", "sl. no"]:
                                is_serial = True
                            if is_serial and len(non_empty) > 1:
                                param_text = non_empty[1]
                            else:
                                param_text = non_empty[0]
                                
                if param_text:
                    if should_skip_parameter(param_text):
                        continue
                    normalized = normalize_parameter_name(param_text)
                    if normalized and normalized in all_standard_params:
                        if normalized not in all_extracted_keys:
                            print(f"[INFO] Expected parameter '{normalized}' (derived from '{param_text}') is missing from extracted data.")
                            return True
                            
        return False
    except Exception as e:
        print(f"Error checking partially extracted status: {e}")
        return True


# =========================================================
# GARBAGE COLLECTION STORAGE HANDLER
# =========================================================
def run_garbage_collection_sweeper():
    """Sweeps garbage_collection/ to remove temporary files older than 30 days
    or purges files once the total folder size ceiling exceeds 5GB."""
    gc_root = get_config_val("report_config", "garbage_collection_dir", "garbage_collection")
    if not os.path.exists(gc_root):
        return
        
    import time
    now = time.time()
    cutoff_sec = 30 * 24 * 60 * 60  # 30 days
    
    # 1. Purge items older than 30 days
    for root, dirs, files in os.walk(gc_root, topdown=False):
        for f in files:
            fp = os.path.join(root, f)
            try:
                mtime = os.path.getmtime(fp)
                if (now - mtime) > cutoff_sec:
                    os.remove(fp)
            except Exception:
                pass
        # Clean up empty directories
        for d in dirs:
            dp = os.path.join(root, d)
            try:
                if not os.listdir(dp):
                    os.rmdir(dp)
            except Exception:
                pass

    # 2. Purge files if total folder size exceeds 5GB
    limit_bytes = 5 * 1024 * 1024 * 1024  # 5GB
    all_files = []
    total_size = 0
    
    for root, dirs, files in os.walk(gc_root):
        for f in files:
            fp = os.path.join(root, f)
            try:
                sz = os.path.getsize(fp)
                mtime = os.path.getmtime(fp)
                total_size += sz
                all_files.append((fp, sz, mtime))
            except Exception:
                pass
                
    if total_size > limit_bytes:
        # Sort by mtime (oldest first) to delete oldest items first
        all_files.sort(key=lambda x: x[2])
        for fp, sz, mtime in all_files:
            try:
                os.remove(fp)
                total_size -= sz
                if total_size <= limit_bytes:
                    break
            except Exception:
                pass
                
        # Clean up empty directories
        for root, dirs, files in os.walk(gc_root, topdown=False):
            for d in dirs:
                dp = os.path.join(root, d)
                try:
                    if not os.listdir(dp):
                        os.rmdir(dp)
                except Exception:
                    pass

def copy_to_garbage_collection(file_name):
    import shutil
    base_name = os.path.splitext(file_name)[0]
    gc_root = get_config_val("report_config", "garbage_collection_dir", "garbage_collection")
    gc_dir = os.path.join(gc_root, base_name)
    os.makedirs(gc_dir, exist_ok=True)
    
    # 1. Unused JSON/Text raw intermediates (Only copy debug.txt / processing_debug_log.json raw log.
    # Exclude active reports and OCR caching files: consolidated_report.json, report_metadata.json, parameter_data.json, ocr_results.json)
    json_src = os.path.join("processed_data/json", base_name)
    if os.path.exists(json_src):
        for f in os.listdir(json_src):
            if f in ["debug.txt", "processing_debug_log.json"]:
                try:
                    shutil.copy2(os.path.join(json_src, f), gc_dir)
                except Exception:
                    pass
            
    # 2. Converted raw page images (Completely unused by OCR after binarization/cropping)
    img_src = os.path.join("processed_data/images", base_name)
    if os.path.exists(img_src):
        for f in os.listdir(img_src):
            try:
                shutil.copy2(os.path.join(img_src, f), gc_dir)
            except Exception:
                pass
                
    # Run the sweeper to enforce retention limits and safe folder ceilings
    try:
        run_garbage_collection_sweeper()
    except Exception as e:
        print(f"GC sweeper failed: {e}")

# =========================================================
# ROUTE SINGLE PDF
# ========================================================
def route_pdf(
    pdf_path,
    current_index=None,
    total_files=None,
    batch_id=None,
    retry_count=0
):
    import time
    from datetime import datetime
    
    start_time_dt = datetime.now()
    t_start = time.time()
    
    if not batch_id:
        batch_id = start_time_dt.strftime("IBWQAP-%d%m%YH%H%M%S")
        
    def get_mem():
        try:
            import psutil
            return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
        except Exception:
            return 0.0
            
    from src.ocr.paddle_ocr_engine import reset_ocr_time, get_accumulated_ocr_time
    from src.database.performance_monitor import log_file_run
    
    reset_ocr_time()

    # =====================================================
    # DYNAMIC PATH LOADING
    # =====================================================
    true_pdf_dir = get_config_val("paths", "true_pdf_dir", "data/valid_pdfs")
    false_pdf_dir = get_config_val("paths", "false_pdf_dir", "data/false_pdfs")
    digital_true_dir = os.path.join(true_pdf_dir, "save_as_pdfs")
    scanned_true_dir = os.path.join(true_pdf_dir, "print_to_pdfs")

    os.makedirs(true_pdf_dir, exist_ok=True)
    os.makedirs(false_pdf_dir, exist_ok=True)
    os.makedirs(digital_true_dir, exist_ok=True)
    os.makedirs(scanned_true_dir, exist_ok=True)

    # =====================================================
    # HEADER
    # =====================================================

    print("\n" + "#" * 50)

    if (
        current_index is not None
        and total_files is not None
    ):
        print(
            f"PDF {current_index} / {total_files}"
        )

    print("#" * 50)

    print("\nSTARTING PDF PIPELINE RUN")
    print(
        f"PDF: {os.path.basename(pdf_path)}"
    )

    # Check if the PDF has already been validated and routed to prevent duplicate movement
    file_dir = os.path.abspath(os.path.dirname(pdf_path))
    true_abs = os.path.abspath(true_pdf_dir)
    false_abs = os.path.abspath(false_pdf_dir)
    is_already_routed = file_dir.startswith(true_abs) or file_dir.startswith(false_abs) or "valid_pdfs" in file_dir or "false_pdf" in file_dir or "false_pdfs" in file_dir

    # =====================================================
    # VALIDATE PDF (ALWAYS RUNS TO GET METADATA/PIPELINE)
    # =====================================================
    t_val_start = time.time()
    validation_result = validate_pdf(pdf_path)
    validation_result["batch_id"] = batch_id
    validation_time = time.time() - t_val_start

    # Check for exact duplicate by file hash (SHA-256) - ONLY IF VALID PDF
    file_hash = validation_result.get("sha256")
    if file_hash and validation_result.get("is_valid_pdf"):
        from src.database.database_manager import check_duplicate_by_hash, insert_duplicate_file, get_original_batch_id
        dup_record = check_duplicate_by_hash(file_hash)
        if dup_record:
            is_partial = check_is_partially_extracted(dup_record.get("file_name", ""))
            if is_partial:
                print(f"\n[INFO] Duplicate file detected ({dup_record.get('file_name')}), but existing data is partially extracted. Bypassing duplicate skip to re-extract.")
            else:
                print("\nThis file has already been processed.")
                
                # Move duplicate file automatically to data/duplicate_pdfs/
                duplicate_dir = os.path.join("data", "duplicate_pdfs")
                os.makedirs(duplicate_dir, exist_ok=True)
                
                from src.validation.file_validator import move_file as move_pdf_file
                move_pdf_file(pdf_path, duplicate_dir)
                
                moved_path = os.path.join(duplicate_dir, os.path.basename(pdf_path))
                if not os.path.exists(moved_path):
                    # Search if there is a collision-renamed version in duplicate_dir
                    base_name = os.path.basename(pdf_path)
                    name, ext = os.path.splitext(base_name)
                    for f in os.listdir(duplicate_dir):
                        if f.startswith(name) and f.endswith(ext):
                            moved_path = os.path.join(duplicate_dir, f)
                            
                original_batch_id = get_original_batch_id(dup_record.get("file_name"))
                
                # Store duplicate event in database
                insert_duplicate_file(
                    file_name=os.path.basename(pdf_path),
                    file_hash=file_hash,
                    original_batch_id=original_batch_id,
                    original_file_name=dup_record.get("file_name"),
                    duplicate_reason="Exact Duplicate (SHA256 Match)",
                    duplicate_path=moved_path
                )
                
                # Store duplicate event in process array json and excel
                try:
                    from src.report_generation.report_updater import update_outputs_and_reports
                    update_outputs_and_reports(
                        file_name=os.path.basename(pdf_path),
                        validation=validation_result,
                        regenerate_master=False
                    )
                except Exception as e:
                    print(f"Error logging duplicate to process array: {e}")

                # Log file run performance as skipped
                total_time = time.time() - t_start
                end_time_dt = datetime.now()
                log_file_run(
                    file_name=os.path.basename(pdf_path),
                    sample_id=dup_record.get("sample_id", "N/A"),
                    report_number=dup_record.get("report_no", "N/A"),
                    classification="Saved PDF" if validation_result.get("pdf_type") == "save_as_pdf" else "Printed PDF",
                    start_time=start_time_dt,
                    end_time=end_time_dt,
                    validation_time=validation_time,
                    ocr_time=0.0,
                    extraction_time=0.0,
                    total_time=total_time,
                    retry_count=retry_count,
                    status="SKIPPED",
                    success="SKIPPED",
                    batch_id=batch_id
                )
                
                return {
                    "status": "success",
                    "pipeline": validation_result.get("processing_pipeline", "unknown"),
                    "validation_result": validation_result,
                    "processing_result": {"skipped": True, "reason": "duplicate_file", "message": "This file has already been processed."}
                }

    # =====================================================
    # STAGE 1: VALIDATION & ROUTING (ONLY RUNS ON RAW PDFs)
    # =====================================================
    if not is_already_routed:
        print("\n[STAGE 1] VALIDATING & ROUTING RAW PDF")
        
        if not validation_result["is_valid_pdf"]:
            print("\nINVALID / FALSE PDF DETECTED")
            print(
                f"CATEGORY: {validation_result['document_category']}"
            )

            # Move False PDF
            move_status = move_file(
                pdf_path,
                false_pdf_dir
            )

            if move_status:
                print(f"\nMOVED TO: {false_pdf_dir}/")
            else:
                print("\nFAILED TO MOVE FALSE PDF")

            total_time = time.time() - t_start
            end_time_dt = datetime.now()
            log_file_run(
                file_name=os.path.basename(pdf_path),
                sample_id="N/A",
                report_number="N/A",
                classification="Scanned",
                start_time=start_time_dt,
                end_time=end_time_dt,
                validation_time=validation_time,
                ocr_time=0.0,
                extraction_time=0.0,
                total_time=total_time,
                retry_count=retry_count,
                status="FAILED",
                success="FAILED",
                batch_id=batch_id
            )
            return {
                "status": "failed",
                "reason": "invalid_pdf",
                "validation_result": validation_result
            }

        # Valid PDF -> Move it to its classified directory before extraction
        processing_pipeline = validation_result["processing_pipeline"]
        print("\nVALID PDF DETECTED")
        print(f"PIPELINE: {processing_pipeline}")

        if processing_pipeline == "digital_pipeline":
            target_dir = digital_true_dir
        elif processing_pipeline == "scanned_pipeline":
            target_dir = scanned_true_dir
        else:
            print("\nUNKNOWN PROCESSING PIPELINE")
            total_time = time.time() - t_start
            end_time_dt = datetime.now()
            log_file_run(
                file_name=os.path.basename(pdf_path),
                sample_id="N/A",
                report_number="N/A",
                classification="Scanned",
                start_time=start_time_dt,
                end_time=end_time_dt,
                validation_time=validation_time,
                ocr_time=0.0,
                extraction_time=0.0,
                total_time=total_time,
                retry_count=retry_count,
                status="FAILED",
                success="FAILED",
                batch_id=batch_id
            )
            return {
                "status": "failed",
                "reason": "unknown_pipeline",
                "validation_result": validation_result
            }

        print(f"Routing raw PDF file to WQAP archive: {target_dir}")
        move_status = move_file(pdf_path, target_dir)
        if move_status:
            # Update path of PDF so Step 2 extracts from the new routed path!
            pdf_path = os.path.join(target_dir, os.path.basename(pdf_path))
        else:
            print("\nFAILED TO ROUTE PDF")
            total_time = time.time() - t_start
            end_time_dt = datetime.now()
            log_file_run(
                file_name=os.path.basename(pdf_path),
                sample_id="N/A",
                report_number="N/A",
                classification="Saved PDF" if processing_pipeline == "digital_pipeline" else "Printed PDF",
                start_time=start_time_dt,
                end_time=end_time_dt,
                validation_time=validation_time,
                ocr_time=0.0,
                extraction_time=0.0,
                total_time=total_time,
                retry_count=retry_count,
                status="FAILED",
                success="FAILED",
                batch_id=batch_id
            )
            return {
                "status": "failed",
                "reason": "move_failed",
                "validation_result": validation_result
            }

    # =====================================================
    # STAGE 2: EXTRACTION & OUTPUT GENERATION (READ-ONLY ON PDF)
    # =====================================================
    print("\n[STAGE 2] EXTRACTING DATA (READ-ONLY ON PDF)")
    processing_pipeline = validation_result["processing_pipeline"]
    clean_name = os.path.splitext(os.path.basename(pdf_path))[0]

    # Check for existing report to prevent duplicate extraction runs
    final_report_path = os.path.join("processed_data/json", clean_name, "consolidated_report.json")
    if os.path.exists(final_report_path) and not check_is_partially_extracted(os.path.basename(pdf_path)):
        print(f"\n[SKIP] Final report already compiled: {final_report_path}")
        total_time = time.time() - t_start
        end_time_dt = datetime.now()
        
        sample_id = "N/A"
        report_no = "N/A"
        try:
            with open(final_report_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                sample_id = data.get("sample_id", "N/A")
                report_no = data.get("report_no", "N/A")
        except Exception:
            pass
            
        log_file_run(
            file_name=os.path.basename(pdf_path),
            sample_id=sample_id,
            report_number=report_no,
            classification="Saved PDF" if processing_pipeline == "digital_pipeline" else "Printed PDF",
            start_time=start_time_dt,
            end_time=end_time_dt,
            validation_time=validation_time,
            ocr_time=0.0,
            extraction_time=0.0,
            total_time=total_time,
            retry_count=retry_count,
            status="SKIPPED",
            success="SKIPPED",
            batch_id=batch_id
        )
        # Verify GC files exist
        copy_to_garbage_collection(os.path.basename(pdf_path))
        return {
            "status": "success",
            "pipeline": processing_pipeline,
            "validation_result": validation_result,
            "processing_result": {"skipped": True}
        }

    t_extract_start = time.time()

    # DIGITAL PIPELINE EXTRACTION
    if processing_pipeline == "digital_pipeline":
        try:
            digital_result = process_digital_pdf(
                pdf_path,
                validation_result
            )

            # Check for empty results
            if check_if_empty_results(digital_result):
                print(f"\n[WARNING] EMPTY RESULTS DETECTED - FALSE PDF: {pdf_path}")
                # Cleanup output folder
                json_folder = os.path.join("processed_data/json", clean_name)
                if os.path.exists(json_folder):
                    shutil.rmtree(json_folder)
                    
                validation_result["is_valid_pdf"] = False
                validation_result["allowed_for_pipeline"] = False
                validation_result["document_category"] = "false_pdf_empty_results"
                validation_result["error"] = "False PDF: No values in result column"
                
                total_time = time.time() - t_start
                end_time_dt = datetime.now()
                log_file_run(
                    file_name=os.path.basename(pdf_path),
                    sample_id="N/A",
                    report_number="N/A",
                    classification="Saved PDF",
                    start_time=start_time_dt,
                    end_time=end_time_dt,
                    validation_time=validation_time,
                    ocr_time=0.0,
                    extraction_time=time.time() - t_extract_start,
                    total_time=total_time,
                    retry_count=retry_count,
                    status="FAILED",
                    success="FAILED",
                    batch_id=batch_id
                )
                
                return {
                    "status": "failed",
                    "reason": "empty_results_column",
                    "validation_result": validation_result
                }

            extraction_time = time.time() - t_extract_start
            total_time = time.time() - t_start
            end_time_dt = datetime.now()
            
            sample_id = digital_result.get("sample_id", "N/A")
            report_no = digital_result.get("report_no", "N/A")
            log_file_run(
                file_name=os.path.basename(pdf_path),
                sample_id=sample_id,
                report_number=report_no,
                classification="Saved PDF",
                start_time=start_time_dt,
                end_time=end_time_dt,
                validation_time=validation_time,
                ocr_time=0.0,
                extraction_time=extraction_time,
                total_time=total_time,
                retry_count=retry_count,
                status="COMPLETED",
                success="SUCCESS",
                batch_id=batch_id
            )
            
            # Archive intermediate extraction files
            copy_to_garbage_collection(os.path.basename(pdf_path))

            print("\n[OK] DIGITAL EXTRACTION COMPLETE")
            return {
                "status": "success",
                "pipeline": "digital_pipeline",
                "validation_result": validation_result,
                "processing_result": digital_result
            }

        except Exception as e:
            print("\nDIGITAL PIPELINE FAILED")
            print(str(e))
            traceback.print_exc()
            total_time = time.time() - t_start
            end_time_dt = datetime.now()
            log_file_run(
                file_name=os.path.basename(pdf_path),
                sample_id="N/A",
                report_number="N/A",
                classification="Saved PDF",
                start_time=start_time_dt,
                end_time=end_time_dt,
                validation_time=validation_time,
                ocr_time=0.0,
                extraction_time=time.time() - t_extract_start,
                total_time=total_time,
                retry_count=retry_count,
                status="FAILED",
                success="FAILED",
                batch_id=batch_id
            )
            return {
                "status": "failed",
                "reason": "digital_pipeline_failed",
                "error": str(e),
                "validation_result": validation_result
            }

    # SCANNED PIPELINE EXTRACTION
    elif processing_pipeline == "scanned_pipeline":
        try:
            scanned_result = process_scanned_pdf(
                pdf_path,
                validation_result
            )

            # Check for empty results
            if check_if_empty_results(scanned_result):
                print(f"\n[WARNING] EMPTY RESULTS DETECTED - FALSE PDF: {pdf_path}")
                
                # Cleanup output folders
                # folders_to_delete = [
                #     os.path.join("processed_data/json", clean_name),
                #     os.path.join("processed_data/images", clean_name),
                #     os.path.join("processed_data/preprocessed", clean_name),
                #     os.path.join("processed_data/tables", clean_name),
                #     os.path.join("outputs/preprocessed", clean_name),
                #     os.path.join("outputs/tables", clean_name)
                # ]
                # for fld in folders_to_delete:
                #     if os.path.exists(fld):
                #         shutil.rmtree(fld)
                        
                validation_result["is_valid_pdf"] = False
                validation_result["allowed_for_pipeline"] = False
                validation_result["document_category"] = "false_pdf_empty_results"
                validation_result["error"] = "False PDF: No values in result column"
                
                total_time = time.time() - t_start
                end_time_dt = datetime.now()
                log_file_run(
                    file_name=os.path.basename(pdf_path),
                    sample_id="N/A",
                    report_number="N/A",
                    classification="Printed PDF",
                    start_time=start_time_dt,
                    end_time=end_time_dt,
                    validation_time=validation_time,
                    ocr_time=get_accumulated_ocr_time(),
                    extraction_time=time.time() - t_extract_start - get_accumulated_ocr_time(),
                    total_time=total_time,
                    retry_count=retry_count,
                    status="FAILED",
                    success="FAILED",
                    batch_id=batch_id
                )
                
                return {
                    "status": "failed",
                    "reason": "empty_results_column",
                    "validation_result": validation_result
                }

            ocr_t = get_accumulated_ocr_time()
            extract_t = max(0.0, time.time() - t_extract_start - ocr_t)
            total_time = time.time() - t_start
            end_time_dt = datetime.now()
            
            sample_id = scanned_result.get("sample_id", "N/A")
            report_no = scanned_result.get("report_no", "N/A")
            log_file_run(
                file_name=os.path.basename(pdf_path),
                sample_id=sample_id,
                report_number=report_no,
                classification="Printed PDF",
                start_time=start_time_dt,
                end_time=end_time_dt,
                validation_time=validation_time,
                ocr_time=ocr_t,
                extraction_time=extract_t,
                total_time=total_time,
                retry_count=retry_count,
                status="COMPLETED",
                success="SUCCESS",
                batch_id=batch_id
            )
            
            # Archive intermediate extraction files
            copy_to_garbage_collection(os.path.basename(pdf_path))

            print("\n[OK] SCANNED EXTRACTION COMPLETE")
            return {
                "status": "success",
                "pipeline": "scanned_pipeline",
                "validation_result": validation_result,
                "processing_result": scanned_result
            }

        except Exception as e:
            print("\nSCANNED PIPELINE FAILED")
            print(str(e))
            traceback.print_exc()
            try:
                from src.validation.error_handler import error_handler
                error_handler.handle_exception(os.path.basename(pdf_path), e, stage="scanned_pipeline")
            except Exception:
                pass
            total_time = time.time() - t_start
            end_time_dt = datetime.now()
            log_file_run(
                file_name=os.path.basename(pdf_path),
                sample_id="N/A",
                report_number="N/A",
                classification="Printed PDF",
                start_time=start_time_dt,
                end_time=end_time_dt,
                validation_time=validation_time,
                ocr_time=get_accumulated_ocr_time(),
                extraction_time=max(0.0, time.time() - t_extract_start - get_accumulated_ocr_time()),
                total_time=total_time,
                retry_count=retry_count,
                status="FAILED",
                success="FAILED",
                batch_id=batch_id
            )
            return {
                "status": "failed",
                "reason": "scanned_pipeline_failed",
                "error": str(e),
                "validation_result": validation_result
            }

    else:
        print("\nUNKNOWN PROCESSING PIPELINE")
        total_time = time.time() - t_start
        end_time_dt = datetime.now()
        log_file_run(
            file_name=os.path.basename(pdf_path),
            sample_id="N/A",
            report_number="N/A",
            classification="Printed PDF",
            start_time=start_time_dt,
            end_time=end_time_dt,
            validation_time=validation_time,
            ocr_time=0.0,
            extraction_time=0.0,
            total_time=total_time,
            retry_count=retry_count,
            status="FAILED",
            success="FAILED",
            batch_id=batch_id
        )
        return {
            "status": "failed",
            "reason": "unknown_pipeline",
            "validation_result": validation_result
        }


# =========================================================
# ROUTE MULTIPLE PDFs
# =========================================================

def route_multiple_pdfs(pdf_folder, batch_id=None):
    import time
    from datetime import datetime
    
    t_start = time.time()
    batch_start_dt = datetime.now()
    
    if not batch_id:
        batch_id = batch_start_dt.strftime("IBWQAP-%d%m%YH%H%M%S")

    print("\n" + "=" * 50)
    print(f"STARTING BATCH PDF ROUTING (Batch ID: {batch_id})")
    print("=" * 50)

    # =====================================================
    # CHECK FOLDER
    # =====================================================
    if not os.path.exists(pdf_folder):
        print("\nPDF FOLDER DOES NOT EXIST")
        return []

    # =====================================================
    # LOAD PDFs
    # =====================================================
    files = os.listdir(pdf_folder)
    pdf_files = sorted([
        file for file in files
        if file.lower().endswith(".pdf")
    ])

    total_files = len(pdf_files)
    print(f"\nTOTAL PDFs: {total_files}")

    # =====================================================
    # RESULTS
    # =====================================================
    routing_results = []
    successful = 0
    failed = 0
    skipped_count = 0
    digital_count = 0
    scanned_count = 0

    # =====================================================
    # ROUTING LOOP
    # =====================================================
    for index, file_name in enumerate(pdf_files):
        pdf_path = os.path.join(
            pdf_folder,
            file_name
        )

        try:
            result = route_pdf(
                pdf_path,
                current_index=index + 1,
                total_files=total_files,
                batch_id=batch_id
            )

            routing_results.append(result)

            # Check for skipped status
            is_skipped = result.get("processing_result", {}).get("skipped", False)
            if is_skipped:
                skipped_count += 1

            # ------------------------------------------------
            # SUCCESS
            # ------------------------------------------------
            if result.get("status") == "success":
                successful += 1
                if result.get("pipeline") == "digital_pipeline":
                    digital_count += 1
                elif result.get("pipeline") == "scanned_pipeline":
                    scanned_count += 1
            # ------------------------------------------------
            # FAILED
            # ------------------------------------------------
            else:
                failed += 1

        except Exception as e:
            print("\nERROR DURING ROUTING")
            print(str(e))
            traceback.print_exc()
            failed += 1
            routing_results.append({
                "status": "failed",
                "file_name": file_name,
                "error": str(e)
            })

        # =================================================
        # MEMORY CLEANUP
        # =================================================
        gc.collect()

    # =====================================================
    # FINAL SUMMARY & PERFORMANCE LOGGING
    # =====================================================
    batch_end_dt = datetime.now()
    total_time_sec = time.time() - t_start
    avg_time = total_time_sec / total_files if total_files > 0 else 0.0

    # Log to performance tracking
    from src.database.performance_monitor import aggregate_batch_performance
    aggregate_batch_performance(batch_id=batch_id, batch_start_dt=batch_start_dt)

    print("\n" + "=" * 50)
    print("BATCH PROCESSING SUMMARY")
    print("=" * 50)
    print(f"\nTOTAL PDFs            : {total_files}")
    print(f"SUCCESSFUL EXTRACTIONS: {successful - skipped_count}")
    print(f"SKIPPED (PRE-EXISTING): {skipped_count}")
    print(f"FAILED EXTRACTIONS    : {failed}")
    print(f"\nPRINTED PDFs          : {scanned_count}")
    print(f"SAVED PDFs            : {digital_count}")
    print(f"\nTOTAL TIME            : {total_time_sec:.2f} seconds")
    print(f"AVERAGE TIME PER PDF  : {avg_time:.2f} seconds")
    print("\n" + "=" * 50)
    print("BATCH PROCESSING COMPLETE")
    print("=" * 50)

    return routing_results


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    route_multiple_pdfs(
        "data/input_pdfs"
    )
