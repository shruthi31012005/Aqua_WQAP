# db_manager.py
import os
import sqlite3
from datetime import datetime

import sys

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DB_PATH = os.path.join(BASE_DIR, "data", "laboratory.db")

def get_db_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Processing history
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS processing_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_name TEXT NOT NULL,
        file_path TEXT NOT NULL,
        file_size_mb REAL,
        sha256 TEXT,
        status TEXT,
        pipeline TEXT,
        pdf_type TEXT,
        is_valid_pdf INTEGER,
        error_msg TEXT,
        processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 2. Report metadata
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS report_metadata (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        processing_id INTEGER NOT NULL,
        sample_id TEXT,
        report_no TEXT,
        received_date TEXT,
        received_time TEXT,
        collection_date TEXT,
        collection_time TEXT,
        chem_lab_temp TEXT,
        bio_lab_temp TEXT,
        test_package_code TEXT,
        FOREIGN KEY (processing_id) REFERENCES processing_history(id) ON DELETE CASCADE
    )
    """)
    
    # 3. Extracted parameters
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS extracted_parameters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        processing_id INTEGER NOT NULL,
        parameter_name TEXT NOT NULL,
        parameter_type TEXT NOT NULL, -- 'physical' or 'chemical'
        value TEXT,
        unit TEXT,
        acceptable_limit TEXT,
        permissible_limit TEXT,
        FOREIGN KEY (processing_id) REFERENCES processing_history(id) ON DELETE CASCADE
    )
    """)
    
    # 4. Application logs
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS application_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        log_level TEXT NOT NULL,
        message TEXT NOT NULL
    )
    """)

    # Verify tables with updated schema without dropping existing performance data


    # 5. File Performance History
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS file_performance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id TEXT,
        file_name TEXT NOT NULL,
        sample_id TEXT,
        report_number TEXT,
        classification TEXT,
        start_time TEXT,
        end_time TEXT,
        validation_time REAL,
        ocr_time REAL,
        extraction_time REAL,
        total_time REAL,
        retry_count INTEGER,
        status TEXT,
        success TEXT,
        batch_id TEXT,
        logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 6. Batch Performance History
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS batch_performance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        batch_id TEXT NOT NULL UNIQUE,
        device_id TEXT,
        batch_start_time TEXT,
        batch_end_time TEXT,
        total_files INTEGER,
        digital_files INTEGER,
        scanned_files INTEGER,
        successful_files INTEGER,
        failed_files INTEGER,
        skipped_files INTEGER,
        duplicate_files INTEGER,
        partial_recovery_files INTEGER,
        total_ocr_time REAL,
        total_extraction_time REAL,
        average_time_per_file REAL,
        total_batch_time REAL,
        batch_status TEXT,
        files_per_minute REAL,
        avg_ocr_time REAL,
        avg_extraction_time REAL,
        avg_processing_time REAL,
        logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 7. Audit Logs
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id TEXT,
        user_id TEXT,
        batch_id TEXT,
        processing_time REAL,
        ocr_engine TEXT,
        file_counts INTEGER,
        failures INTEGER,
        memory_usage REAL,
        cpu_usage REAL,
        pipeline_used TEXT,
        validation_results TEXT,
        retry_counts INTEGER,
        processing_status TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 8. Schema Version
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS schema_version (
        version INTEGER PRIMARY KEY,
        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 9. Processing Sessions (Crash recovery)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS processing_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        file_name TEXT NOT NULL,
        file_path TEXT NOT NULL,
        file_type TEXT,
        status TEXT NOT NULL, -- QUEUED, VALIDATING, PROCESSING, COMPLETED, FAILED, SKIPPED, CANCELLED, RETRYING
        error_msg TEXT,
        retry_count INTEGER DEFAULT 0,
        batch_id TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(session_id, file_path)
    )
    """)

    # 10. High-Frequency System Performance Logging
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS system_performance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        cpu_usage REAL,
        memory_usage REAL,
        active_workers INTEGER,
        engine_state TEXT
    )
    """)

    # 11. Duplicate Files Logger
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS duplicate_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_name TEXT,
        file_hash TEXT,
        original_batch_id TEXT,
        original_file_name TEXT,
        duplicate_detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        duplicate_reason TEXT,
        duplicate_path TEXT
    )
    """)

    # 12. System Notifications Center
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        type TEXT NOT NULL, -- 'SUCCESS', 'WARNING', 'ERROR', 'RECOVERY'
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        cause TEXT,
        action TEXT,
        status TEXT DEFAULT 'Unread'
    )
    """)
    
    # 13. Analytics Runs History
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS analytics_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        records_processed INTEGER,
        compliance_score REAL,
        generated_files TEXT,
        status TEXT
    )
    """)

    # Run Database Migrations
    cursor.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1")
    row = cursor.fetchone()
    current_version = row[0] if row else 0
    
    if current_version < 1:
        cursor.execute("INSERT OR REPLACE INTO schema_version (version) VALUES (1)")
        current_version = 1
        
    if current_version < 2:
        cursor.execute("INSERT OR REPLACE INTO schema_version (version) VALUES (2)")
        current_version = 2
        print("Database schema successfully migrated to Version 2.")
        
    if current_version < 3:
        cursor.execute("INSERT OR REPLACE INTO schema_version (version) VALUES (3)")
        current_version = 3
        print("Database schema successfully migrated to Version 3.")
        
    conn.commit()
    
    # 4. Add automatic schema validation during startup.
    # 5. Log table creation status.
    tables_to_verify = [
        "file_performance",
        "processing_sessions",
        "processing_history",
        "application_logs",
        "batch_performance",
        "duplicate_files",
        "notifications",
        "analytics_runs"
    ]
    verification_msgs = []
    for tbl in tables_to_verify:
        try:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tbl,))
            if cursor.fetchone():
                msg = f"[OK] {tbl} verified"
                print(msg)
                verification_msgs.append(msg)
            else:
                print(f"[ERROR] {tbl} missing!")
        except Exception as e:
            print(f"[ERROR] failed to verify table {tbl}: {e}")
            
    conn.close()
    
    # Log startup status in SQLite
    for msg in verification_msgs:
        try:
            log_application_message(msg, "INFO")
        except Exception:
            pass

