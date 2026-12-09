# src/validation/error_handler.py
import os
import sys
import logging
import traceback
from datetime import datetime
from src.database.database_manager import log_application_message

class LIMSException(Exception):
    """Base exception for all WQAP extraction failures."""
    pass

class PDFCorruptedException(LIMSException):
    """Raised when a PDF file is unreadable or corrupted."""
    pass

class OCRTimeoutException(LIMSException):
    """Raised when OCR or preprocessing takes longer than configured limits."""
    pass

class MemoryThresholdExceededException(LIMSException):
    """Raised when memory consumption exceeds safety thresholds."""
    pass

class OpenCVProcessingException(LIMSException):
    """Raised when OpenCV table/layout cropping fails."""
    pass

class PipelineExecutionException(LIMSException):
    """Raised when general digital or scanned pipeline errors occur."""
    pass

class CentralErrorHandler:
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(CentralErrorHandler, cls).__new__(cls, *args, **kwargs)
            cls._instance._setup_logger()
        return cls._instance
        
    def _setup_logger(self):
        import sys
        if getattr(sys, 'frozen', False):
            self.base_dir = os.path.dirname(sys.executable)
        else:
            self.base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.logs_dir = os.path.join(self.base_dir,"processed_data" ,"logs", "processing_logs")
        os.makedirs(self.logs_dir, exist_ok=True)
        
        self.logger = logging.getLogger("WQAP_Error_Handler")
        self.logger.setLevel(logging.ERROR)
        
        log_file = os.path.join(self.logs_dir, f"errors_{datetime.now().strftime('%Y%m%d')}.log")
        fh = logging.FileHandler(log_file, encoding="utf-8")
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        fh.setFormatter(formatter)
        self.logger.addHandler(fh)

    def handle_exception(self, file_name: str, exception: Exception, stage: str = "unknown") -> dict:
        """Centrally handles, logs, and formats pipeline exceptions.
        
        Returns:
            dict: formatted error status dict suitable for metadata and ui.
        """
        error_type = type(exception).__name__
        tb_str = "".join(traceback.format_exception(type(exception), exception, exception.__traceback__))
        
        # Determine standard category and reason
        if isinstance(exception, PDFCorruptedException):
            category = "pdf_corruption"
            msg = f"PDF file '{file_name}' is corrupted or unreadable."
        elif isinstance(exception, OCRTimeoutException):
            category = "timeout"
            msg = f"OCR engine timed out processing '{file_name}'."
        elif isinstance(exception, MemoryThresholdExceededException):
            category = "memory_threshold_exceeded"
            msg = f"Memory safety threshold exceeded; skipped processing '{file_name}'."
        elif isinstance(exception, OpenCVProcessingException):
            category = "opencv_failure"
            msg = f"OpenCV layout extraction failed on '{file_name}'."
        elif isinstance(exception, PipelineExecutionException):
            category = "pipeline_failure"
            msg = f"Pipeline failure in stage '{stage}' for '{file_name}': {str(exception)}"
        else:
            category = "unexpected_crashes"
            msg = f"Unexpected crash during '{stage}' processing of '{file_name}': {str(exception)}"
            
        # Log to application database
        db_msg = f"[{category.upper()}] File: {file_name} | Stage: {stage} | Err: {str(exception)}"
        log_application_message(db_msg, level="ERROR")
        
        # Log to notification center
        try:
            from src.validation.notification_manager import notification_manager
            notification_manager.log_notification(
                notify_type="ERROR",
                title=f"✗ {category.replace('_', ' ').title()}",
                message=msg,
                cause=f"Stage: {stage} | Error type: {error_type}",
                action="Check laboratory logs or verify PDF document structure."
            )
        except Exception as ne:
            print(f"Failed to log notification from error handler: {ne}")
            
        # Log to file
        self.logger.error(f"File: {file_name}\nStage: {stage}\nError: {msg}\nTraceback:\n{tb_str}\n{'-'*50}")
        
        # Safe console prints
        try:
            print(f"WQAP Error Handler: Captured {error_type} in stage '{stage}': {str(exception)}")
        except Exception:
            pass
            
        return {
            "status": "failed",
            "reason": category,
            "error_msg": str(exception),
            "stage": stage,
            "is_skipped": category in ["memory_threshold_exceeded"]
        }

# Global Instance
error_handler = CentralErrorHandler()
