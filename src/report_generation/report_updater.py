# src/output_generation/report_updater.py
import os
import json
import time
from datetime import datetime
from src.export.excel_report_generator import generate_excel_from_jsons
from src.report_generation.process_array_excel_generator import (
    generate_process_array_excel,
    normalize_processing_pipeline,
    normalize_extraction_mode
)

def set_validation_report_generated(success):
    status_file = "processed_data/json/validation_report_status.json"
    os.makedirs(os.path.dirname(status_file), exist_ok=True)
    try:
        with open(status_file, "w", encoding="utf-8") as f:
            json.dump({"generated": success}, f)
    except Exception as e:
        print(f"Error writing validation status: {e}")

def get_validation_report_generated():
    status_file = "processed_data/json/validation_report_status.json"
    if not os.path.exists(status_file):
        return False
    try:
        with open(status_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("generated", False)
    except Exception:
        return False


def get_master_pdf_metadata_path(config_manager=None):
    if config_manager is None:
        from src.config.config_manager import ConfigManager
        config_manager = ConfigManager()
    return config_manager.get_val(
        "paths",
        "process_array_path",
        "reports/pdf_metadata/ProcessedFileMetadata_Master.xlsx"
    )


def get_validation_metadata_report_path(batch_id):
    return os.path.join(
        "reports",
        "pdf_metadata",
        "validation_metadata",
        f"verified_pdf_metadata_{batch_id}.xlsx"
    )


def get_processed_file_metadata_report_path(batch_id):
    return os.path.join(
        "reports",
        "pdf_metadata",
        "processed_file_metadata",
        f"processed_file_metadata_{batch_id}.xlsx"
    )


def log_msg(text):
    print(text)
    try:
        from src.database.database_manager import log_application_message
        log_application_message(text, "INFO")
    except Exception:
        pass

def update_outputs_and_reports(file_name, validation, **kwargs):
    """
    Builds the process record, updates process_array.json, and generates Excel sheets.
    This tracking and audit record has absolutely no relationship with performance Batch IDs.
    """
    batch_id = kwargs.get("batch_id")
    if not batch_id:
        batch_id = validation.get("batch_id") or datetime.now().strftime("IBWQAP-%d%m%YH%H%M%S")
    try:
        # Determine duplicate status from DB
        file_hash = validation.get("sha256")
        is_duplicate = False
        if file_hash:
            try:
                from src.database.database_manager import check_duplicate_by_hash
                dup_record = check_duplicate_by_hash(file_hash)
                if dup_record:
                    is_duplicate = True
            except Exception:
                pass

        # Load existing process array
        process_array_json = "processed_data/json/process_array.json"
        process_array = []
        if os.path.exists(process_array_json):
            try:
                with open(process_array_json, "r", encoding="utf-8") as f:
                    process_array = json.load(f)
            except Exception:
                process_array = []

        # Find if there is an existing record to preserve its original upload time
        existing_rec = next((r for r in process_array if r.get("file_name") == file_name), None)
        upload_time = existing_rec.get("upload_time") if existing_rec else datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")
        created_time = datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")

        # Overwrite with actual performance batch ID if it exists in the database
        try:
            from src.database.database_manager import get_original_batch_id
            perf_batch_id = get_original_batch_id(file_name)
            if perf_batch_id and perf_batch_id != "BATCH_UNKNOWN":
                batch_id = perf_batch_id
        except Exception:
            pass

        # Create record
        process_record = {
            "file_name": validation.get("file_name", file_name),
            "file_path": validation.get("file_path", ""),
            "file_size_mb": validation.get("file_size_mb", 0),
            "sha256": validation.get("sha256", ""),
            "is_valid_pdf": validation.get("is_valid_pdf", False),
            "allowed_for_pipeline": validation.get("allowed_for_pipeline", False),
            "error": validation.get("error", validation.get("error_msg", None)),
            "document_category": validation.get("document_category", "unknown"),
            "pdf_type": validation.get("pdf_type", "unknown"),
            "pdf_origin": validation.get("pdf_origin", "unknown"),
            "processing_pipeline": normalize_processing_pipeline(validation.get("processing_pipeline", "")),
            "extraction_mode": normalize_extraction_mode(validation.get("extraction_mode", "")),
            "requires_ocr": validation.get("requires_ocr", False),
            "supports_direct_extraction": validation.get("supports_direct_extraction", False),
            "digital_score": validation.get("digital_score", 0),
            "scanned_score": validation.get("scanned_score", 0),
            "total_images": validation.get("total_images", 0),
            "total_fonts": validation.get("total_fonts", 0),
            "contains_vector_text": validation.get("contains_vector_text", False),
            "text_length": validation.get("validation_summary", {}).get("text_length", 0),
            "image_count": validation.get("validation_summary", {}).get("image_count", 0),
            "font_count": validation.get("validation_summary", {}).get("font_count", 0),
            "vector_text_detected": validation.get("validation_summary", {}).get("vector_text_detected", False),
            "complete_metadata": validation.get("complete_metadata", {}),
            "is_duplicate": is_duplicate,
            "upload_time": upload_time,
            "created_time": created_time,
            "batch_id": batch_id
        }

        # Overwrite only if the exact same file name AND content hash are already logged (retry safety)
        # Otherwise, keep previous records to preserve audit trail history.
        process_array = [rec for rec in process_array if not (rec.get("file_name") == file_name and rec.get("sha256") == file_hash)]
        process_array.append(process_record)

        os.makedirs(os.path.dirname(process_array_json), exist_ok=True)
        with open(process_array_json, "w", encoding="utf-8") as f:
            json.dump(process_array, f, indent=4, ensure_ascii=False)
            
        log_msg("process_array.json updated")

        # Regenerate standard excels
        from src.validation.notification_manager import notification_manager
        
        regenerate_master = kwargs.get("regenerate_master", True)
        if regenerate_master:
            log_msg("Regenerating Master Excel report...")
            standard_dir = "reports/master_reports"
            os.makedirs(standard_dir, exist_ok=True)
            master_report_path = os.path.join(standard_dir, "MasterWaterQualityReport.xlsx")
            
            try:
                generate_excel_from_jsons(
                    json_folder="processed_data/json",
                    output_excel=master_report_path
                )
                # Run Analytics
                try:
                    from src.analytics.analytics_engine import run_analytics
                    run_analytics(excel_path=master_report_path)
                except Exception as ae:
                    log_msg(f"[WARNING] Analytics pipeline run failed: {ae}")
                notification_manager.log_notification(
                    notify_type="SUCCESS",
                    title="✓ Master Report Generated",
                    message=f"Master Water Parameter Report consolidated and written successfully."
                )
            except PermissionError as pe:
                notification_manager.log_notification(
                    notify_type="ERROR",
                    title="✗ Master Report Generation Failed",
                    message=f"Cannot overwrite {master_report_path}.",
                    cause="The report file is currently open in Microsoft Excel.",
                    action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                    show_popup=True
                )
            except Exception as e:
                notification_manager.log_notification(
                    notify_type="ERROR",
                    title="✗ Master Report Generation Failed",
                    message=f"Failed to write MasterWaterQualityReport.xlsx: {e}",
                    cause="System file-system or openpyxl generation error.",
                    action="Verify WQAP application log folder.",
                    show_popup=True
                )
        
        log_msg("Regenerating process array Excel reports...")
        try:
            from src.config.config_manager import ConfigManager
            config_manager = ConfigManager()
        except Exception:
            config_manager = None

        master_path = get_master_pdf_metadata_path(config_manager)
        batch_report_path = get_validation_metadata_report_path(batch_id)

        os.makedirs(os.path.dirname(master_path), exist_ok=True)
        os.makedirs(os.path.dirname(batch_report_path), exist_ok=True)

        try:
            generate_process_array_excel(
                process_array_json=process_array_json,
                output_excel_path=batch_report_path,
                batch_id=batch_id,
                master_output_path=master_path
            )
            notification_manager.log_notification(
                notify_type="SUCCESS",
                title="✓ Validation Metadata Report Generated",
                message="WQAP Validation metadata report successfully updated."
            )
            set_validation_report_generated(True)
        except PermissionError as pe:
            set_validation_report_generated(False)
            notification_manager.log_notification(
                notify_type="ERROR",
                title="✗ Validation Metadata Report Generation Failed",
                message=f"Cannot overwrite {batch_report_path} or {master_path}.",
                cause="The report file is currently open in Microsoft Excel.",
                action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                show_popup=True
            )
        except Exception as e:
            set_validation_report_generated(False)
            notification_manager.log_notification(
                notify_type="ERROR",
                title="✗ Validation Metadata Report Generation Failed",
                message=f"Failed to write validation metadata report Excel: {e}",
                cause="System file-system or openpyxl generation error.",
                action="Verify WQAP application log folder.",
                show_popup=True
            )
            
        log_msg("Excel reports updated successfully")
        
    except Exception as e:
        log_msg(f"Failed to update master process reports: {e}")


def is_file_locked(filepath):
    if not os.path.exists(filepath):
        return False
    try:
        with open(filepath, 'r+'):
            pass
        return False
    except PermissionError:
        return True
    except Exception:
        return False

def update_batch_outputs_and_reports(batch_items):
    """
    Sequentially processes a list of queue items, updates process_array.json,
    and generates Consolidated Excel reports after verifying database transaction commits.
    """
    try:
        from src.validation.notification_manager import notification_manager
        from src.database.database_manager import get_db_connection
        from src.config.config_manager import ConfigManager
        
        config_manager = ConfigManager()
        process_array_path = get_master_pdf_metadata_path(config_manager)
        master_report_path = config_manager.get_val("paths", "excel_report_path", "reports/master_reports/MasterWaterQualityReport.xlsx")
        
        log_msg(f"[BATCH REPORT] Verifying database commits for {len(batch_items)} items...")
        
        # 1. Verify database commits (Expected vs Actual records)
        expected_names = [item["name"] for item in batch_items if item["status"] in ["COMPLETED", "FAILED", "SKIPPED"]]
        if not expected_names:
            log_msg("[BATCH REPORT] No completed PDFs in batch to report.")
            return
            
        committed_ok = False
        db_records = {}
        for attempt in range(5):
            conn = get_db_connection()
            cursor = conn.cursor()
            placeholders = ",".join("?" for _ in expected_names)
            cursor.execute(f"SELECT file_name, status FROM processing_history WHERE file_name IN ({placeholders}) ORDER BY processed_at DESC", expected_names)
            rows = cursor.fetchall()
            conn.close()
            
            # Map name -> status (only take the latest status for each filename)
            db_records = {}
            for row in rows:
                if row[0] not in db_records:
                    db_records[row[0]] = row[1]
                    
            # Check if all expected files have a db record
            if len(db_records) >= len(expected_names):
                committed_ok = True
                log_msg(f"[BATCH REPORT] Database sync successful on attempt {attempt + 1}.")
                break
                
            log_msg(f"[BATCH REPORT] Sync pending (Expected: {len(expected_names)}, Committed: {len(db_records)}). Retrying in 100ms...")
            time.sleep(0.1)
            
        if not committed_ok:
            log_msg(f"[WARNING] Database transaction sync incomplete. Proceeding with report generation. Expected: {len(expected_names)}, committed: {len(db_records)}")

        # 2. Update process_array.json
        process_array_json = "processed_data/json/process_array.json"
        process_array = []
        if os.path.exists(process_array_json):
            try:
                with open(process_array_json, "r", encoding="utf-8") as f:
                    process_array = json.load(f)
            except Exception:
                process_array = []

        log_msg(f"[BATCH REPORT] Updating process_array.json with {len(batch_items)} records...")
        
        for item in batch_items:
            # Skip if file was not run at all (status still QUEUED/PROCESSING/RETRYING)
            if item["status"] not in ["COMPLETED", "FAILED", "SKIPPED"]:
                continue
                
            validation = item.get("validation_result", {})
            file_name = item["name"]
            file_hash = validation.get("sha256", "")
            
            # Determine duplicate status
            is_duplicate = False
            if file_hash:
                try:
                    from src.database.database_manager import check_duplicate_by_hash
                    dup_record = check_duplicate_by_hash(file_hash)
                    if dup_record:
                        is_duplicate = True
                except Exception:
                    pass

            # Find if there is an existing record to preserve upload time
            existing_rec = next((r for r in process_array if r.get("file_name") == file_name), None)
            upload_time = existing_rec.get("upload_time") if existing_rec else datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")
            created_time = datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")

            # Overwrite with actual performance batch ID if it exists in the database
            item_batch_id = item.get("batch_id", "")
            try:
                from src.database.database_manager import get_original_batch_id
                perf_batch_id = get_original_batch_id(file_name)
                if perf_batch_id and perf_batch_id != "BATCH_UNKNOWN":
                    item_batch_id = perf_batch_id
            except Exception:
                pass

            process_record = {
                "file_name": validation.get("file_name", file_name),
                "file_path": validation.get("file_path", item["path"]),
                "file_size_mb": validation.get("file_size_mb", 0),
                "sha256": file_hash,
                "is_valid_pdf": validation.get("is_valid_pdf", item["status"] != "FAILED"),
                "allowed_for_pipeline": validation.get("allowed_for_pipeline", item["status"] != "FAILED"),
                "error": validation.get("error", item.get("error_msg", None)),
                "document_category": validation.get("document_category", "unknown"),
                "pdf_type": validation.get("pdf_type", "unknown"),
                "pdf_origin": validation.get("pdf_origin", "unknown"),
                "processing_pipeline": normalize_processing_pipeline(item.get("pipeline", "")),
                "extraction_mode": normalize_extraction_mode(validation.get("extraction_mode", "")),
                "requires_ocr": validation.get("requires_ocr", False),
                "supports_direct_extraction": validation.get("supports_direct_extraction", False),
                "digital_score": validation.get("digital_score", 0),
                "scanned_score": validation.get("scanned_score", 0),
                "total_images": validation.get("total_images", 0),
                "total_fonts": validation.get("total_fonts", 0),
                "contains_vector_text": validation.get("contains_vector_text", False),
                "text_length": validation.get("validation_summary", {}).get("text_length", 0),
                "image_count": validation.get("validation_summary", {}).get("image_count", 0),
                "font_count": validation.get("validation_summary", {}).get("font_count", 0),
                "vector_text_detected": validation.get("validation_summary", {}).get("vector_text_detected", False),
                "complete_metadata": validation.get("complete_metadata", {}),
                "is_duplicate": is_duplicate,
                "upload_time": upload_time,
                "created_time": created_time,
                "batch_id": item_batch_id
            }

            # Overwrite only if the exact same file name AND content hash are already logged
            process_array = [rec for rec in process_array if not (rec.get("file_name") == file_name and rec.get("sha256") == file_hash)]
            process_array.append(process_record)

        # Write to JSON
        os.makedirs(os.path.dirname(process_array_json), exist_ok=True)
        with open(process_array_json, "w", encoding="utf-8") as f:
            json.dump(process_array, f, indent=4, ensure_ascii=False)
            
        # Verify JSON write
        try:
            with open(process_array_json, "r", encoding="utf-8") as f:
                json_check = json.load(f)
            log_msg(f"[BATCH REPORT] JSON integrity check passed. process_array.json contains {len(json_check)} records.")
        except Exception as je:
            log_msg(f"[ERROR] JSON validation failed after write: {je}")

        # Resolve batch_id to pass to process array excel generator
        batch_id = None
        for item in batch_items:
            if item.get("status") in ["COMPLETED", "FAILED", "SKIPPED"]:
                try:
                    from src.database.database_manager import get_original_batch_id
                    perf_id = get_original_batch_id(item["name"])
                    if perf_id and perf_id != "BATCH_UNKNOWN":
                        batch_id = perf_id
                        break
                except Exception:
                    pass
                if item.get("batch_id"):
                    batch_id = item["batch_id"]
                    break
        
        # If batch_id still unresolved, generate a default one
        if not batch_id:
            batch_id = datetime.now().strftime("IBWQAP-%d%m%YH%H%M%S")

        # 3. Check File Locking & Write Excel sheets sequentially
        master_locked = is_file_locked(master_report_path)
        
        if master_locked:
            notification_manager.log_notification(
                notify_type="ERROR",
                title="✗ Master Report Locked",
                message=f"Cannot update {os.path.basename(master_report_path)} because it is locked by another process (e.g. open in Microsoft Excel).",
                cause="The report file is currently open in Microsoft Excel.",
                action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                show_popup=True
            )
        else:
            log_msg("[BATCH REPORT] Regenerating Master Excel report...")
            try:
                os.makedirs(os.path.dirname(master_report_path), exist_ok=True)
                generate_excel_from_jsons(
                    json_folder="processed_data/json",
                    output_excel=master_report_path
                )
                # Run Analytics
                try:
                    from src.analytics.analytics_engine import run_analytics
                    run_analytics(excel_path=master_report_path)
                except Exception as ae:
                    log_msg(f"[WARNING] Analytics pipeline run failed: {ae}")
                notification_manager.log_notification(
                    notify_type="SUCCESS",
                    title="✓ Master Report Generated",
                    message="Consolidated Master Water Parameter Report updated successfully."
                )
            except Exception as e:
                if isinstance(e, PermissionError):
                    notification_manager.log_notification(
                        notify_type="ERROR",
                        title="✗ Master Report Generation Failed",
                        message=f"Cannot overwrite {master_report_path}.",
                        cause="The report PDF is currently open in Microsoft Excel.",
                        action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                        show_popup=True
                    )
                else:
                    notification_manager.log_notification(
                        notify_type="ERROR",
                        title="✗ Master Report Generation Failed",
                        message=f"Failed to generate MasterWaterQualityReport.xlsx: {e}",
                        cause="System file-system or openpyxl generation error.",
                        action="Verify laboratory logs and verify Excel path configuration.",
                        show_popup=True
                    )

        # 4. Check File Locking & Write Process Array Excel reports
        if is_file_locked(process_array_path):
            set_validation_report_generated(False)
            notification_manager.log_notification(
                notify_type="ERROR",
                title="✗ Metadata Report Locked",
                message=f"Cannot update {os.path.basename(process_array_path)} because it is locked by another process (e.g. open in Microsoft Excel).",
                cause="The report file is currently open in Microsoft Excel.",
                action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                show_popup=True
            )
        else:
            log_msg("[BATCH REPORT] Regenerating process array Excel reports...")
            try:
                batch_report_path = get_processed_file_metadata_report_path(batch_id)
                os.makedirs(os.path.dirname(process_array_path), exist_ok=True)
                os.makedirs(os.path.dirname(batch_report_path), exist_ok=True)
                generate_process_array_excel(
                    process_array_json=process_array_json,
                    output_excel_path=batch_report_path,
                    batch_id=batch_id,
                    master_output_path=process_array_path
                )
                notification_manager.log_notification(
                    notify_type="SUCCESS",
                    title="✓ Processed File Metadata Report Generated",
                    message="Processed file metadata report successfully updated."
                )
                set_validation_report_generated(True)
            except Exception as e:
                set_validation_report_generated(False)
                if isinstance(e, PermissionError):
                    notification_manager.log_notification(
                        notify_type="ERROR",
                        title="✗ Processed File Metadata Report Generation Failed",
                        message=f"Cannot overwrite {process_array_path} or {batch_report_path}.",
                        cause="The report file is currently open in Microsoft Excel.",
                        action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                        show_popup=True
                    )
                else:
                    notification_manager.log_notification(
                        notify_type="ERROR",
                        title="✗ Processed File Metadata Report Generation Failed",
                        message=f"Failed to write processed file metadata report Excel: {e}",
                        cause="System file-system or openpyxl generation error.",
                        action="Verify WQAP application log folder.",
                        show_popup=True
                    )
    except Exception as ex:
        log_msg(f"[ERROR] Batch report coordinator failed: {ex}")

def regenerate_reports_from_json(target="all", ui_callback=None):
    """
    Regenerates Excel sheets using existing JSON files without running pipeline/OCR.
    This report regeneration is a reporting operation only and never starts performance sessions.
    """
    from src.validation.notification_manager import notification_manager
    
    def log_to_ui(msg):
        log_msg(msg)
        if ui_callback:
            try:
                ui_callback(msg)
            except Exception:
                pass

    log_to_ui("[INFO] Excel regeneration requested")
    
    # 1. Log Recovery Started
    try:
        notification_manager.log_notification(
            notify_type="REPORT_GENERATION",
            title="🔄 Report Recovery Started",
            message=f"Excel report recovery successfully started for target: {target.upper()}."
        )
        # Log to SQLite application logs
        from src.database.database_manager import log_application_message, insert_audit_log
        from src.database.performance_monitor import get_device_id
        log_application_message(f"Report Recovery started for target {target}", "INFO")
        
        # Log to audit log
        insert_audit_log(
            device_id=get_device_id(),
            user_id="LAB-TECH-01",
            batch_id="RECOVERY",
            processing_time=0.0,
            ocr_engine="None",
            file_counts=0,
            failures=0,
            memory_usage=0.0,
            cpu_usage=0.0,
            pipeline_used="Recovery",
            validation_results="Started",
            retry_counts=0,
            processing_status="RECOVERY_STARTED"
        )
    except Exception as e:
        print(f"Failed to log recovery start: {e}")
    
    # Check if JSON files exist
    json_dir = "processed_data/json"
    if not os.path.exists(json_dir):
        log_to_ui("[ERROR] Cannot regenerate reports. No extracted JSON data found.")
        notification_manager.log_notification(
            notify_type="ERROR",
            title="✗ Report Recovery Failed",
            message="No extracted JSON data directories found in processed_data/json.",
            cause="Extraction pipeline has not been executed yet.",
            action="Upload reports and run extraction first.",
            show_popup=True
        )
        return False
        
    folders = [d for d in os.listdir(json_dir) if os.path.isdir(os.path.join(json_dir, d))]
    has_json = any(os.path.exists(os.path.join(json_dir, f, "consolidated_report.json")) for f in folders)
    
    if not has_json:
        log_to_ui("[ERROR] Cannot regenerate reports. No extracted JSON data found.")
        notification_manager.log_notification(
            notify_type="ERROR",
            title="✗ Report Recovery Failed",
            message="No consolidated_report.json files found in processed_data/json folders.",
            cause="Extraction pipeline has not successfully completed for any file.",
            action="Upload reports and run extraction first.",
            show_popup=True
        )
        return False
        
    log_to_ui("[INFO] Loading existing JSON outputs")
    
    from src.config.config_manager import ConfigManager
    config_manager = ConfigManager()
    process_array_path = get_master_pdf_metadata_path(config_manager)
    master_report_path = config_manager.get_val("paths", "excel_report_path", "reports/master_reports/MasterWaterQualityReport.xlsx")
    
    recovery_failed = False
    
    # Rebuild Consolidated Master Water Parameter Report.xlsx
    if target in ["master", "all"]:
        if is_file_locked(master_report_path):
            log_to_ui(f"[ERROR] Cannot overwrite {master_report_path} because it is open in Excel.")
            notification_manager.log_notification(
                notify_type="ERROR",
                title="✗ Report Recovery Failed",
                message=f"Cannot overwrite {os.path.basename(master_report_path)} because it is locked.",
                cause="The report PDF is currently open in Microsoft Excel.",
                action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                show_popup=True
            )
            recovery_failed = True
        else:
            log_to_ui("[INFO] Rebuilding Master Report")
            try:
                os.makedirs(os.path.dirname(master_report_path), exist_ok=True)
                generate_excel_from_jsons(
                    json_folder=json_dir,
                    output_excel=master_report_path
                )
                # Run Analytics
                try:
                    from src.analytics.analytics_engine import run_analytics
                    run_analytics(excel_path=master_report_path)
                except Exception as ae:
                    log_to_ui(f"[WARNING] Analytics pipeline run failed: {ae}")
                notification_manager.log_notification(
                    notify_type="SUCCESS",
                    title="✓ Recovery Completed",
                    message="Successfully regenerated Consolidated Master Water Parameter Report.",
                    show_popup=True
                )
            except Exception as e:
                notification_manager.log_notification(
                    notify_type="ERROR",
                    title="✗ Master Report Generation Failed",
                    message=f"Failed to write MasterWaterQualityReport.xlsx: {e}",
                    cause="System file-system or openpyxl generation error.",
                    action="Verify WQAP application log folder.",
                    show_popup=True
                )
                recovery_failed = True
        
    # Rebuild Validation Reports
    if target in ["validation", "all"]:
        if is_file_locked(process_array_path):
            log_to_ui(f"[ERROR] Cannot overwrite {process_array_path} because it is open in Excel.")
            notification_manager.log_notification(
                notify_type="ERROR",
                title="✗ Report Recovery Failed",
                message=f"Cannot overwrite {os.path.basename(process_array_path)} because it is locked.",
                cause="The report PDF is currently open in Microsoft Excel.",
                action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                show_popup=True
            )
            recovery_failed = True
        else:
            log_to_ui("[INFO] Rebuilding Validation Report")
            log_to_ui("[INFO] Updating Process Array Master")
            
            process_array_json = "processed_data/json/process_array.json"
            if os.path.exists(process_array_json):
                try:
                    os.makedirs(os.path.dirname(process_array_path), exist_ok=True)
                    generate_process_array_excel(
                        process_array_json=process_array_json,
                        output_excel_path=process_array_path
                    )
                    notification_manager.log_notification(
                        notify_type="SUCCESS",
                        title="✓ Recovery Completed",
                        message="Successfully regenerated WQAP Validation Report.",
                        show_popup=True
                    )
                except Exception as e:
                    notification_manager.log_notification(
                        notify_type="ERROR",
                        title="✗ Validation Report Generation Failed",
                        message=f"Failed to write validation report Excel: {e}",
                        cause="System file-system or openpyxl generation error.",
                        action="Verify WQAP application log folder.",
                        show_popup=True
                    )
                    recovery_failed = True
            else:
                log_to_ui("[WARNING] process_array.json missing. Cannot regenerate validation reports.")
                notification_manager.log_notification(
                    notify_type="WARNING",
                    title="⚠ Report Regeneration Recommended",
                    message="process_array.json missing. Cannot automatically recover WQAP processing audit history.",
                    cause="The audit log JSON file was deleted from processed_data/json/.",
                    action="Rerun active file extraction to build a fresh audit log.",
                    show_popup=True
                )
                recovery_failed = True
                
    # 2. Log Recovery Status
    try:
        from src.database.database_manager import log_application_message, insert_audit_log
        from src.database.performance_monitor import get_device_id
        if recovery_failed:
            log_application_message(f"Report Recovery failed for target {target}", "ERROR")
            insert_audit_log(
                device_id=get_device_id(),
                user_id="LAB-TECH-01",
                batch_id="RECOVERY",
                processing_time=0.0,
                ocr_engine="None",
                file_counts=0,
                failures=1,
                memory_usage=0.0,
                cpu_usage=0.0,
                pipeline_used="Recovery",
                validation_results="Failed",
                retry_counts=0,
                processing_status="RECOVERY_FAILED"
            )
            return False
        else:
            log_to_ui("[SUCCESS] Reports regenerated")
            log_application_message(f"Report Recovery successfully completed for target {target}", "INFO")
            insert_audit_log(
                device_id=get_device_id(),
                user_id="LAB-TECH-01",
                batch_id="RECOVERY",
                processing_time=0.0,
                ocr_engine="None",
                file_counts=0,
                failures=0,
                memory_usage=0.0,
                cpu_usage=0.0,
                pipeline_used="Recovery",
                validation_results="Success",
                retry_counts=0,
                processing_status="RECOVERY_SUCCESS"
            )
            return True
    except Exception as e:
        print(f"Failed to log recovery completion: {e}")
        return not recovery_failed
