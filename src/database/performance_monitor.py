# src/database/performance_tracker.py
import os
import json
import sqlite3
import socket
import uuid
import time
import pandas as pd
from datetime import datetime
from src.database.database_manager import (
    insert_file_performance as insert_pdf_performance,
    insert_batch_performance,
    get_file_performance as get_pdf_performance,
    get_batch_performance,
    get_db_connection
)
from src.utils.time_utils import format_duration

_cached_device_id = None

def get_device_id():
    """Retrieves the complete Windows System UUID as the official System UUID."""
    global _cached_device_id
    if _cached_device_id is not None:
        return _cached_device_id

    import sys
    import subprocess
    extra_args = {}
    if sys.platform == 'win32':
        extra_args['creationflags'] = 0x08000000 # CREATE_NO_WINDOW

    # Use the hardware System UUID only; do not derive licensing from MachineGuid or synthetic IDs.
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystemProduct).UUID"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
            **extra_args
        )
        uuid_str = result.stdout.strip()
        if uuid_str:
            _cached_device_id = uuid_str
            return _cached_device_id
    except Exception as e:
        print("POWERSHELL UUID ERROR:", e)

    # Fallback to wmic csproduct get uuid with timeout.
    try:
        result = subprocess.run(
            ["wmic.exe", "csproduct", "get", "uuid"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
            **extra_args
        )
        lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        if len(lines) > 1:
            _cached_device_id = lines[1]
            return _cached_device_id
    except Exception as e:
        print("WMIC UUID ERROR:", e)

    if not _cached_device_id:
        _cached_device_id = str(uuid.getnode())

    return _cached_device_id


def log_file_run(*args, **kwargs):
    """Compatibility wrapper for log_pdf_run supporting file_name keyword arg."""
    if "file_name" in kwargs:
        kwargs["pdf_name"] = kwargs.pop("file_name")
    return log_pdf_run(*args, **kwargs)


def log_pdf_run(pdf_name, sample_id, report_number, classification, start_time, end_time, validation_time, ocr_time, extraction_time, total_time, retry_count, status, success, batch_id):
    """
    Logs performance data for a single processed pdf into SQLite database, 
    and regenerates the Excel/JSON reports inside performance/pdf_processing/.
    """
    try:
        device_id = get_device_id()
        
        # 1. Insert into SQLite
        insert_pdf_performance(
            device_id=device_id,
            file_name=pdf_name,
            sample_id=sample_id,
            report_number=report_number,
            classification=classification,
            start_time=start_time.strftime("%Y-%m-%d %H:%M:%S") if isinstance(start_time, datetime) else str(start_time),
            end_time=end_time.strftime("%Y-%m-%d %H:%M:%S") if isinstance(end_time, datetime) else str(end_time),
            validation_time=float(validation_time),
            ocr_time=float(ocr_time),
            extraction_time=float(extraction_time),
            total_time=float(total_time),
            retry_count=int(retry_count),
            status=status,
            success=success, # 'SUCCESS', 'FAILED', or 'SKIPPED'
            batch_id=batch_id
        )
        
        # 2. Log System Notification
        from src.validation.notification_manager import notification_manager
        
        if success == "SUCCESS":
            notification_manager.log_notification(
                notify_type="SUCCESS",
                title="✓ Validation Completed",
                message=f"Successfully validated PDF structure for {pdf_name}."
            )
            notification_manager.log_notification(
                notify_type="SUCCESS",
                title="✓ Extraction Completed",
                message=f"Successfully extracted parameter data from {pdf_name}."
            )
            notification_manager.log_notification(
                notify_type="SUCCESS",
                title="✓ JSON Generated",
                message=f"Successfully generated consolidated_report.json for {pdf_name}."
            )
            notification_manager.log_notification(
                notify_type="SUCCESS",
                title="✓ pdf Performance Recorded",
                message=f"Logged analytical runtime metrics for {pdf_name} in database."
            )
        elif success == "SKIPPED":
            notification_manager.log_notification(
                notify_type="WARNING",
                title="⚠ Duplicate PDF Detected",
                message=f"The uploaded PDF {pdf_name} has already been processed.",
                cause="Content signature (SHA256) matches a successfully completed report.",
                action="Moved to Duplicate Folder data/duplicate_pdfs/",
                show_popup=True
            )
            notification_manager.log_notification(
                notify_type="SUCCESS",
                title="✓ Duplicate PDF Moved",
                message=f"Successfully moved duplicate {pdf_name} to duplicate storage folder."
            )
        elif success == "FAILED":
            notification_manager.log_notification(
                notify_type="ERROR",
                title="✗ Individual Report Extraction Failed",
                message=f"Backend pipeline crashed while processing {pdf_name}.",
                cause="Format validation anomaly, incomplete table lines, or parsing timeout.",
                action="Review log pdfs inside logs/ or verify the PDF source document.",
                show_popup=True
            )
        
        # 3. Re-export reports
        export_pdf_performance_reports()
    except Exception as e:
        print(f"[WARNING] Failed to log pdf run performance: {e}")
        print("Proceeding with report generation...")

def aggregate_batch_performance(batch_id, batch_start_dt=None, batch_status=None):
    """
    Aggregates pdf metrics associated with batch_id, calculates dynamic metrics
    (pdfs Processed Per Minute, Average OCR Time, etc.), saves to SQLite, and 
    regenerates batch Excel/JSON reports inside performance/batch_processing/.
    """
    try:
        device_id = get_device_id()
        
        # Fetch pdf runs for this batch
        records = get_pdf_performance(batch_id)
        if not records:
            print(f"Batch contains no performance records. Continuing report generation.")
            return True
            
        total_pdfs = len(records)
        
        # Classification & status counts
        digital_pdfs = sum(1 for r in records if r.get("classification") in ["Save As PDF"])
        scanned_pdfs = sum(1 for r in records if r.get("classification") in ["Print To PDF"])
        successful_pdfs = sum(1 for r in records if r.get("success") == "SUCCESS")
        failed_pdfs = sum(1 for r in records if r.get("success") == "FAILED")
        skipped_pdfs = sum(1 for r in records if r.get("success") == "SKIPPED")
        
        # Skipped pdfs count as duplicates; retries count as partial recoveries
        duplicate_pdfs = skipped_pdfs
        partial_recovery_pdfs = sum(1 for r in records if r.get("retry_count", 0) > 0)
        
        # Time aggregations
        total_ocr_time = sum(float(r.get("ocr_time") or 0.0) for r in records)
        total_extraction_time = sum(float(r.get("extraction_time") or 0.0) for r in records)
        
        # Parse batch start and end times to compute duration
        start_times = []
        end_times = []
        for r in records:
            try:
                start_times.append(datetime.strptime(r["start_time"], "%Y-%m-%d %H:%M:%S"))
                end_times.append(datetime.strptime(r["end_time"], "%Y-%m-%d %H:%M:%S"))
            except Exception:
                pass
                
        if start_times and end_times:
            b_start = min(start_times)
            b_end = max(end_times)
        else:
            b_start = batch_start_dt or datetime.now()
            b_end = datetime.now()
            
        total_batch_time = max(1.0, (b_end - b_start).total_seconds())
        
        # Calculations
        pdfs_per_minute = round((total_pdfs / (total_batch_time / 60.0)), 2)
        avg_ocr_time = round(total_ocr_time / scanned_pdfs, 2) if scanned_pdfs > 0 else 0.0
        avg_extraction_time = round(total_extraction_time / total_pdfs, 2) if total_pdfs > 0 else 0.0
        average_time_per_pdf = round(sum(float(r.get("total_time") or 0.0) for r in records) / total_pdfs, 2) if total_pdfs > 0 else 0.0
        avg_processing_time = average_time_per_pdf
        total_pdf_processing_time = total_ocr_time + total_extraction_time
        
        # Determine batch status
        if batch_status:
            pass
        elif failed_pdfs == 0:
            batch_status = "COMPLETED"
        elif successful_pdfs > 0:
            batch_status = "PARTIAL"
        else:
            batch_status = "FAILED"
            
        # 1. Log to SQLite
        insert_batch_performance(
            batch_id=batch_id,
            device_id=device_id,
            batch_start_time=b_start.strftime("%Y-%m-%d %H:%M:%S"),
            batch_end_time=b_end.strftime("%Y-%m-%d %H:%M:%S"),
            total_files=total_pdfs,
            digital_files=digital_pdfs,
            scanned_files=scanned_pdfs,
            successful_files=successful_pdfs,
            failed_files=failed_pdfs,
            skipped_files=skipped_pdfs,
            duplicate_files=duplicate_pdfs,
            partial_recovery_files=partial_recovery_pdfs,
            total_ocr_time=total_ocr_time,
            total_extraction_time=total_extraction_time,
            average_time_per_file=total_pdf_processing_time,
            total_batch_time=total_batch_time,
            batch_status=batch_status,
            files_per_minute=pdfs_per_minute,
            avg_ocr_time=avg_ocr_time,
            avg_extraction_time=avg_extraction_time,
            avg_processing_time=avg_processing_time
        )
        
        # 2. Compile processing duration
        duration_min = int(total_batch_time // 60)
        duration_sec = int(total_batch_time % 60)
        duration_str = f"{duration_min}m {duration_sec}s" if duration_min > 0 else f"{duration_sec}s"

        # Check output generation status
        from src.config.config_manager import ConfigManager
        config_mgr = ConfigManager()
        master_report_path = config_mgr.get_val("paths", "excel_report_path", "reports/master_reports/MasterWaterQualityReport.xlsx")
        
        output_status = "Generated Successfully"
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM notifications WHERE type = 'ERROR' AND title LIKE '%Master Report%' AND timestamp >= datetime('now', '-30 seconds')")
            recent_errs = cursor.fetchone()[0]
            conn.close()
            if recent_errs > 0 or not os.path.exists(master_report_path):
                output_status = "Failed (pdf Locked or Write Error)"
        except Exception:
            if not os.path.exists(master_report_path):
                output_status = "Failed"

        if batch_status == "STOPPED":
            summary_title = "⚠ Batch Stopped by User"
            summary_msg = (
                "Batch stopped by user.\n\n"
                f"Processed: {successful_pdfs + failed_pdfs}\n"
                f"Successful: {successful_pdfs}\n"
                f"Failed: {failed_pdfs}\n"
                f"Skipped: {skipped_pdfs}\n"
                f"Remaining: {total_pdfs - (successful_pdfs + failed_pdfs)}"
            )
            notify_category = "WARNING"
            cause_msg = "User clicked the Stop button during execution."
            action_msg = "Use Report Recovery to regenerate reports if needed."
        else:
            summary_title = "📊 WQAP Batch Ingestion Summary"
            summary_msg = (
                f"Batch ID: {batch_id}\n"
                f"Start Time: {b_start.strftime('%d-%m-%Y %I:%M:%S %p')}\n"
                f"End Time: {b_end.strftime('%d-%m-%Y %I:%M:%S %p')}\n"
                f"Total PDFs: {total_pdfs}\n"
                f"Successful PDFs: {successful_pdfs}\n"
                f"Failed PDFs: {failed_pdfs}\n"
                f"Skipped PDFs: {skipped_pdfs}\n"
                f"Batch Time: {format_duration(total_batch_time)}\n"
                f"Average PDF Time: {format_duration(average_time_per_pdf)}\n"
                f"Output Generation Status: {output_status}"
            )
            notify_category = "BATCH_SUMMARY"
            cause_msg = None
            action_msg = None

        # Log detailed WQAP Batch Ingestion Summary notification into Notification Bell
        from src.validation.notification_manager import notification_manager
        notification_manager.log_notification(
            notify_type=notify_category,
            title=summary_title,
            message=summary_msg,
            cause=cause_msg,
            action=action_msg
        )
        
        # 3. Re-export reports
        export_batch_performance_reports()
    except Exception as e:
        print(f"[WARNING] Failed to aggregate batch performance: {e}")
        print("Proceeding with report generation...")
        
    return True

def export_pdf_performance_reports():
    """Selects all pdf performance logs and exports to Excel and JSON in performance/pdf_performance/."""
    try:
        records = get_pdf_performance()
        pdf_dir = "reports/performance/pdf_processing"
        os.makedirs(pdf_dir, exist_ok=True)
        
        ob_batch_id = datetime.now().strftime("OBWQAP-%d%m%YH%H%M%S")
        
        # Map classification and batch_id in records
        for r in records:
            if r.get("classification") == "Digital":
                r["classification"] = "Saved PDF"
            elif r.get("classification") == "Scanned":
                r["classification"] = "Printed PDF"
            if r.get("batch_id") and r["batch_id"].startswith("WQLIMS-"):
                r["batch_id"] = r["batch_id"].replace("WQLIMS-", "IBWQAP", 1)
        
        # 1. JSON Export
        json_path = os.path.join(pdf_dir, "pdf_processing_report.json")
        try:
            records_with_ob = []
            for r in records:
                r_copy = dict(r)
                r_copy["output_batch_id"] = ob_batch_id
                records_with_ob.append(r_copy)
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(records_with_ob, f, indent=4)
        except Exception as e:
            print(f"Failed to export pdf processing JSON: {e}")
            
        # 2. Excel Export
        if not records:
            return
            
        df = pd.DataFrame(records)
        df["Output Batch ID"] = ob_batch_id
        
        # Add System Name and Operating System dynamically
        import platform
        df["System Name"] = socket.gethostname()
        df["Operating System"] = f"{platform.system()} {platform.release()}"
        
        # Convert raw seconds to formatted durations
        for col in ["validation_time", "ocr_time", "extraction_time", "total_time"]:
            if col in df.columns:
                df[col] = df[col].apply(format_duration)
        
        # Clean and rename fields
        df = df.rename(columns={
            "device_id": "System UUID",
            "system_id": "System UUID",
            "file_name": "PDF Name",
            "pdf_name": "PDF Name",
            "sample_id": "Sample ID",
            "report_number": "Report Number",
            "report_no": "Report Number",
            "classification": "Classification",
            "start_time": "Start Time",
            "end_time": "End Time",
            "validation_time": "Validation Time",
            "ocr_time": "OCR Time",
            "extraction_time": "Extraction Time",
            "total_time": "Total Processing Time",
            "retry_count": "Retry Count",
            "status": "Status",
            "success": "Success / Failed / Skipped",
            "batch_id": "Batch ID"
        })
        
        if "id" in df.columns:
            df = df.drop(columns=["id"])
        if "logged_at" in df.columns:
            df = df.drop(columns=["logged_at"])
            
        # Order nicely
        cols_order = [
            "System Name", "System UUID", "Operating System", "Output Batch ID", "PDF Name", "Sample ID", "Report Number", "Classification",
            "Start Time", "End Time", "Validation Time", "OCR Time", 
            "Extraction Time", "Total Processing Time", "Retry Count", "Status", "Success / Failed / Skipped", "Batch ID"
        ]
        df = df[[c for c in cols_order if c in df.columns]]
        
        excel_path = os.path.join(pdf_dir, "pdf_processing_report.xlsx")
        try:
            write_styled_excel(df, excel_path, "PDF Processing Logs")
            
            # Log to audit logs using Output Batch ID
            from src.database.database_manager import insert_audit_log
            import psutil
            try:
                cpu_usage = psutil.cpu_percent()
                memory_usage = psutil.virtual_memory().percent
            except Exception:
                cpu_usage = 0.0
                memory_usage = 0.0
            insert_audit_log(
                device_id=get_device_id(),
                user_id="admin",
                batch_id=ob_batch_id,
                processing_time=0.0,
                ocr_engine="N/A",
                file_counts=len(df),
                failures=0,
                memory_usage=memory_usage,
                cpu_usage=cpu_usage,
                pipeline_used="pdf_performance_export",
                validation_results="N/A",
                retry_counts=0,
                processing_status="SUCCESS"
            )
        except Exception as e:
            print(f"[WARNING] Failed to write pdf_processing_report.xlsx: {e}")
            print("Proceeding with report generation...")
    except Exception as e:
        print(f"[WARNING] Failed to write pdf_processing_report.xlsx: {e}")
        print("Proceeding with report generation...")

def export_batch_performance_reports():
    """Selects all batch performance logs and exports to Excel and JSON in performance/batch_processing/."""
    try:
        records = get_batch_performance()
        batch_dir = "reports/performance/batch_processing"
        os.makedirs(batch_dir, exist_ok=True)
        
        ob_batch_id = datetime.now().strftime("OBWQAP-%d%m%YH%H%M%S")
        
        # Map batch_id format in records
        for r in records:
            if r.get("batch_id") and r["batch_id"].startswith("WQLIMS-"):
                r["batch_id"] = r["batch_id"].replace("WQLIMS-", "IBWQAP", 1)
        
        # 1. JSON Export
        json_path = os.path.join(batch_dir, "batch_processing_report.json")
        try:
            records_with_ob = []
            for r in records:
                r_copy = dict(r)
                r_copy["output_batch_id"] = ob_batch_id
                records_with_ob.append(r_copy)
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(records_with_ob, f, indent=4)
        except Exception as e:
            print(f"Failed to export batch processing JSON: {e}")
            
        # 2. Excel Export
        df = pd.DataFrame(records)
        df["Output Batch ID"] = ob_batch_id
        
        # Add System Name and Operating System dynamically
        import platform
        df["System Name"] = socket.gethostname()
        df["Operating System"] = f"{platform.system()} {platform.release()}"
        
        # Convert raw seconds to formatted durations
        duration_cols = [
            "total_ocr_time", "total_extraction_time", "average_time_per_pdf",
            "average_time_per_file", "total_batch_time", "avg_ocr_time", 
            "avg_extraction_time", "avg_processing_time"
        ]
        for col in duration_cols:
            if col in df.columns:
                df[col] = df[col].apply(format_duration)
        
        # Clean and rename fields
        df = df.rename(columns={
            "batch_id": "Batch ID",
            "device_id": "System UUID",
            "system_id": "System UUID",
            "batch_start_time": "Batch Start Time",
            "batch_end_time": "Batch End Time",
            "total_pdfs": "Total PDFs",
            "total_files": "Total PDFs",
            "digital_pdfs": "Saved PDFs",
            "digital_files": "Saved PDFs",
            "scanned_pdfs": "Printed PDFs",
            "scanned_files": "Printed PDFs",
            "successful_pdfs": "Successful PDFs",
            "successful_files": "Successful PDFs",
            "failed_pdfs": "Failed PDFs",
            "failed_files": "Failed PDFs",
            "skipped_pdfs": "Skipped PDFs",
            "skipped_files": "Skipped PDFs",
            "duplicate_pdfs": "Duplicate PDFs",
            "duplicate_files": "Duplicate PDFs",
            "partial_recovery_pdfs": "Partial Recovery PDFs",
            "partial_recovery_files": "Partial Recovery PDFs",
            "total_ocr_time": "Total OCR Time",
            "total_extraction_time": "Total Extraction Time",
            "average_time_per_pdf": "Average PDF Processing Time",
            "average_time_per_file": "Total PDF Processing Time",
            "total_batch_time": "Batch Time",
            "batch_status": "Batch Status",
            "pdfs_per_minute": "PDFs Processed Per Minute",
            "files_per_minute": "PDFs Processed Per Minute",
            "avg_ocr_time": "Average OCR Time",
            "avg_extraction_time": "Average Extraction Time",
            "avg_processing_time": "Average Processing Time Per PDF"
        })
        
        if "id" in df.columns:
            df = df.drop(columns=["id"])
        if "logged_at" in df.columns:
            df = df.drop(columns=["logged_at"])
            
        # Order columns nicely
        cols_order = [
            "System Name", "System UUID", "Operating System", "Output Batch ID", "Batch ID", "Batch Start Time", "Batch End Time", 
            "Total PDFs", "Saved PDFs", "Printed PDFs", "Successful PDFs", "Failed PDFs", "Skipped PDFs",
            "Duplicate PDFs", "Partial Recovery PDFs", "Total OCR Time", "Total Extraction Time", 
            "Total PDF Processing Time", "Batch Time", "Batch Status", "PDFs Processed Per Minute", 
            "Average OCR Time", "Average Extraction Time", "Average Processing Time Per PDF"
        ]
        df = df[[c for c in cols_order if c in df.columns]]
            
        excel_path = os.path.join(batch_dir, "batch_processing_report.xlsx")
        try:
            write_styled_excel(df, excel_path, "Batch Processing Summary")
            
            # Log to audit logs using Output Batch ID
            from src.database.database_manager import insert_audit_log
            import psutil
            try:
                cpu_usage = psutil.cpu_percent()
                memory_usage = psutil.virtual_memory().percent
            except Exception:
                cpu_usage = 0.0
                memory_usage = 0.0
            insert_audit_log(
                device_id=get_device_id(),
                user_id="admin",
                batch_id=ob_batch_id,
                processing_time=0.0,
                ocr_engine="N/A",
                file_counts=len(df),
                failures=0,
                memory_usage=memory_usage,
                cpu_usage=cpu_usage,
                pipeline_used="batch_performance_export",
                validation_results="N/A",
                retry_counts=0,
                processing_status="SUCCESS"
            )
        except Exception as e:
            print(f"[WARNING] Failed to write batch_processing_report.xlsx: {e}")
            print("Proceeding with report generation...")
    except Exception as e:
        print(f"[WARNING] Failed to write batch_processing_report.xlsx: {e}")
        print("Proceeding with report generation...")

def write_styled_excel(df, pdf_path, sheet_name):
    """Writes a premium, styled openpyxl Excel spreadsheet."""
    try:
        writer = pd.ExcelWriter(pdf_path, engine="openpyxl")
        df.to_excel(writer, index=False, sheet_name=sheet_name)
        
        workbook = writer.book
        worksheet = writer.sheets[sheet_name]
        
        # Styles
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        
        header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
        cell_font = Font(name="Segoe UI", size=10)
        
        thin_border = Border(
            left=Side(style='thin', color='D6DEE8'),
            right=Side(style='thin', color='D6DEE8'),
            top=Side(style='thin', color='D6DEE8'),
            bottom=Side(style='thin', color='D6DEE8')
        )
        
        # Style Header
        for col_num in range(1, len(df.columns) + 1):
            cell = worksheet.cell(row=1, column=col_num)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="left", vertical="center")
            
        # Style Cells
        for r_idx, row in enumerate(worksheet.iter_rows(min_row=2, max_row=len(df)+1, min_col=1, max_col=len(df.columns)), start=2):
            row_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid") if r_idx % 2 == 1 else None
            for cell in row:
                cell.font = cell_font
                cell.border = thin_border
                if row_fill:
                    cell.fill = row_fill
                    
        # Auto-adjust column width
        for col in worksheet.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            col_letter = col[0].column_letter
            worksheet.column_dimensions[col_letter].width = max(max_len + 4, 12)
            
        writer.close()
    except Exception as e:
        print(f"Failed to write styled Excel report to {pdf_path}: {e}")
        raise e

def get_report_config(key, default=None):
    """
    Retrieves the requested configuration value from the report_config JSON configuration.
    Uses ConfigManager safely to avoid circular imports.
    """
    try:
        from src.config.config_manager import ConfigManager
        val = ConfigManager().get_val("report_config", key, default)
        if val is None:
            # Fallback to key direct access
            val = ConfigManager().get_config("report_config").get(key, default)
        return val
    except Exception as e:
        import traceback
        print(f"[ERROR] Failed to load report config '{key}': {e}")
        traceback.print_exc()
        return default

def regenerate_performance_reports(target="all"):
    """
    Regenerates performance Excel reports manually.
    If target is 'pdf', rebuilds pdf_processing.xlsx.
    If target is 'batch', rebuilds batch_processing.xlsx.
    If target is 'all', rebuilds both.
    Raises PermissionError or other exceptions if they occur, so the UI can display a specific error message.
    """
    from src.validation.notification_manager import notification_manager
    
    if target in ["pdf", "all"]:
        records = get_pdf_performance()
        if not records:
            pass
        else:
            ob_batch_id = datetime.now().strftime("OBWQAP-%d%m%YH%H%M%S")
            # Map classification and batch_id in records
            for r in records:
                if r.get("classification") == "Digital":
                    r["classification"] = "Saved PDF"
                elif r.get("classification") == "Scanned":
                    r["classification"] = "Printed PDF"
                if r.get("batch_id") and r["batch_id"].startswith("WQLIMS-"):
                    r["batch_id"] = r["batch_id"].replace("WQLIMS-", "IBWQAP", 1)
                    
            df = pd.DataFrame(records)
            df["Output Batch ID"] = ob_batch_id
            
            # Add System Name and Operating System dynamically
            import platform
            df["System Name"] = socket.gethostname()
            df["Operating System"] = f"{platform.system()} {platform.release()}"
            
            for col in ["validation_time", "ocr_time", "extraction_time", "total_time"]:
                if col in df.columns:
                    df[col] = df[col].apply(format_duration)
            df = df.rename(columns={
                "device_id": "System UUID",
                "system_id": "System UUID",
                "file_name": "PDF Name",
                "pdf_name": "PDF Name",
                "sample_id": "Sample ID",
                "report_number": "Report Number",
                "report_no": "Report Number",
                "classification": "Classification",
                "start_time": "Start Time",
                "end_time": "End Time",
                "validation_time": "Validation Time",
                "ocr_time": "OCR Time",
                "extraction_time": "Extraction Time",
                "total_time": "Total Processing Time",
                "retry_count": "Retry Count",
                "status": "Status",
                "success": "Success / Failed / Skipped",
                "batch_id": "Batch ID"
            })
            if "id" in df.columns:
                df = df.drop(columns=["id"])
            if "logged_at" in df.columns:
                df = df.drop(columns=["logged_at"])
            cols_order = [
                "System Name", "System UUID", "Operating System", "Output Batch ID", "PDF Name", "Sample ID", "Report Number", "Classification",
                "Start Time", "End Time", "Validation Time", "OCR Time", 
                "Extraction Time", "Total Processing Time", "Retry Count", "Status", "Success / Failed / Skipped", "Batch ID"
            ]
            df = df[[c for c in cols_order if c in df.columns]]
            pdf_dir = "reports/performance/pdf_processing"
            os.makedirs(pdf_dir, exist_ok=True)
            excel_path = os.path.join(pdf_dir, "pdf_processing_report.xlsx")
            try:
                write_styled_excel(df, excel_path, "PDF Processing Summary")
                
                # Log to audit logs using Output Batch ID
                from src.database.database_manager import insert_audit_log
                import psutil
                try:
                    cpu_usage = psutil.cpu_percent()
                    memory_usage = psutil.virtual_memory().percent
                except Exception:
                    cpu_usage = 0.0
                    memory_usage = 0.0
                insert_audit_log(
                    device_id=get_device_id(),
                    user_id="admin",
                    batch_id=ob_batch_id,
                    processing_time=0.0,
                    ocr_engine="N/A",
                    file_counts=len(df),
                    failures=0,
                    memory_usage=memory_usage,
                    cpu_usage=cpu_usage,
                    pipeline_used="pdf_performance_regenerate",
                    validation_results="N/A",
                    retry_counts=0,
                    processing_status="SUCCESS"
                )
                
                notification_manager.log_notification(
                    notify_type="SUCCESS",
                    title="✓ Recovery Completed",
                    message="Successfully regenerated PDF Processing Excel report.",
                    show_popup=True
                )
            except PermissionError as pe:
                notification_manager.log_notification(
                    notify_type="ERROR",
                    title="✗ PDF Processing Report Generation Failed",
                    message=f"Cannot overwrite {excel_path}.",
                    cause="The report pdf is currently open in Microsoft Excel.",
                    action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                    show_popup=True
                )
                raise pe
            except Exception as e:
                notification_manager.log_notification(
                    notify_type="ERROR",
                    title="✗ PDF Performance Report Generation Failed",
                    message=f"Failed to generate {excel_path}: {e}",
                    cause="Unknown system/write exception.",
                    action="Check WQAP application logs.",
                    show_popup=True
                )
                raise e

    if target in ["batch", "all"]:
        records = get_batch_performance()
        if not records:
            pass
        else:
            ob_batch_id = datetime.now().strftime("OBWQAP-%d%m%YH%H%M%S")
            # Map batch_id format in records
            for r in records:
                if r.get("batch_id") and r["batch_id"].startswith("WQLIMS-"):
                    r["batch_id"] = r["batch_id"].replace("WQLIMS-", "IBWQAP", 1)
                    
            df = pd.DataFrame(records)
            df["Output Batch ID"] = ob_batch_id
            
            # Add System Name and Operating System dynamically
            import platform
            df["System Name"] = socket.gethostname()
            df["Operating System"] = f"{platform.system()} {platform.release()}"
            
            duration_cols = [
                "total_ocr_time", "total_extraction_time", "average_time_per_pdf",
                "average_time_per_file", "total_batch_time", "avg_ocr_time", 
                "avg_extraction_time", "avg_processing_time"
            ]
            for col in duration_cols:
                if col in df.columns:
                    df[col] = df[col].apply(format_duration)
            df = df.rename(columns={
                "batch_id": "Batch ID",
                "device_id": "System UUID",
                "system_id": "System UUID",
                "batch_start_time": "Batch Start Time",
                "batch_end_time": "Batch End Time",
                "total_pdfs": "Total PDFs",
                "total_files": "Total PDFs",
                "digital_pdfs": "Saved PDFs",
                "digital_files": "Saved PDFs",
                "scanned_pdfs": "Printed PDFs",
                "scanned_files": "Printed PDFs",
                "successful_pdfs": "Successful PDFs",
                "successful_files": "Successful PDFs",
                "failed_pdfs": "Failed PDFs",
                "failed_files": "Failed PDFs",
                "skipped_pdfs": "Skipped PDFs",
                "skipped_files": "Skipped PDFs",
                "duplicate_pdfs": "Duplicate PDFs",
                "duplicate_files": "Duplicate PDFs",
                "partial_recovery_pdfs": "Partial Recovery PDFs",
                "partial_recovery_files": "Partial Recovery PDFs",
                "total_ocr_time": "Total OCR Time",
                "total_extraction_time": "Total Extraction Time",
                "average_time_per_pdf": "Average PDF Processing Time",
                "average_time_per_file": "Total PDF Processing Time",
                "total_batch_time": "Batch Time",
                "batch_status": "Batch Status",
                "pdfs_per_minute": "PDFs Processed Per Minute",
                "files_per_minute": "PDFs Processed Per Minute",
                "avg_ocr_time": "Average OCR Time",
                "avg_extraction_time": "Average Extraction Time",
                "avg_processing_time": "Average Processing Time Per PDF"
            })
            if "id" in df.columns:
                df = df.drop(columns=["id"])
            if "logged_at" in df.columns:
                df = df.drop(columns=["logged_at"])
                
            cols_order = [
                "System Name", "System UUID", "Operating System", "Output Batch ID", "Batch ID", "Batch Start Time", "Batch End Time", 
                "Total PDFs", "Saved PDFs", "Printed PDFs", "Successful PDFs", "Failed PDFs", "Skipped PDFs",
                "Duplicate PDFs", "Partial Recovery PDFs", "Total OCR Time", "Total Extraction Time", 
                "Total PDF Processing Time", "Batch Time", "Batch Status", "PDFs Processed Per Minute", 
                "Average OCR Time", "Average Extraction Time", "Average Processing Time Per PDF"
            ]
            df = df[[c for c in cols_order if c in df.columns]]
            batch_dir = "reports/performance/batch_processing"
            os.makedirs(batch_dir, exist_ok=True)
            excel_path = os.path.join(batch_dir, "batch_processing_report.xlsx")
            try:
                write_styled_excel(df, excel_path, "Batch Processing Summary")
                
                # Log to audit logs using Output Batch ID
                from src.database.database_manager import insert_audit_log
                import psutil
                try:
                    cpu_usage = psutil.cpu_percent()
                    memory_usage = psutil.virtual_memory().percent
                except Exception:
                    cpu_usage = 0.0
                    memory_usage = 0.0
                insert_audit_log(
                    device_id=get_device_id(),
                    user_id="admin",
                    batch_id=ob_batch_id,
                    processing_time=0.0,
                    ocr_engine="N/A",
                    file_counts=len(df),
                    failures=0,
                    memory_usage=memory_usage,
                    cpu_usage=cpu_usage,
                    pipeline_used="batch_performance_regenerate",
                    validation_results="N/A",
                    retry_counts=0,
                    processing_status="SUCCESS"
                )
                
                notification_manager.log_notification(
                    notify_type="SUCCESS",
                    title="✓ Recovery Completed",
                    message="Successfully regenerated Batch Processing Excel report.",
                    show_popup=True
                )
            except PermissionError as pe:
                notification_manager.log_notification(
                    notify_type="ERROR",
                    title="✗ Batch Processing Report Generation Failed",
                    message=f"Cannot overwrite {excel_path}.",
                    cause="The report pdf is currently open in Microsoft Excel.",
                    action="Please close the Excel workbook and use the Recovery Center in the Download Output tab to regenerate it.",
                    show_popup=True
                )
                raise pe
            except Exception as e:
                notification_manager.log_notification(
                    notify_type="ERROR",
                    title="✗ Batch Processing Report Generation Failed",
                    message=f"Failed to generate {excel_path}: {e}",
                    cause="Unknown system/write exception.",
                    action="Check WQAP application logs.",
                    show_popup=True
                )
                raise e