def log_application_message(message, level="INFO"):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO application_logs (log_level, message) VALUES (?, ?)",
            (level, message)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Database logging failed: {e}")

def insert_processing_record(file_name, file_path, file_size_mb, sha256, status, pipeline, pdf_type, is_valid_pdf, error_msg=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO processing_history 
    (file_name, file_path, file_size_mb, sha256, status, pipeline, pdf_type, is_valid_pdf, error_msg)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (file_name, file_path, file_size_mb, sha256, status, pipeline, pdf_type, 1 if is_valid_pdf else 0, error_msg))
    record_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return record_id

def log_extraction_result_to_db(file_name, file_path, file_size_mb, sha256, status, pipeline, pdf_type, is_valid_pdf, error_msg=None):
    """
    Inserts a processing record into processing_history, and logs every insertion.
    Also, if successful and valid, inserts report metadata and extracted parameters.
    """
    try:
        processing_id = insert_processing_record(
            file_name=file_name,
            file_path=file_path,
            file_size_mb=file_size_mb,
            sha256=sha256,
            status=status,
            pipeline=pipeline,
            pdf_type=pdf_type,
            is_valid_pdf=is_valid_pdf,
            error_msg=error_msg
        )
        msg = f"[DATABASE LOG] Inserted processing record ID {processing_id} for {file_name} with status: {status}, pipeline: {pipeline}"
        print(msg)
        log_application_message(msg, "INFO")
        
        if status == "success" and is_valid_pdf:
            import json
            clean_name = os.path.splitext(file_name)[0]
            final_report_path = os.path.join("processed_data", "json", clean_name, "consolidated_report.json")
            if os.path.exists(final_report_path):
                try:
                    with open(final_report_path, "r", encoding="utf-8") as f:
                        report_data = json.load(f)
                    
                    # Insert metadata
                    insert_report_metadata(processing_id, report_data)
                    
                    # Insert physical parameters
                    physical = report_data.get("physical_parameters", {})
                    for param_name, details in physical.items():
                        if isinstance(details, dict):
                            insert_extracted_parameter(processing_id, param_name, "physical", details)
                            
                    # Insert chemical parameters
                    chemical = report_data.get("chemical_parameters", {})
                    for param_name, details in chemical.items():
                        if isinstance(details, dict):
                            insert_extracted_parameter(processing_id, param_name, "chemical", details)
                            
                    print(f"[DATABASE LOG] Extracted metadata & parameters logged in database for {file_name}")
                except Exception as ex:
                    print(f"[DATABASE ERROR] Failed to save metadata/parameters to SQLite: {ex}")
        return processing_id
    except Exception as e:
        print(f"[DATABASE ERROR] Failed to insert processing record: {e}")
        return None

