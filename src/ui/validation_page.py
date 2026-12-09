# src/ui/validate_page.py
import os
import sys
import subprocess
import threading
from tkinter import messagebox
import customtkinter as ctk
from src.ui.theme import *
from src.config.config_manager import ConfigManager

class ValidatePage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.config_manager = ConfigManager()
        
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Section Header
        lbl = ctk.CTkLabel(
            self, 
            text="🛡️ Step 2: Validate & Classify PDF Inputs", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        lbl.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 10))
        
        # Actions bar
        box = ctk.CTkFrame(self, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        box.grid(row=1, column=0, sticky="ew", padx=10, pady=10)
        
        desc = ctk.CTkLabel(
            box, 
            text="🔍 Run true/false PDF routing to classify documents into Saved PDF and Printed PDF pipelines.", 
            font=FONT_LABEL,
            text_color=COLOR_TEXT
        )
        desc.pack(side="left", padx=25, pady=25)
        
        btn_frame = ctk.CTkFrame(box, fg_color="transparent")
        btn_frame.pack(side="right", padx=25, pady=15)
        
        btn_validate = ctk.CTkButton(
            btn_frame,
            text="Run PDF Validation",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_SECONDARY,
            height=36,
            corner_radius=6,
            command=self.run_manual_validation
        )
        btn_validate.pack(side="left", padx=5)
        
        btn_open_excel = ctk.CTkButton(
            btn_frame,
            text="📊 Open Validation Excel",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_SUCCESS,
            hover_color="#218838",
            height=36,
            corner_radius=6,
            command=self.open_process_array_excel
        )
        btn_open_excel.pack(side="left", padx=5)
        
        # Validation Reports Table Frame
        reports_frame = ctk.CTkFrame(self, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        reports_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=(10, 10))
        reports_frame.grid_rowconfigure(1, weight=1)
        reports_frame.grid_columnconfigure(0, weight=1)
        
        r_title = ctk.CTkLabel(
            reports_frame, 
            text="📊 PDF Validation Report (Classification Status)", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        r_title.grid(row=0, column=0, sticky="w", padx=20, pady=15)
        
        # Scrollable table container
        table_container = ctk.CTkScrollableFrame(reports_frame, fg_color="transparent")
        table_container.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        table_container.grid_columnconfigure(0, weight=1)
        
        # Headers frame
        headers = ["PDF Name", "Classification Type", "Processing State"]
        header_row = ctk.CTkFrame(table_container, fg_color="#EEF2F6", height=32, corner_radius=4)
        header_row.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        header_row.grid_columnconfigure((0, 1, 2), weight=1, uniform="col")
        
        for col_idx, h_text in enumerate(headers):
            h_lbl = ctk.CTkLabel(
                header_row, 
                text=h_text, 
                font=FONT_LABEL_BOLD,
                text_color=COLOR_PRIMARY
            )
            h_lbl.grid(row=0, column=col_idx, padx=12, pady=4, sticky="w")
            
        validated_files = self.get_validated_files()
        if not validated_files:
            empty_lbl = ctk.CTkLabel(
                table_container, 
                text="No files validated yet. Click 'Run PDF Validation' above to process the queue.", 
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=COLOR_MUTED
            )
            empty_lbl.grid(row=1, column=0, pady=40)
        else:
            for row_idx, f_info in enumerate(validated_files, start=1):
                row_bg = "#FFFFFF" if row_idx % 2 == 0 else "#F8FAFC"
                row_frame = ctk.CTkFrame(table_container, fg_color=row_bg, height=32, corner_radius=0)
                row_frame.grid(row=row_idx, column=0, sticky="ew", pady=1)
                row_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="col")
                
                name_lbl = ctk.CTkLabel(row_frame, text=f_info["name"], font=FONT_LABEL, text_color=COLOR_TEXT)
                name_lbl.grid(row=0, column=0, padx=12, pady=4, sticky="w")
                
                type_color = COLOR_SECONDARY if f_info["type"] == "Saved PDF" else (COLOR_FAILURE if f_info["type"] == "Printed PDF" else COLOR_WARNING)
                type_lbl = ctk.CTkLabel(row_frame, text=f_info["type"], font=FONT_LABEL_BOLD, text_color=type_color)
                type_lbl.grid(row=0, column=1, padx=12, pady=4, sticky="w")
                
                status_color = COLOR_SUCCESS if "Approved" in f_info["status"] else COLOR_FAILURE
                status_lbl = ctk.CTkLabel(row_frame, text=f_info["status"], font=FONT_LABEL, text_color=status_color)
                status_lbl.grid(row=0, column=2, padx=12, pady=4, sticky="w")

    def get_validated_files(self):
        true_dir = self.config_manager.get_val("paths", "true_pdf_dir", "data/valid_pdfs")
        digital_dir = os.path.join(true_dir, "save_as_pdfs")
        scanned_dir = os.path.join(true_dir, "print_to_pdfs")
        false_pdf_dir = self.config_manager.get_val("paths", "false_pdf_dir", "data/false_pdfs")
        
        files = []
        if os.path.exists(digital_dir):
            for f in os.listdir(digital_dir):
                if f.lower().endswith(".pdf"):
                    clean_name = os.path.splitext(f)[0]
                    final_json = os.path.join("processed_data", "json", clean_name, "consolidated_report.json")
                    old_final_json = os.path.join("outputs", "json", clean_name, "final_report.json")
                    if not os.path.exists(final_json) and not os.path.exists(old_final_json):
                        files.append({"name": f, "type": "Saved PDF", "status": "Approved - Awaiting Extraction"})
        if os.path.exists(scanned_dir):
            for f in os.listdir(scanned_dir):
                if f.lower().endswith(".pdf"):
                    clean_name = os.path.splitext(f)[0]
                    final_json = os.path.join("processed_data", "json", clean_name, "consolidated_report.json")
                    old_final_json = os.path.join("outputs", "json", clean_name, "final_report.json")
                    if not os.path.exists(final_json) and not os.path.exists(old_final_json):
                        files.append({"name": f, "type": "Printed PDF", "status": "Approved - Awaiting Extraction"})
        if os.path.exists(false_pdf_dir):
            for f in os.listdir(false_pdf_dir):
                if f.lower().endswith(".pdf"):
                    files.append({"name": f, "type": "Invalid/False", "status": "Rejected - Incompatible PDF"})
        return files

    def open_process_array_excel(self):
        process_array_path = self.config_manager.get_val("paths", "process_array_path", "reports/pdf_metadata/ProcessedFileMetadata_Master.xlsx")
        path = os.path.abspath(process_array_path)
        
        # Fallback to regular path if master does not exist
        if not os.path.exists(path):
            path = os.path.abspath(process_array_path)
            
        if os.path.exists(path):
            try:
                if sys.platform == "win32":
                    os.startfile(path)
                else:
                    subprocess.run(["open", path])
            except Exception as e:
                messagebox.showerror("Error", f"Failed to open validation Excel: {e}")
        else:
            messagebox.showwarning("Warning", "Validation Excel report has not been generated yet. Please run PDF validation first!")

    def run_manual_validation(self):
        def worker():
            from src.report_generation.report_updater import set_validation_report_generated
            from datetime import datetime
            set_validation_report_generated(False)
            
            validation_batch_id = datetime.now().strftime("IBWQAP-%d%m%YH%H%M%S")
            self.controller.append_live_log(f"Starting manual input validation (Batch ID: {validation_batch_id})...")
            self.controller.indicator_color.configure(text_color=COLOR_WARNING)
            self.controller.indicator_text.configure(text="VALIDATING INPUTS...")
            
            raw_dir = self.config_manager.get_val("paths", "uploads_dir", "data/input_pdfs")
            os.makedirs(raw_dir, exist_ok=True)
            files = [f for f in os.listdir(raw_dir) if f.lower().endswith(".pdf")]
            
            if not files:
                self.controller.append_live_log(f"No PDFs found in the Ingestion Queue ({raw_dir}/).")
                self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
                self.controller.indicator_text.configure(text="SYSTEM READY")
                self.after(0, lambda: messagebox.showinfo("Validation", "No PDFs found in the Ingestion Queue."))
                return
            
            from src.validation.file_validator import validate_pdf, move_file
            from src.report_generation.report_updater import update_outputs_and_reports
            
            true_dir = self.config_manager.get_val("paths", "true_pdf_dir", "data/valid_pdfs")
            digital_dir = os.path.join(true_dir, "save_as_pdfs")
            scanned_dir = os.path.join(true_dir, "print_to_pdfs")
            false_pdf_dir = self.config_manager.get_val("paths", "false_pdf_dir", "data/false_pdfs")
            
            os.makedirs(digital_dir, exist_ok=True)
            os.makedirs(scanned_dir, exist_ok=True)
            os.makedirs(false_pdf_dir, exist_ok=True) 
            
            validated_count = 0
            false_count = 0
            duplicate_count = 0
            
            for file_name in files:
                pdf_path = os.path.join(raw_dir, file_name)
                self.controller.append_live_log(f"Validating file: {file_name}...")
                
                try:
                    result = validate_pdf(pdf_path)
                    is_valid = result.get("is_valid_pdf", False)
                    pdf_type = result.get("pdf_type", "unknown")
                    file_hash = result.get("sha256")
                    
                    is_duplicate = False
                    if is_valid and file_hash:
                        try:
                            from src.database.database_manager import check_duplicate_by_hash
                            dup_record = check_duplicate_by_hash(file_hash)
                            if dup_record:
                                from src.validation.processing_router import check_is_partially_extracted
                                is_partial = check_is_partially_extracted(dup_record.get("file_name", ""))
                                if not is_partial:
                                    is_duplicate = True
                                else:
                                    print(f"Bypassing duplicate skip for partially extracted file: {file_name}")
                        except Exception as de:
                            print(f"Error checking duplicate: {de}")
                    
                    if not is_valid:
                        move_file(pdf_path, false_pdf_dir)
                        self.controller.append_live_log(f"❌ Rejected False PDF: {file_name} -> moved to {false_pdf_dir}/")
                        false_count += 1
                    elif is_duplicate:
                        duplicate_dir = os.path.join("data", "duplicate_pdfs")
                        os.makedirs(duplicate_dir, exist_ok=True)
                        move_file(pdf_path, duplicate_dir)
                        self.controller.append_live_log(f"⚠️ Duplicate PDF Detected: {file_name} -> moved to duplicate folder.")
                        
                        # Store duplicate event in database
                        try:
                            from src.database.database_manager import insert_duplicate_file, get_original_batch_id
                            moved_path = os.path.join(duplicate_dir, file_name)
                            if not os.path.exists(moved_path):
                                name, ext = os.path.splitext(file_name)
                                for f in os.listdir(duplicate_dir):
                                    if f.startswith(name) and f.endswith(ext):
                                        moved_path = os.path.join(duplicate_dir, f)
                            orig_file_name = dup_record.get("file_name") if dup_record else file_name
                            orig_batch_id = get_original_batch_id(orig_file_name)
                            insert_duplicate_file(
                                file_name=file_name,
                                file_hash=file_hash,
                                original_batch_id=orig_batch_id,
                                original_file_name=orig_file_name,
                                duplicate_reason="Exact Duplicate (SHA256 Match)",
                                duplicate_path=moved_path
                            )
                        except Exception as d_err:
                            print(f"Error logging duplicate database entry: {d_err}")
                        
                        # Trigger system alert popup and log to notification database
                        from src.validation.notification_manager import notification_manager
                        notification_manager.log_notification(
                            notify_type="WARNING",
                            title="⚠ Duplicate File Detected",
                            message=f"The uploaded file {file_name} has already been processed.",
                            cause="Content signature (SHA256) matches a successfully completed report.",
                            action="Moved to Duplicate Folder data/duplicate_pdfs/",
                            show_popup=True
                        )
                        notification_manager.log_notification(
                            notify_type="SUCCESS",
                            title="✓ Duplicate File Moved",
                            message=f"Successfully moved duplicate {file_name} to duplicate storage folder."
                        )
                        
                        # Update validation result details
                        result["is_duplicate"] = True
                        result["allowed_for_pipeline"] = False
                        
                        duplicate_count += 1
                    else:
                        # validation may set `processing_pipeline` (preferred) or `pdf_type` (legacy).
                        pipeline = result.get("processing_pipeline") or result.get("extraction_mode")
                        # Route to digital if pipeline explicitly indicates digital, or pdf_type is save_as_pdf
                        if pipeline == "digital_pipeline" or result.get("pdf_type") == "save_as_pdf" or pipeline == "digital":
                            move_file(pdf_path, digital_dir)
                            self.controller.append_live_log(f"✅ Approved Saved PDF: {file_name} -> moved to {digital_dir}/")
                        else:
                            move_file(pdf_path, scanned_dir)
                            self.controller.append_live_log(f"✅ Approved Printed PDF: {file_name} -> moved to {scanned_dir}/")
                        validated_count += 1
                        
                    update_outputs_and_reports(file_name, result, regenerate_master=False, batch_id=validation_batch_id)
                    
                except Exception as ex:
                    self.controller.append_live_log(f"⚠️ Error validating {file_name}: {ex}")
                    
            self.controller.append_live_log(f"Validation completed. Approved: {validated_count}, Rejected: {false_count}, Duplicates: {duplicate_count}.")
            self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
            self.controller.indicator_text.configure(text="SYSTEM READY")
            
            def ask_to_open_excel():
                ans = messagebox.askyesno(
                    "Validation Complete", 
                    f"Validation finished!\nApproved: {validated_count}\nRejected: {false_count}\nDuplicates: {duplicate_count}\n\nWould you like to open the PDF Validation Excel report now?"
                )
                if ans:
                    self.open_process_array_excel()
                self.controller.switch_panel("Validate Inputs")
                
            self.after(0, ask_to_open_excel)
            
        threading.Thread(target=worker, daemon=True).start()
