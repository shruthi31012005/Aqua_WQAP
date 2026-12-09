# final_json_generator.py
import json
import os
import re
from datetime import datetime
from src.report_generation.process_array_excel_generator import normalize_extraction_mode


# =========================================================
# LOAD JSON
# =========================================================

def load_json(json_path):

    try:

        with open(

            json_path,

            "r",

            encoding="utf-8"
        ) as f:

            return json.load(f)

    except Exception as e:

        print("\nFAILED TO LOAD JSON")

        print(json_path)

        print(str(e))

        return {}


# =========================================================
# RECONSTRUCT JSON FROM DB
# =========================================================

def reconstruct_json_from_db(folder_path):
    metadata_json_path = os.path.join(folder_path, "report_metadata.json")
    structured_json_path = os.path.join(folder_path, "parameter_data.json")
    
    # Check if they already exist
    if os.path.exists(metadata_json_path) and os.path.exists(structured_json_path):
        return True
        
    clean_name = os.path.basename(folder_path)
    file_name_pdf = clean_name + ".pdf"
    
    # Check if database file exists
    from src.database.database_manager import DB_PATH
    if not os.path.exists(DB_PATH):
        return False
        
    from src.database.database_manager import get_db_connection
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check processing_history
        cursor.execute("""
            SELECT id, file_name, file_path, file_size_mb, sha256, pipeline 
            FROM processing_history 
            WHERE file_name = ? OR file_name LIKE ? 
            ORDER BY processed_at DESC LIMIT 1
        """, (file_name_pdf, clean_name + "%"))
        hist_row = cursor.fetchone()
        if not hist_row:
            return False
            
        processing_id = hist_row['id']
        file_name = hist_row['file_name']
        file_path = hist_row['file_path']
        file_size_mb = hist_row['file_size_mb']
        sha256 = hist_row['sha256']
        pipeline = hist_row['pipeline']
        
        # 1. Reconstruct report_metadata.json
        if not os.path.exists(metadata_json_path):
            cursor.execute("SELECT * FROM report_metadata WHERE processing_id = ?", (processing_id,))
            meta_row = cursor.fetchone()
            if meta_row:
                metadata_dict = {
                    "File Name": file_name,
                    "File Size": int(file_size_mb * 1024 * 1024) if file_size_mb else 0,
                    "Extraction Mode": "ocr" if pipeline == "scanned_pipeline" else "digital",
                    "Pages": 1, # default/fallback
                    "sample_id": meta_row['sample_id'],
                    "received_date": meta_row['received_date'],
                    "received_time": meta_row['received_time'],
                    "report_no": meta_row['report_no'],
                    "collection_date": meta_row['collection_date'],
                    "collection_time": meta_row['collection_time'],
                    "chem_lab_temp": meta_row['chem_lab_temp'],
                    "bio_lab_temp": meta_row['bio_lab_temp'],
                    "test_package_code": meta_row['test_package_code']
                }
                os.makedirs(os.path.dirname(metadata_json_path), exist_ok=True)
                with open(metadata_json_path, "w", encoding="utf-8") as f_meta:
                    json.dump(metadata_dict, f_meta, indent=4, ensure_ascii=False)
                print(f"[RECONSTRUCT] Reconstructed metadata JSON at {metadata_json_path}")
                
        # 2. Reconstruct parameter_data.json
        if not os.path.exists(structured_json_path):
            cursor.execute("SELECT * FROM extracted_parameters WHERE processing_id = ?", (processing_id,))
            param_rows = cursor.fetchall()
            
            physical_parameters = {}
            chemical_parameters = {}
            for p_row in param_rows:
                param_name = p_row['parameter_name']
                param_type = p_row['parameter_type']
                param_data = {
                    "value": p_row['value'],
                    "unit": p_row['unit'],
                    "acceptable_limit": p_row['acceptable_limit'],
                    "permissible_limit": p_row['permissible_limit'],
                    "confidence": 1.0
                }
                if param_type == 'physical':
                    physical_parameters[param_name] = param_data
                else:
                    chemical_parameters[param_name] = param_data
                    
            structured_dict = {
                "extraction_summary": {
                    "total_rows": len(physical_parameters) + len(chemical_parameters),
                    "physical_count": len(physical_parameters),
                    "chemical_count": len(chemical_parameters),
                    "skipped_rows": 0
                },
                "physical_parameters": physical_parameters,
                "chemical_parameters": chemical_parameters
            }
            os.makedirs(os.path.dirname(structured_json_path), exist_ok=True)
            with open(structured_json_path, "w", encoding="utf-8") as f_struct:
                json.dump(structured_dict, f_struct, indent=4, ensure_ascii=False)
            print(f"[RECONSTRUCT] Reconstructed parameter data JSON at {structured_json_path}")
            
            # Send notification as requested
            try:
                from src.validation.notification_manager import notification_manager
                notification_manager.log_notification(
                    notify_type="WARNING",
                    title="JSON File Reconstructed",
                    message=f"JSON file for '{clean_name}' was not found. Reconstructed parameter_data.json from SQLite database.",
                    cause="JSON file deleted or missing from disk.",
                    action="Generated JSON file from DB"
                )
            except Exception as e_notify:
                print(f"[ERROR] Failed to send notification: {e_notify}")
                
        return True
    except Exception as ex:
        print(f"[RECONSTRUCT ERROR] Failed to reconstruct JSON from DB: {ex}")
        return False
    finally:
        if conn:
            conn.close()