def insert_report_metadata(processing_id, metadata):
    import json
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Handle temperature fields that may be dictionaries
    chem_temp = metadata.get("chem_lab_temp")
    bio_temp = metadata.get("bio_lab_temp")
    
    # Convert dictionaries to JSON strings for database storage
    if isinstance(chem_temp, dict):
        chem_temp = json.dumps(chem_temp)
    if isinstance(bio_temp, dict):
        bio_temp = json.dumps(bio_temp)
    
    cursor.execute("""
    INSERT INTO report_metadata 
    (processing_id, sample_id, report_no, received_date, received_time, collection_date, collection_time, chem_lab_temp, bio_lab_temp, test_package_code)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        processing_id,
        metadata.get("sample_id"),
        metadata.get("report_no"),
        metadata.get("received_date"),
        metadata.get("received_time"),
        metadata.get("collection_date"),
        metadata.get("collection_time"),
        chem_temp,
        bio_temp,
        metadata.get("test_package_code")
    ))
    conn.commit()
    conn.close()

def insert_extracted_parameter(processing_id, parameter_name, parameter_type, details):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO extracted_parameters 
    (processing_id, parameter_name, parameter_type, value, unit, acceptable_limit, permissible_limit)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        processing_id,
        parameter_name,
        parameter_type,
        details.get("value"),
        details.get("unit"),
        details.get("acceptable_limit"),
        details.get("permissible_limit")
    ))
    conn.commit()
    conn.close()

def get_dashboard_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM processing_history WHERE status = 'success' AND pipeline = 'digital_pipeline'")
    digital_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM processing_history WHERE status = 'success' AND pipeline = 'scanned_pipeline'")
    scanned_count = cursor.fetchone()[0]
    
    # Count failed extractions on valid PDFs
    cursor.execute("SELECT COUNT(*) FROM processing_history WHERE status = 'failed' AND is_valid_pdf = 1")
    failed_count = cursor.fetchone()[0]

    # Count skipped extractions
    cursor.execute("SELECT COUNT(*) FROM processing_history WHERE status = 'skipped'")
    skipped_count = cursor.fetchone()[0]

    # Count false/invalid PDFs rejected (physically count the directory to include manual rejections)
    false_pdf_dir_relative = "data/false_pdfs"
    configs_path = os.path.join(BASE_DIR, "configs", "paths.json")
    if os.path.exists(configs_path):
        try:
            import json
            with open(configs_path, "r", encoding="utf-8") as f:
                paths_data = json.load(f)
                false_pdf_dir_relative = paths_data.get("false_pdf_dir", "data/false_pdfs")
        except Exception as e:
            print(f"Error reading configs/paths.json in db_manager: {e}")
            
    false_pdf_dir = os.path.join(BASE_DIR, false_pdf_dir_relative)
    if os.path.exists(false_pdf_dir):
        false_count = len([f for f in os.listdir(false_pdf_dir) if f.lower().endswith(".pdf")])
    else:
        # Fallback to checking data/false_pdf
        fallback_dir = os.path.join(BASE_DIR, "data", "false_pdf")
        if os.path.exists(fallback_dir):
            false_count = len([f for f in os.listdir(fallback_dir) if f.lower().endswith(".pdf")])
        else:
            cursor.execute("SELECT COUNT(*) FROM processing_history WHERE is_valid_pdf = 0")
            false_count = cursor.fetchone()[0]
    
    # Processed = Successful + Failed + Skipped
    successful = digital_count + scanned_count
    processed = successful + failed_count + skipped_count
    
    # Total Ingested = Processed + false_count
    total_processed = processed + false_count
    
    success_rate = 0.0
    valid_extraction_attempts = successful + failed_count
    if valid_extraction_attempts > 0:
        success_rate = round((successful / valid_extraction_attempts) * 100, 2)
        
    conn.close()
    
    return {
        "total_processed": total_processed,  # Total Ingested
        "processed": processed,
        "successful": successful,
        "digital_count": digital_count,
        "scanned_count": scanned_count,
        "failed_count": failed_count,
        "skipped_count": skipped_count,
        "false_count": false_count,
        "reports_generated": successful,
        "success_rate": success_rate
    }

def get_processed_reports():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT ph.*, rm.sample_id, rm.report_no 
    FROM processing_history ph
    LEFT JOIN report_metadata rm ON ph.id = rm.processing_id
    ORDER BY ph.processed_at DESC
    """)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def get_all_logged_parameters():
    conn = get_db_connection()
    cursor = conn.cursor()
    # Fetch physical parameters
    cursor.execute("""
    SELECT DISTINCT parameter_name FROM extracted_parameters 
    WHERE parameter_type = 'physical' ORDER BY parameter_name ASC
    """)
    physical = [row[0] for row in cursor.fetchall()]
    
    # Fetch chemical parameters
    cursor.execute("""
    SELECT DISTINCT parameter_name FROM extracted_parameters 
    WHERE parameter_type = 'chemical' ORDER BY parameter_name ASC
    """)
    chemical = [row[0] for row in cursor.fetchall()]
    
    conn.close()
    return {
        "physical": physical,
        "chemical": chemical
    }

