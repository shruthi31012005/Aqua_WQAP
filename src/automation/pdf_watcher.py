# pdf_watcher.py
import os
import time
import json
import hashlib
import threading
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from src.export.excel_report_generator import generate_excel_from_jsons
from src.report_generation.report_updater import update_outputs_and_reports
from src.database.database_manager import (
    log_application_message,
    log_extraction_result_to_db
)

# Active background thread list
_observer = None
_ui_log_callback = None
_ui_refresh_callback = None

def get_sha256(filepath):
    h = hashlib.sha256()
    try:
        with open(filepath, 'rb') as f:
            while chunk := f.read(8192):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return ""

def wait_for_file_stability(filepath, timeout=10, check_interval=0.5):
    """
    Waits for the file to finish writing (checks that its size stays constant).
    """
    last_size = -1
    start_time = time.time()
    while time.time() - start_time < timeout:
        if not os.path.exists(filepath):
            return False
        try:
            curr_size = os.path.getsize(filepath)
            if curr_size == last_size and curr_size > 0:
                return True
            last_size = curr_size
        except Exception:
            pass
        time.sleep(check_interval)
    return False

class PDFHandler(FileSystemEventHandler):
    def __init__(self):
        super().__init__()

    def on_created(self, event):
        if event.is_directory:
            return
        if event.src_path.lower().endswith(".pdf"):
            log_msg(f"New PDF detected: {os.path.basename(event.src_path)}")
            # Process in a separate thread so watchdog thread is not blocked
            threading.Thread(
                target=process_pdf_file,
                args=(event.src_path,),
                daemon=True
            ).start()

def log_msg(text):
    print(text)
    log_application_message(text, "INFO")
    if _ui_log_callback:
        _ui_log_callback(text)

def process_pdf_file(pdf_path):
    file_name = os.path.basename(pdf_path)
    
    # 0. Prevent duplicate extraction runs by checking if output already exists
    clean_name = os.path.splitext(file_name)[0]
    final_report_path = os.path.join("processed_data/json", clean_name, "consolidated_report.json")
    if os.path.exists(final_report_path):
        log_msg(f"[SKIP] Final report already compiled: {final_report_path}")
        return

    log_msg(f"Waiting for file stability: {file_name}")
    
    if not wait_for_file_stability(pdf_path):
        log_msg(f"File did not stabilize in time: {file_name}")
        return

    log_msg(f"Processing PDF: {file_name}")
    
    # 1. Run pipeline
    try:
        # Calculate details before pipeline moves the file
        file_size_mb = round(os.path.getsize(pdf_path) / (1024 * 1024), 3)
        sha256_hash = get_sha256(pdf_path)
        
        from src.validation.processing_router import route_pdf
        result = route_pdf(pdf_path)
        
        status = result.get("status", "failed")
        pipeline = result.get("pipeline", "unknown")
        validation = result.get("validation_result", {})
        
        pdf_type = validation.get("pdf_type", "unknown")
        is_valid_pdf = validation.get("is_valid_pdf", False)
        error_msg = result.get("reason", validation.get("error"))
        
        # 2. Database Insert of processing run, metadata, and extracted parameters
        processing_id = log_extraction_result_to_db(
            file_name=file_name,
            file_path=pdf_path,
            file_size_mb=file_size_mb,
            sha256=sha256_hash,
            status=status,
            pipeline=pipeline,
            pdf_type=pdf_type,
            is_valid_pdf=is_valid_pdf,
            error_msg=error_msg
        )
        
        log_msg(f"Pipeline finished for {file_name} with status: {status.upper()}")
                    
        # 4. Update process_array.json & Master Excel reports
        update_outputs_and_reports(file_name, validation)
        
        # Trigger UI refresh
        if _ui_refresh_callback:
            _ui_refresh_callback()
            
    except Exception as e:
        log_msg(f"Error during watchdog background processing: {e}")


def start_pdf_watcher(ui_log_callback, ui_refresh_callback, watch_path="data/input_pdfs"):
    global _observer, _ui_log_callback, _ui_refresh_callback
    _ui_log_callback = ui_log_callback
    _ui_refresh_callback = ui_refresh_callback

    if _observer is not None:
        return False

    os.makedirs(watch_path, exist_ok=True)
    
    event_handler = PDFHandler()
    _observer = Observer()
    _observer.schedule(event_handler, path=watch_path, recursive=False)
    _observer.start()
    
    log_msg(f"Background Watchdog service started. Monitoring: {watch_path}/")
    return True

def stop_pdf_watcher():
    global _observer
    if _observer is not None:
        _observer.stop()
        _observer.join()
        _observer = None
        log_msg("Background Watchdog service stopped.")
        return True
    return False