def format_temperature_value(temp_value):
    if isinstance(temp_value, dict):
        try:
            return ",".join(
                [
                    f"{label}:{value}"
                    for label, value in sorted(
                        temp_value.items(),
                        key=lambda item: int(re.search(r'\d+', item[0]).group())
                        if re.search(r'\d+', item[0])
                        else item[0]
                    )
                ]
            )
        except Exception:
            return ",".join([f"{label}:{value}" for label, value in temp_value.items()])
    return temp_value or ""


# =========================================================
# GENERATE FINAL REPORT
# =========================================================

def generate_final_report(

    folder_path,
    validation_result=None
):

    print("\n" + "=" * 60)

    print("GENERATING FINAL REPORT")

    print("=" * 60)

    # Reconstruct JSON from DB if missing/deleted
    reconstruct_json_from_db(folder_path)

    # =====================================================
    # SAFE VALIDATION RESULT
    # =====================================================

    if validation_result is None:

        validation_result = {}

    complete_metadata = validation_result.get(
        "complete_metadata",
        {}
    )

    pdf_information = complete_metadata.get(
        "pdf_information",
        {}
    )

    # =====================================================
    # JSON PATHS
    # =====================================================

    metadata_json_path = os.path.join(

        folder_path,

        "report_metadata.json"
    )

    structured_json_path = os.path.join(

        folder_path,

        "parameter_data.json"
    )

    output_path = os.path.join(

        folder_path,

        "consolidated_report.json"
    )

    # =====================================================
    # LOAD METADATA
    # =====================================================

    metadata = load_json(
        metadata_json_path
    )

    # =====================================================
    # LOAD STRUCTURED PARAMETERS
    # =====================================================

    structured_data = load_json(
        structured_json_path
    )

    # =====================================================
    # EXTRACTION SUMMARY
    # =====================================================

    extraction_summary = (

        structured_data.get(

            "extraction_summary",

            {}
        )
    )

    # =====================================================
    # PARAMETERS
    # =====================================================

    physical_parameters = (

        structured_data.get(

            "physical_parameters",

            {}
        )
    )

    chemical_parameters = (

        structured_data.get(

            "chemical_parameters",

            {}
        )
    )

    # =====================================================
    # REPORT GENERATION TIME
    # =====================================================

    report_generated_at = datetime.now().strftime(

        "%d-%m-%Y %I:%M:%S %p"
    )

    # =====================================================
    # PARTIAL UPDATE & PARAMETER COMPARISON DETECTION
    # =====================================================
    sample_id = metadata.get("sample_id")
    report_no = metadata.get("report_no")
    
    from src.database.database_manager import check_existing_report, insert_duplicate_file, get_original_batch_id
    existing_params = check_existing_report(sample_id, report_no)
    
    if existing_params:
        new_phys = {}
        new_chem = {}
        new_params_count = 0
        
        # Compare physical parameters
        for p_name, p_details in physical_parameters.items():
            prev_val = existing_params.get(p_name)
            curr_val = p_details.get("value") if isinstance(p_details, dict) else p_details
            if prev_val is not None and str(prev_val).strip() == str(curr_val).strip():
                pass
            else:
                new_phys[p_name] = p_details
                new_params_count += 1
                
        # Compare chemical parameters
        for c_name, c_details in chemical_parameters.items():
            prev_val = existing_params.get(c_name)
            curr_val = c_details.get("value") if isinstance(c_details, dict) else c_details
            if prev_val is not None and str(prev_val).strip() == str(curr_val).strip():
                pass
            else:
                new_chem[c_name] = c_details
                new_params_count += 1
                
        # Keep physical_parameters and chemical_parameters fully populated for full report completeness.
        # Do not prune them.
        
        print(f"\nExisting report detected. {new_params_count} new/modified parameters detected.")
        
        # Automatically move updated report to data/duplicate_pdfs/partial_updates
        pdf_path = validation_result.get("file_path") or metadata.get("file_path") or metadata.get("File Path")
        if pdf_path and os.path.exists(pdf_path):
            partial_dir = os.path.join("data", "duplicate_pdfs", "partial_updates")
            os.makedirs(partial_dir, exist_ok=True)
            
            from src.validation.file_validator import move_file as move_pdf_file
            move_pdf_file(pdf_path, partial_dir)
            
            moved_path = os.path.join(partial_dir, os.path.basename(pdf_path))
            if not os.path.exists(moved_path):
                # Search if there is a collision-renamed version in partial_dir
                base_name = os.path.basename(pdf_path)
                name, ext = os.path.splitext(base_name)
                for f in os.listdir(partial_dir):
                    if f.startswith(name) and f.endswith(ext):
                        moved_path = os.path.join(partial_dir, f)
                        
            # Store duplicate event in database
            file_hash = validation_result.get("sha256") or metadata.get("sha256") or metadata.get("SHA256")
            original_batch_id = get_original_batch_id(os.path.basename(pdf_path))
            insert_duplicate_file(
                file_name=os.path.basename(pdf_path),
                file_hash=file_hash or "",
                original_batch_id=original_batch_id,
                original_file_name=os.path.basename(pdf_path),
                duplicate_reason=f"Partial Update: {new_params_count} new parameters added.",
                duplicate_path=moved_path
            )
            
            # Trigger warning notification and alert popup
            try:
                from src.validation.notification_manager import notification_manager
                if new_params_count == 0:
                    notification_manager.log_notification(
                        notify_type="WARNING",
                        title="⚠ Duplicate File Detected",
                        message=f"The uploaded file {os.path.basename(pdf_path)} has already been processed.",
                        cause=f"Metadata match (Sample ID: {sample_id}, Report No: {report_no}) with 0 new parameters.",
                        action="Moved to Duplicate Folder data/duplicate_pdfs/partial_updates/",
                        show_popup=True
                    )
                    notification_manager.log_notification(
                        notify_type="SUCCESS",
                        title="✓ Duplicate File Moved",
                        message=f"Successfully moved duplicate {os.path.basename(pdf_path)} to duplicate storage folder."
                    )
                else:
                    notification_manager.log_notification(
                        notify_type="WARNING",
                        title="⚠ Partial Update Detected",
                        message=f"The uploaded file {os.path.basename(pdf_path)} contains {new_params_count} new parameter(s).",
                        cause=f"Metadata match (Sample ID: {sample_id}, Report No: {report_no}) with {new_params_count} additional/modified parameters.",
                        action=f"Extracted {new_params_count} new parameters and moved file to data/duplicate_pdfs/partial_updates/",
                        show_popup=True
                    )
                    notification_manager.log_notification(
                        notify_type="SUCCESS",
                        title="✓ Partial Update File Moved",
                        message=f"Successfully moved partial update {os.path.basename(pdf_path)} to duplicate storage folder."
                    )
            except Exception as ne:
                print(f"Error logging duplicate/partial update notification: {ne}")

    # =====================================================
    # FINAL REPORT
    # =====================================================

    final_report = {

        # -------------------------------------------------
        # REPORT INFO
        # -------------------------------------------------

        "report_generated_at":

            report_generated_at,

        "report_version":

            "2.0",

        # -------------------------------------------------
        # FILE INFO
        # -------------------------------------------------

        "file_name":

            validation_result.get(

                "file_name",

                metadata.get("file_name") or metadata.get("File Name")
            ),

        "pdf_name":

            validation_result.get(

                "file_name",

                metadata.get("file_name") or metadata.get("File Name")
            ),

        "file_path":

            validation_result.get(
                "file_path",
                metadata.get("file_path") or metadata.get("File Path")
            ),

        "file_size":

            metadata.get("file_size") or metadata.get("File Size"),

        "file_type":

            metadata.get("file_type") or metadata.get("File Type"),

        "num_pages":

            metadata.get(

                "num_pages",

                metadata.get("Pages") or pdf_information.get("page_count")
            ),

        # -------------------------------------------------
        # PDF CLASSIFICATION
        # -------------------------------------------------

        "document_category":

            validation_result.get(
                "document_category"
            ),

        "pdf_type":

            validation_result.get(
                "pdf_type"
            ),

        "pdf_origin":

            validation_result.get(
                "pdf_origin"
            ),

        "extraction_mode":
            normalize_extraction_mode(
                validation_result.get(
                    "extraction_mode"
                ) or metadata.get("extraction_mode") or metadata.get("Extraction Mode")
            ),

        # -------------------------------------------------
        # PDF PROPERTIES
        # -------------------------------------------------

        "title":

            metadata.get("title"),

        "author":

            metadata.get("author"),

        "subject":

            metadata.get("subject"),

        "keywords":

            metadata.get("keywords"),

        "creator":

            metadata.get("creator"),

        "producer":

            metadata.get("producer"),

        "creation_date":

            metadata.get("creation_date"),

        "modified_date":

            metadata.get("modified_date"),

        "pdf_version":

            metadata.get("pdf_version"),

        "is_encrypted":

            metadata.get("is_encrypted"),

        "needs_password":

            metadata.get("needs_password"),

        # -------------------------------------------------
        # FILE SIZE IN KB (converted from bytes for Excel)
        # -------------------------------------------------
        
        "pdf_size":
            round(
                float(
                    metadata.get("file_size")
                    if metadata.get("file_size") is not None
                    else metadata.get("File Size")
                ) / 1024,
                2
            ) if (
                metadata.get("file_size") is not None
                or metadata.get("File Size") is not None
            ) else 0.0,

        # -------------------------------------------------
        # REPORT METADATA
        # -------------------------------------------------

        "sample_id":

            metadata.get("sample_id"),

        "report_no":

            metadata.get("report_no"),

        "received_date":

            metadata.get(
                "received_date"
            ),

        "received_time":

            metadata.get(
                "received_time"
            ),

        "collection_date":

            metadata.get(
                "collection_date"
            ),

        "collection_time":

            metadata.get(
                "collection_time"
            ),

        "chem_lab_temp":

            format_temperature_value(
                metadata.get("chem_lab_temp")
            ),

        "bio_lab_temp":

            format_temperature_value(
                metadata.get("bio_lab_temp")
            ),

        "test_package_code":

            metadata.get(
                "test_package_code"
            ),

        # -------------------------------------------------
        # EXTRACTION SUMMARY
        # -------------------------------------------------

        "extraction_summary":

            extraction_summary,

        # -------------------------------------------------
        # PARAMETER COUNTS
        # -------------------------------------------------

        "total_physical_parameters":

            len(physical_parameters),

        "total_chemical_parameters":

            len(chemical_parameters),

        "total_parameters":

            (
                len(physical_parameters)
                +
                len(chemical_parameters)
            ),

        # -------------------------------------------------
        # PARAMETERS
        # -------------------------------------------------

        "physical_parameters":

            physical_parameters,

        "chemical_parameters":

            chemical_parameters
    }

    # =====================================================
    # CREATE OUTPUT DIRECTORY
    # =====================================================

    os.makedirs(

        folder_path,

        exist_ok=True
    )

    # =====================================================
    # SAVE FINAL REPORT
    # =====================================================

    with open(

        output_path,

        "w",

        encoding="utf-8"
    ) as f:

        json.dump(

            final_report,

            f,

            indent=4,

            ensure_ascii=False
        )

    print("\nFINAL REPORT SAVED")

    print(output_path)

    return final_report


# =========================================================
# PROCESS ALL REPORTS
# =========================================================

def process_all_reports(

    json_root_folder
):

    folders = [

        folder

        for folder in os.listdir(
            json_root_folder
        )

        if os.path.isdir(

            os.path.join(
                json_root_folder,
                folder
            )
        )
    ]

    # =====================================================
    # FOLDER LOOP
    # =====================================================

    for folder in folders:

        folder_path = os.path.join(

            json_root_folder,

            folder
        )

        print("\nPROCESSING REPORT:")

        print(folder)

        generate_final_report(
            folder_path
        )


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    process_all_reports(

        "processed_data/json"
    )