def get_application_logs(limit=100):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM application_logs ORDER BY timestamp DESC LIMIT ?", (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def insert_file_performance(device_id, file_name, sample_id, report_number, classification, start_time, end_time, validation_time, ocr_time, extraction_time, total_time, retry_count, status, success, batch_id):
    if not batch_id:
        batch_id = "BATCH_" + datetime.now().strftime("%Y%m%d_%H%M%S")
        print(f"[DEBUG BATCH] No Batch ID provided in insert_file_performance, auto-generated: {batch_id}")
    else:
        print(f"[DEBUG BATCH] insert_file_performance: batch_id = {batch_id}")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO file_performance 
        (device_id, file_name, sample_id, report_number, classification, start_time, end_time, validation_time, ocr_time, extraction_time, total_time, retry_count, status, success, batch_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (device_id, file_name, sample_id, report_number, classification, start_time, end_time, validation_time, ocr_time, extraction_time, total_time, retry_count, status, success, batch_id))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Failed to insert file performance record: {e}")
        return False

def insert_batch_performance(batch_id, device_id, batch_start_time, batch_end_time, total_files, digital_files, scanned_files, successful_files, failed_files, skipped_files, duplicate_files, partial_recovery_files, total_ocr_time, total_extraction_time, average_time_per_file, total_batch_time, batch_status, files_per_minute, avg_ocr_time, avg_extraction_time, avg_processing_time):
    if not batch_id:
        raise ValueError("Batch ID cannot be empty")
    print(f"[DEBUG BATCH] insert_batch_performance: batch_id = {batch_id}")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT OR REPLACE INTO batch_performance 
        (batch_id, device_id, batch_start_time, batch_end_time, total_files, digital_files, scanned_files, successful_files, failed_files, skipped_files, duplicate_files, partial_recovery_files, total_ocr_time, total_extraction_time, average_time_per_file, total_batch_time, batch_status, files_per_minute, avg_ocr_time, avg_extraction_time, avg_processing_time)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (batch_id, device_id, batch_start_time, batch_end_time, total_files, digital_files, scanned_files, successful_files, failed_files, skipped_files, duplicate_files, partial_recovery_files, total_ocr_time, total_extraction_time, average_time_per_file, total_batch_time, batch_status, files_per_minute, avg_ocr_time, avg_extraction_time, avg_processing_time))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Failed to insert batch performance record: {e}")
        return False

