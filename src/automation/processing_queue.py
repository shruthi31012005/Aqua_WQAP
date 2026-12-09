# src/automation/processing_queue.py
import os
import time
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from src.database.database_manager import (
    save_session_file,
    get_session_files,
    clear_session,
    get_active_session_id,
    log_application_message,
    log_extraction_result_to_db,
    insert_file_performance,
    get_db_connection
)
from src.validation.error_handler import error_handler
from src.config.config_manager import ConfigManager

# Standardized task states
STATE_QUEUED = "QUEUED"
STATE_VALIDATING = "VALIDATING"
STATE_PROCESSING = "PROCESSING"
STATE_COMPLETED = "COMPLETED"
STATE_FAILED = "FAILED"
STATE_SKIPPED = "SKIPPED"
STATE_CANCELLED = "CANCELLED"
STATE_RETRYING = "RETRYING"

class LIMSQueueProcessor:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if not cls._instance:
                cls._instance = super(LIMSQueueProcessor, cls).__new__(cls, *args, **kwargs)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._lock = threading.Lock()
        self.config_manager = ConfigManager()
        self.session_id = None
        self.active_batch_id = None
        self.last_active_batch_id = None
        
        self.queue = []            # list of dicts: {"name": ..., "path": ..., "type": ..., "status": ..., "retry_count": ..., "error_msg": ...}
        self.is_running = False
        self.is_paused = False
        self.cancel_requested = False
        self.state = "IDLE"
        self.executor = None
        self.active_futures = []
        
        # Thread control objects
        self.pause_event = threading.Event()
        self.pause_event.set()  # Not paused initially
        
        # Progress callback
        self.progress_callback = None
        
        # Load existing active session if available
        self.recover_session()
        self._initialized = True

    def register_progress_callback(self, callback):
        self.progress_callback = callback

    def trigger_callback(self, file_name=None, stage=None, pct=0.0):
        if self.progress_callback:
            try:
                # Safely invoke progress updates on UI main loop thread
                self.progress_callback(file_name, stage, pct)
            except Exception:
                pass

    def create_session(self, files_list):
        """Initializes a new session queue with standard QUEUED states.
        
        Args:
            files_list (list): list of tuples (file_path, file_type)
        """
        with self._lock:
            if self.is_running:
                return False
                
            self.session_id = "SESS_" + datetime.now().strftime("%Y%m%d_%H%M%S")
            self.active_batch_id = datetime.now().strftime("IBWQAP-%d%m%YH%H%M%S")
            self.last_active_batch_id = self.active_batch_id
            print(f"[DEBUG BATCH] Created session {self.session_id} with batch ID: {self.active_batch_id}")
            self.queue = []
            self.is_paused = False
            self.cancel_requested = False
            self.state = "IDLE"
            self.pause_event.set()
            
            for path, p_type in files_list:
                f_name = os.path.basename(path)
                item = {
                    "name": f_name,
                    "path": path,
                    "type": p_type,
                    "status": STATE_QUEUED,
                    "retry_count": 0,
                    "error_msg": None,
                    "batch_id": self.active_batch_id
                }
                self.queue.append(item)
                save_session_file(
                    self.session_id,
                    f_name,
                    path,
                    p_type,
                    STATE_QUEUED,
                    batch_id=self.active_batch_id
                )
                
            log_application_message(f"Created new queue session {self.session_id} with {len(self.queue)} PDFs.")
            return True

    def recover_session(self):
        """Loads and recovers the most recent incomplete session from SQLite."""
        with self._lock:
            if self.is_running:
                return False
                
            active_sid = get_active_session_id()
            if not active_sid:
                return False
                
            session_files = get_session_files(active_sid)
            if not session_files:
                return False
                
            self.session_id = active_sid
            self.queue = []
            
            # Reconstruct batch ID if saved
            for f in session_files:
                if f.get("batch_id") and not self.active_batch_id:
                    self.active_batch_id = f.get("batch_id")
                    self.last_active_batch_id = self.active_batch_id
                    print(f"[DEBUG BATCH] Recovered batch ID: {self.active_batch_id}")
                
                # Only load queued or previously running/failed tasks that need processing
                item = {
                    "name": f["file_name"],
                    "path": f["file_path"],
                    "type": f["file_type"],
                    "status": f["status"] if f["status"] in [STATE_COMPLETED, STATE_SKIPPED] else STATE_QUEUED,
                    "retry_count": f["retry_count"],
                    "error_msg": f["error_msg"],
                    "batch_id": f["batch_id"]
                }
                self.queue.append(item)
                
            log_application_message(f"Recovered processing session {self.session_id} from SQLite with {len(self.queue)} PDFs.")
            self.state = "STOPPED"
            return True

    def start_processing(self):
        """Starts background extraction of the queued items using thread pool workers."""
        with self._lock:
            if self.is_running:
                return False
                
            if not self.queue:
                return False
                
            if not self.active_batch_id:
                self.active_batch_id = datetime.now().strftime("IBWQAP-%d%m%YH%H%M%S")
                self.last_active_batch_id = self.active_batch_id
                print(f"[DEBUG BATCH] Generated batch ID on processing start: {self.active_batch_id}")
                
            # Filter items that are still uncompleted
            todo_items = [i for i in self.queue if i["status"] not in [STATE_COMPLETED, STATE_SKIPPED]]
            if not todo_items:
                log_application_message("All queue PDFs are already processed.")
                return False
                
            self.is_running = True
            self.is_paused = False
            self.cancel_requested = False
            self.state = "RUNNING"
            self.pause_event.set()
            
            # Read performance configurations
            perf = self.config_manager.get_config("performance_config")
            max_workers = perf.get("max_workers", 2)
            # Use max_workers limit or batch_size limit
            batch_limit = perf.get("batch_size", 5)
            
            log_application_message(f"Starting batch execution thread pool. Workers: {max_workers}, Limit: {batch_limit}")
            
            # Start background coordinator thread
            threading.Thread(target=self._run_queue_loop, args=(todo_items[:batch_limit], max_workers), daemon=True).start()
            return True

    def pause(self):
        """Pauses execution of the queue."""
        with self._lock:
            if not self.is_running or self.is_paused:
                return
            self.is_paused = True
            self.state = "PAUSED"
            self.pause_event.clear()  # Block worker threads
            log_application_message(f"Processing session {self.session_id} paused.")

    def resume(self):
        """Resumes execution of the queue."""
        with self._lock:
            if not self.is_running or not self.is_paused:
                return
            self.is_paused = False
            self.state = "RUNNING"
            self.pause_event.set()  # Unblock worker threads
            log_application_message(f"Processing session {self.session_id} resumed.")

    def cancel(self):
        """Cancels queue execution."""
        with self._lock:
            if not self.is_running:
                return
            self.cancel_requested = True
            self.state = "STOPPING"
            self.is_paused = False
            self.pause_event.set()  # Unblock if they were paused
            log_application_message(f"Cancel requested for session {self.session_id}.")
            
            # Mark all uncompleted files in queue as skipped immediately
            for item in self.queue:
                if item["status"] in [STATE_QUEUED, STATE_PROCESSING, STATE_RETRYING]:
                    self._update_item_state(item, STATE_SKIPPED, error_msg="Skipped due to batch cancellation")
                    self._log_skipped_file(item)

    def restart_stopped_session(self):
        """Resets skipped and failed items from a stopped session back to QUEUED and restarts processing."""
        with self._lock:
            if self.is_running:
                return False
                
            if self.state != "STOPPED":
                return False
                
            if not self.queue:
                return False
                
            # Reset cancelled/skipped/failed files to STATE_QUEUED
            reset_count = 0
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                for item in self.queue:
                    # Reset only if it is failed or cancelled (not for duplicates)
                    if item["status"] == STATE_FAILED or item.get("error_msg") == "Skipped due to batch cancellation":
                        # Delete previous records to avoid double-counting in KPIs and dashboards
                        cursor.execute("DELETE FROM file_performance WHERE batch_id = ? AND file_name = ?", (item["batch_id"], item["name"]))
                        cursor.execute("DELETE FROM processing_history WHERE file_name = ? AND status IN ('failed', 'skipped')", (item["name"],))
                        
                        item["status"] = STATE_QUEUED
                        item["error_msg"] = None
                        item["retry_count"] = 0
                        reset_count += 1
                conn.commit()
            except Exception as e:
                print(f"[ERROR] Failed during restart database reset: {e}")
                conn.rollback()
            finally:
                conn.close()
            
            # Save session file status updates after closing the active write transaction connection
            if reset_count > 0:
                for item in self.queue:
                    if item["status"] == STATE_QUEUED:
                        try:
                            save_session_file(
                                self.session_id,
                                item["name"],
                                item["path"],
                                item["type"],
                                STATE_QUEUED,
                                error_msg=None,
                                retry_count=0,
                                batch_id=item["batch_id"]
                            )
                        except Exception as se:
                            print(f"[ERROR] Failed to save restarted session file: {se}")
            
            if reset_count == 0:
                return False
                
            self.is_running = True
            self.is_paused = False
            self.cancel_requested = False
            self.state = "RUNNING"
            self.pause_event.set()
            
            # Read performance configurations
            perf = self.config_manager.get_config("performance_config")
            max_workers = perf.get("max_workers", 2)
            batch_limit = perf.get("batch_size", 5)
            
            # Start background coordinator thread on the reset items
            todo_items = [i for i in self.queue if i["status"] == STATE_QUEUED]
            
            log_application_message(f"Restarting batch {self.active_batch_id}. Reset {reset_count} PDFs. Workers: {max_workers}")
            
            threading.Thread(target=self._run_queue_loop, args=(todo_items[:batch_limit], max_workers), daemon=True).start()
            return True

    def _log_skipped_file(self, item):
        try:
            file_size_mb = 0.0
            if os.path.exists(item["path"]):
                file_size_mb = round(os.path.getsize(item["path"]) / (1024 * 1024), 3)
        except Exception:
            file_size_mb = 0.0
            
        # Log to processing_history
        try:
            log_extraction_result_to_db(
                file_name=item["name"],
                file_path=item["path"],
                file_size_mb=file_size_mb,
                sha256="",
                status="skipped",
                pipeline="unknown",
                pdf_type="unknown",
                is_valid_pdf=True,
                error_msg="Skipped due to batch cancellation"
            )
        except Exception as e:
            print(f"[ERROR] Failed to log skipped file to history: {e}")
            
        # Log to file_performance
        try:
            from src.database.performance_monitor import get_device_id
            insert_file_performance(
                device_id=get_device_id(),
                file_name=item["name"],
                sample_id="N/A",
                report_number="N/A",
                classification=item["type"],
                start_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                end_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                validation_time=0.0,
                ocr_time=0.0,
                extraction_time=0.0,
                total_time=0.0,
                retry_count=0,
                status="SKIPPED",
                success="SKIPPED",
                batch_id=item["batch_id"]
            )
        except Exception as e:
            print(f"[ERROR] Failed to log skipped file to performance: {e}")

    def _run_queue_loop(self, items_to_run, max_workers):
        total_items = len(items_to_run)
        completed_count = 0
        skipped_count = 0
        failed_count = 0
        
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        
        def process_item_task(item):
            # Check pause state before starting
            self.pause_event.wait()
            if self.cancel_requested:
                if item["status"] != STATE_SKIPPED:
                    self._update_item_state(item, STATE_SKIPPED, error_msg="Skipped due to batch cancellation")
                    self._log_skipped_file(item)
                return "skipped"
                
            self._update_item_state(item, STATE_PROCESSING)
            self.trigger_callback(item["name"], "Extracting Parameters", 0.0)
            
            try:
                # Sequential retry loop for this specific task
                max_retries = self.config_manager.get_val("performance_config", "retry_count", 3)
                success = False
                result = None
                
                for attempt in range(max_retries + 1):
                    # Check pause/cancel state in retry loop
                    self.pause_event.wait()
                    if self.cancel_requested:
                        if item["status"] != STATE_SKIPPED:
                            self._update_item_state(item, STATE_SKIPPED, error_msg="Skipped due to batch cancellation")
                            self._log_skipped_file(item)
                        return "skipped"
                        
                    if attempt > 0:
                        self._update_item_state(item, STATE_RETRYING, retry_count=attempt)
                        self.trigger_callback(item["name"], f"Retrying Attempt {attempt}...", 0.0)
                        time.sleep(1.0)
                        
                    try:
                        # Call LIMS core pipeline router
                        from src.validation.processing_router import route_pdf
                        result = route_pdf(item["path"], current_index=1, total_files=1, batch_id=item["batch_id"], retry_count=attempt)
                        status = result.get("status", "failed")
                        if status == "success":
                            success = True
                            break
                    except Exception as ex:
                        from src.validation.error_handler import error_handler
                        err_res = error_handler.handle_exception(item["name"], ex, stage="pipeline_router")
                        if not err_res.get("is_skipped"):
                            # Normal crash, retry next
                            continue
                        else:
                            # Skipped (e.g. memory limit exceeded), do not retry
                            result = err_res
                            break
                            
                # Calculate details for logging
                file_size_mb = 0.0
                try:
                    if os.path.exists(item["path"]):
                        file_size_mb = round(os.path.getsize(item["path"]) / (1024 * 1024), 3)
                except Exception:
                    pass

                # Try to get validation details
                validation_result = result.get("validation_result", {}) if result else {}
                sha256_hash = validation_result.get("sha256", "")
                pdf_type = validation_result.get("pdf_type", item["type"].lower() + "_pdf")
                is_valid = validation_result.get("is_valid_pdf", True)

                # Store the validation/processing result directly on the item dict reference
                item["validation_result"] = validation_result
                item["processing_result"] = result.get("processing_result", {}) if result else {}
                item["pipeline"] = result.get("pipeline", "unknown") if result else "unknown"

                if success:
                    is_skipped = result.get("processing_result", {}).get("skipped", False)
                    if is_skipped:
                        self._update_item_state(item, STATE_SKIPPED, error_msg="Duplicate PDF detected")
                        log_extraction_result_to_db(
                            file_name=item["name"],
                            file_path=item["path"],
                            file_size_mb=file_size_mb,
                            sha256=sha256_hash,
                            status="skipped",
                            pipeline=result.get("pipeline", item["type"].lower() + "_pipeline"),
                            pdf_type=pdf_type,
                            is_valid_pdf=is_valid,
                            error_msg=None
                        )
                        # Trigger immediate dashboard refresh if active
                        if self.progress_callback and hasattr(self.progress_callback, '__self__'):
                            extract_page = self.progress_callback.__self__
                            if hasattr(extract_page, 'controller') and extract_page.controller:
                                parent_app = extract_page.controller
                                parent_app.after(0, parent_app.refresh_dashboard_if_active)
                        return "skipped"
                    else:
                        self._update_item_state(item, STATE_COMPLETED)
                        log_extraction_result_to_db(
                            file_name=item["name"],
                            file_path=item["path"],
                            file_size_mb=file_size_mb,
                            sha256=sha256_hash,
                            status="success",
                            pipeline=result.get("pipeline", item["type"].lower() + "_pipeline"),
                            pdf_type=pdf_type,
                            is_valid_pdf=is_valid,
                            error_msg=None
                        )
                        # Trigger immediate dashboard refresh if active
                        if self.progress_callback and hasattr(self.progress_callback, '__self__'):
                            extract_page = self.progress_callback.__self__
                            if hasattr(extract_page, 'controller') and extract_page.controller:
                                parent_app = extract_page.controller
                                parent_app.after(0, parent_app.refresh_dashboard_if_active)
                        return "completed"
                else:
                    reason = result.get("reason", "pipeline_failure") if result else "unknown"
                    error_msg = result.get("error_msg", "Extraction timed out or failed.") if result else "Failed after retries."
                    self._update_item_state(item, STATE_FAILED, error_msg=error_msg)
                    log_extraction_result_to_db(
                        file_name=item["name"],
                        file_path=item["path"],
                        file_size_mb=file_size_mb,
                        sha256=sha256_hash,
                        status="failed",
                        pipeline="unknown",
                        pdf_type=pdf_type,
                        is_valid_pdf=is_valid,
                        error_msg=error_msg
                    )
                    return "failed"
                    
            except Exception as e:
                from src.validation.error_handler import error_handler
                err_res = error_handler.handle_exception(item["name"], e, stage="worker_task")
                self._update_item_state(item, STATE_FAILED, error_msg=str(e))
                log_extraction_result_to_db(
                    file_name=item["name"],
                    file_path=item["path"],
                    file_size_mb=0.0,
                    sha256="",
                    status="failed",
                    pipeline="unknown",
                    pdf_type="unknown",
                    is_valid_pdf=False,
                    error_msg=str(e)
                )
                return "failed"

        # Submit tasks to the executor
        futures = {self.executor.submit(process_item_task, item): item for item in items_to_run}
        self.active_futures = list(futures.keys())
        
        for future in concurrent_futures_as_completed(self.active_futures):
            item = futures[future]
            try:
                res = future.result()
                if res == "completed":
                    completed_count += 1
                elif res == "skipped":
                    skipped_count += 1
                else:
                    failed_count += 1
            except Exception as e:
                failed_count += 1
                self._update_item_state(item, STATE_FAILED, error_msg=str(e))
                
            # Trigger progress bar callback
            done_cnt = completed_count + skipped_count + failed_count
            pct = done_cnt / total_items
            self.trigger_callback(item["name"], "Progress Update", pct)
            
        # Clean up executor
        self.executor.shutdown(wait=True)
        
        # Mark and log any remaining unstarted queue items as skipped
        for item in self.queue:
            if item["status"] == STATE_QUEUED:
                self._update_item_state(item, STATE_SKIPPED, error_msg="Skipped due to batch cancellation")
                self._log_skipped_file(item)

        with self._lock:
            self.is_running = False
            # Check if all files completed successfully
            all_done = all(i["status"] in [STATE_COMPLETED, STATE_SKIPPED, STATE_FAILED] for i in self.queue)
            
            # Cached batch ID since it is cleared below
            batch_id_to_aggregate = self.active_batch_id or getattr(self, "last_active_batch_id", None)
            
            if self.cancel_requested:
                self.state = "STOPPED"
            elif all_done:
                self.state = "COMPLETED"
            else:
                self.state = "FAILED"
                
            if all_done and not self.cancel_requested:
                # Clear active session from DB on complete batch success
                clear_session(self.session_id)
                self.session_id = None
                self.last_active_batch_id = self.active_batch_id
                self.active_batch_id = None
                print(f"[DEBUG BATCH] Session cleared. Cached last batch ID: {self.last_active_batch_id}")
                
                # Trigger summary popup on main GUI thread safely
                if self.progress_callback and hasattr(self.progress_callback, '__self__'):
                    extract_page = self.progress_callback.__self__
                    if hasattr(extract_page, 'controller') and extract_page.controller:
                        parent_app = extract_page.controller
                        parent_app.after(500, parent_app.show_processing_summary)
            
            # Aggregate WQAP batch execution analytics (use last active batch ID)
            if batch_id_to_aggregate:
                try:
                    from src.database.performance_monitor import aggregate_batch_performance
                    aggregate_batch_performance(batch_id_to_aggregate, batch_status=self.state)
                except Exception as ae:
                    print(f"[ERROR] Failed to aggregate batch performance: {ae}")

            # Trigger sequential report generation (runs in this coordinator thread after executor has shut down)
            try:
                from src.report_generation.report_updater import update_batch_outputs_and_reports
                queue_copy = list(self.queue)
                update_batch_outputs_and_reports(queue_copy)
            except Exception as re:
                print(f"[ERROR] Sequential report generation failed: {re}")
                
            log_application_message(f"Batch run loop finished. Completed: {completed_count}, Skipped: {skipped_count}, Failed: {failed_count}")
            self.trigger_callback(None, "Finished", 1.0)

    def _update_item_state(self, item, status, error_msg=None, retry_count=None):
        item["status"] = status
        if error_msg:
            item["error_msg"] = error_msg
        if retry_count is not None:
            item["retry_count"] = retry_count
            
        save_session_file(
            self.session_id,
            item["name"],
            item["path"],
            item["type"],
            status,
            error_msg=item["error_msg"],
            retry_count=item["retry_count"],
            batch_id=item["batch_id"]
        )

# Helper function to mimic concurrent.futures.as_completed since we can't import concurrent.futures directly inside loops cleanly sometimes
def concurrent_futures_as_completed(futures):
    import concurrent.futures
    return concurrent.futures.as_completed(futures)

# Global Instance
queue_processor = LIMSQueueProcessor()