def insert_audit_log(device_id, user_id, batch_id, processing_time, ocr_engine, file_counts, failures, memory_usage, cpu_usage, pipeline_used, validation_results, retry_counts, processing_status):
    if not batch_id:
        batch_id = "BATCH_" + datetime.now().strftime("%Y%m%d_%H%M%S")
        print(f"[DEBUG BATCH] No Batch ID provided in insert_audit_log, auto-generated: {batch_id}")
    else:
        print(f"[DEBUG BATCH] insert_audit_log: batch_id = {batch_id}")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO audit_logs 
        (device_id, user_id, batch_id, processing_time, ocr_engine, file_counts, failures, memory_usage, cpu_usage, pipeline_used, validation_results, retry_counts, processing_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (device_id, user_id, batch_id, processing_time, ocr_engine, file_counts, failures, memory_usage, cpu_usage, pipeline_used, str(validation_results), retry_counts, processing_status))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Failed to insert audit log: {e}")
        return False

def get_file_performance(batch_id=None):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        if batch_id:
            cursor.execute("SELECT * FROM file_performance WHERE batch_id = ? ORDER BY logged_at DESC", (batch_id,))
        else:
            cursor.execute("SELECT * FROM file_performance ORDER BY logged_at DESC")
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"Failed to retrieve file performance: {e}")
        return []

def get_batch_performance():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM batch_performance ORDER BY logged_at DESC")
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"Failed to retrieve batch performance: {e}")
        return []

def get_audit_logs(limit=100):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"Failed to retrieve audit logs: {e}")
        return []

def save_session_file(session_id, file_name, file_path, file_type, status, error_msg=None, retry_count=0, batch_id=None):
    if not batch_id:
        batch_id = "BATCH_" + datetime.now().strftime("%Y%m%d_%H%M%S")
        print(f"[DEBUG BATCH] No Batch ID provided in save_session_file, auto-generated: {batch_id}")
    else:
        print(f"[DEBUG BATCH] save_session_file: batch_id = {batch_id}")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT OR REPLACE INTO processing_sessions 
        (session_id, file_name, file_path, file_type, status, error_msg, retry_count, batch_id, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (session_id, file_name, file_path, file_type, status, error_msg, retry_count, batch_id))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Failed to save session file: {e}")
        return False

def get_session_files(session_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM processing_sessions WHERE session_id = ? ORDER BY id ASC", (session_id,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"Failed to get session files: {e}")
        return []

def clear_session(session_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM processing_sessions WHERE session_id = ?", (session_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Failed to clear session: {e}")
        return False

def get_active_session_id():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        SELECT session_id FROM processing_sessions 
        WHERE status IN ('QUEUED', 'VALIDATING', 'PROCESSING', 'RETRYING') 
        ORDER BY updated_at DESC LIMIT 1
        """)
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else None
    except Exception as e:
        print(f"Failed to get active session: {e}")
        return None

def insert_system_performance(cpu_usage, memory_usage, active_workers, engine_state):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO system_performance (cpu_usage, memory_usage, active_workers, engine_state)
        VALUES (?, ?, ?, ?)
        """, (cpu_usage, memory_usage, active_workers, engine_state))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Failed to insert system performance: {e}")
        return False

def get_system_performance_metrics(limit=100):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM system_performance ORDER BY timestamp DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"Failed to retrieve system performance metrics: {e}")
        return []

def check_duplicate_by_hash(file_hash):
    """Checks if a file hash has already been successfully processed."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        SELECT ph.id, ph.file_name, ph.processed_at, ph.pipeline, ph.status, rm.sample_id, rm.report_no
        FROM processing_history ph
        LEFT JOIN report_metadata rm ON ph.id = rm.processing_id
        WHERE ph.sha256 = ? AND ph.status = 'success'
        ORDER BY ph.processed_at DESC LIMIT 1
        """, (file_hash,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
    except Exception as e:
        print(f"Failed to check duplicate by hash: {e}")
        return None

def get_original_batch_id(file_name):
    """Finds the batch ID of the original file run in the performance database."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT batch_id FROM file_performance WHERE file_name = ? ORDER BY logged_at DESC LIMIT 1", (file_name,))
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else "BATCH_UNKNOWN"
    except Exception:
        return "BATCH_UNKNOWN"

def check_existing_report(sample_id, report_no):
    """
    Checks if a report with the same sample_id or report_no already exists in the database.
    If yes, returns a dictionary of parameter_name -> value.
    """
    if not sample_id and not report_no:
        return None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        if sample_id and report_no:
            cursor.execute("""
            SELECT id FROM report_metadata 
            WHERE sample_id = ? OR report_no = ? 
            ORDER BY id DESC LIMIT 1
            """, (sample_id, report_no))
        elif sample_id:
            cursor.execute("SELECT id FROM report_metadata WHERE sample_id = ? ORDER BY id DESC LIMIT 1", (sample_id,))
        else:
            cursor.execute("SELECT id FROM report_metadata WHERE report_no = ? ORDER BY id DESC LIMIT 1", (report_no,))
            
        row = cursor.fetchone()
        if not row:
            conn.close()
            return None
            
        cursor.execute("SELECT processing_id FROM report_metadata WHERE id = ?", (row[0],))
        proc_id_row = cursor.fetchone()
        if not proc_id_row:
            conn.close()
            return None
            
        processing_id = proc_id_row[0]
        cursor.execute("""
        SELECT parameter_name, value FROM extracted_parameters 
        WHERE processing_id = ?
        """, (processing_id,))
        
        params = {r["parameter_name"]: r["value"] for r in cursor.fetchall()}
        conn.close()
        return params
    except Exception as e:
        print(f"Failed to check existing report: {e}")
        return None

def insert_duplicate_file(file_name, file_hash, original_batch_id, original_file_name, duplicate_reason, duplicate_path):
    """Inserts a duplicate file logging event into duplicate_files database table."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO duplicate_files (file_name, file_hash, original_batch_id, original_file_name, duplicate_reason, duplicate_path)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (file_name, file_hash, original_batch_id, original_file_name, duplicate_reason, duplicate_path))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Failed to insert duplicate record: {e}")
        return False

def log_analytics_run(records_processed, compliance_score, generated_files, status):
    """Logs the execution details of an analytics pipeline run into SQLite."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO analytics_runs (records_processed, compliance_score, generated_files, status)
        VALUES (?, ?, ?, ?)
        """, (records_processed, compliance_score, str(generated_files), status))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Failed to log analytics run: {e}")
        return False

def get_latest_analytics_runs(limit=50):
    """Retrieves list of latest analytics runs."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM analytics_runs ORDER BY run_timestamp DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"Failed to retrieve analytics runs: {e}")
        return []

# Initialize database at module load time to prevent import-time query errors
init_db()

