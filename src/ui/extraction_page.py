# src/ui/extract_page.py
import os
import time
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from src.ui.theme import *
from src.config.config_manager import ConfigManager
from src.automation.processing_queue import queue_processor, STATE_QUEUED, STATE_PROCESSING, STATE_COMPLETED, STATE_FAILED, STATE_SKIPPED, STATE_CANCELLED, STATE_RETRYING
from src.database.database_manager import get_file_performance
from src.database.performance_monitor import aggregate_batch_performance
from src.utils.time_utils import format_duration

class ExtractPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.config_manager = ConfigManager()
        
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Load historical averages for time predictions
        hist_perf = get_file_performance()
        self.avg_digital_time = 10.0
        self.avg_scanned_time = 45.0
        if hist_perf:
            dig_times = [r["total_time"] for r in hist_perf if r.get("is_digital") == 1 and r.get("success") == 1]
            scan_times = [r["total_time"] for r in hist_perf if r.get("is_digital") == 0 and r.get("success") == 1]
            if dig_times:
                self.avg_digital_time = round(sum(dig_times) / len(dig_times), 1)
            if scan_times:
                self.avg_scanned_time = round(sum(scan_times) / len(scan_times), 1)

        # 1. Section Header
        lbl = ctk.CTkLabel(
            self, 
            text="⚡ Step 3: WQAP Manual Batch Extraction Controller", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        lbl.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 10))
        
        # Get awaiting files
        self.awaiting_files = self.get_awaiting_extraction_files()
        digital_files = [f for f in self.awaiting_files if f["type"] == "Saved PDF"]
        scanned_files = [f for f in self.awaiting_files if f["type"] == "Printed PDF"]
        
        total_dig_est = len(digital_files) * self.avg_digital_time
        total_scan_est = len(scanned_files) * self.avg_scanned_time
        self.total_batch_est = total_dig_est + total_scan_est
        
        # Format helper
        def fmt_est_time(seconds):
            return format_duration(seconds)

        # 2. File Analytics Dashboard Cards
        analytics_frame = ctk.CTkFrame(self, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        analytics_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        analytics_frame.grid_columnconfigure((0, 1, 2), weight=1)
        
        card1 = ctk.CTkFrame(analytics_frame, fg_color="transparent")
        card1.grid(row=0, column=0, padx=15, pady=10, sticky="ew")
        ctk.CTkLabel(card1, text="💻 Saved PDFs Queue", font=FONT_LABEL_BOLD, text_color=COLOR_SECONDARY).pack(anchor="w")
        ctk.CTkLabel(card1, text=f"Total: {len(digital_files)} | Est. Time: {fmt_est_time(total_dig_est)}", font=FONT_CAPTION, text_color=COLOR_MUTED).pack(anchor="w")
        
        card2 = ctk.CTkFrame(analytics_frame, fg_color="transparent")
        card2.grid(row=0, column=1, padx=15, pady=10, sticky="ew")
        ctk.CTkLabel(card2, text="🖨️ Printed PDFs Queue", font=FONT_LABEL_BOLD, text_color=COLOR_FAILURE).pack(anchor="w")
        ctk.CTkLabel(card2, text=f"Total: {len(scanned_files)} | Est. Time: {fmt_est_time(total_scan_est)}", font=FONT_CAPTION, text_color=COLOR_MUTED).pack(anchor="w")
        
        card3 = ctk.CTkFrame(analytics_frame, fg_color="transparent")
        card3.grid(row=0, column=2, padx=15, pady=10, sticky="ew")
        ctk.CTkLabel(card3, text="⌛ Total Ingestion Batch", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).pack(anchor="w")
        ctk.CTkLabel(card3, text=f"Total: {len(self.awaiting_files)} | Est. Time: {fmt_est_time(self.total_batch_est)}", font=FONT_CAPTION, text_color=COLOR_MUTED).pack(anchor="w")

        # 3. Main Split View: Left (Options & Controls), Right (Selectable Files Table)
        split_frame = ctk.CTkFrame(self, fg_color="transparent")
        split_frame.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)
        split_frame.grid_rowconfigure(0, weight=1)
        split_frame.grid_columnconfigure(0, weight=2) # Left side controls
        split_frame.grid_columnconfigure(1, weight=5) # Right side queue table
        
        # Left Panel (Controls & Options)
        ctrl_frame = ctk.CTkFrame(split_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        ctrl_frame.grid(row=0, column=0, sticky="nsew", padx=(5, 5), pady=5)
        
        ctk.CTkLabel(ctrl_frame, text="⚙️ Batch Ingestion Settings", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(10, 5))
        
        # Radio Selector for Modes
        self.extraction_mode_var = tk.StringVar(value="all")
        
        def on_mode_change():
            mode = self.extraction_mode_var.get()
            if mode == "digital":
                for f_info in self.awaiting_files:
                    self.extraction_file_checkbox_vars[f_info["name"]].set(f_info["type"] == "Saved PDF")
            elif mode == "scanned":
                for f_info in self.awaiting_files:
                    self.extraction_file_checkbox_vars[f_info["name"]].set(f_info["type"] == "Printed PDF")
            elif mode == "all":
                for f_info in self.awaiting_files:
                    self.extraction_file_checkbox_vars[f_info["name"]].set(True)
            elif mode == "none":
                for f_info in self.awaiting_files:
                    self.extraction_file_checkbox_vars[f_info["name"]].set(False)
        
        modes = [
            ("Run Saved PDFs Only", "digital"),
            ("Run Printed PDFs Only", "scanned"),
            ("Run All Awaiting PDFs", "all"),
            ("Custom PDF Checkbox Selection", "custom")
        ]
        
        for text, val in modes:
            r = ctk.CTkRadioButton(
                ctrl_frame,
                text=text,
                value=val,
                variable=self.extraction_mode_var,
                font=FONT_LABEL_BOLD,
                fg_color=COLOR_PRIMARY,
                border_color=COLOR_BORDER,
                command=on_mode_change
            )
            r.pack(anchor="w", padx=30, pady=3)
            
        # Divider
        ctk.CTkFrame(ctrl_frame, height=2, fg_color=COLOR_BORDER).pack(fill="x", padx=20, pady=8)
        
        # Start & Execution buttons
        btn_frame = ctk.CTkFrame(ctrl_frame, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=5)
        
        self.btn_start_extract = ctk.CTkButton(
            btn_frame,
            text="▶ Start Extraction",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_SECONDARY,
            height=36,
            corner_radius=6,
            command=self.trigger_extraction_run
        )
        
        self.btn_pause_extract = ctk.CTkButton(
            btn_frame,
            text="⏸ Pause Batch",
            font=FONT_LABEL,
            fg_color=COLOR_WARNING,
            hover_color="#D99E15",
            height=32,
            corner_radius=6,
            state="disabled",
            command=self.pause_extraction
        )
        
        self.btn_resume_extract = ctk.CTkButton(
            btn_frame,
            text="⏯ Resume Batch",
            font=FONT_LABEL,
            fg_color=COLOR_SUCCESS,
            hover_color="#218838",
            height=32,
            corner_radius=6,
            state="disabled",
            command=self.resume_extraction
        )
        
        self.btn_stop_extract = ctk.CTkButton(
            btn_frame,
            text="⏹ Stop Batch",
            font=FONT_LABEL,
            fg_color=COLOR_FAILURE,
            hover_color="#C9302C",
            height=32,
            corner_radius=6,
            state="disabled",
            command=self.stop_extraction
        )
 
        self.btn_restart_extract = ctk.CTkButton(
            btn_frame,
            text="🔁 Restart Batch",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_SECONDARY,
            height=36,
            corner_radius=6,
            command=self.restart_stopped_batch
        )
        
        self.btn_retry_failed = ctk.CTkButton(
            btn_frame,
            text="🔄 Retry Failed PDFs",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_SIDEBAR,
            hover_color="#D1D9E6",
            text_color=COLOR_TEXT,
            height=32,
            corner_radius=6,
            command=self.retry_failed_extraction_files
        )

        # Right Panel (Selectable Table)
        queue_table_frame = ctk.CTkFrame(split_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        queue_table_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 5), pady=5)
        queue_table_frame.grid_rowconfigure(1, weight=1)
        queue_table_frame.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(queue_table_frame, text="📋 Selectable Ingestion Queue", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=20, pady=10)
        
        scroll = ctk.CTkScrollableFrame(queue_table_frame, fg_color="transparent")
        scroll.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        scroll.grid_columnconfigure(0, weight=1)
        
        # Headers
        headers_frame = ctk.CTkFrame(scroll, fg_color="#EEF2F6", height=30, corner_radius=4)
        headers_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        headers_frame.grid_columnconfigure(0, weight=3, uniform="col")
        headers_frame.grid_columnconfigure(1, weight=1, uniform="col")
        headers_frame.grid_columnconfigure(2, weight=1, uniform="col")
        
        ctk.CTkLabel(headers_frame, text="  Select / PDF Name", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=10)
        ctk.CTkLabel(headers_frame, text="PDF Classification", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=1, sticky="w", padx=10)
        ctk.CTkLabel(headers_frame, text="Est. Processing", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=2, sticky="w", padx=10)
        
        self.extraction_file_checkbox_vars = {}
        
        if not self.awaiting_files:
            empty = ctk.CTkLabel(scroll, text="No unextracted PDFs in WQAP queue.\nUpload & Validate raw PDFs first.", font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"), text_color=COLOR_MUTED)
            empty.grid(row=1, column=0, pady=50)
        else:
            for idx, f_info in enumerate(self.awaiting_files, start=1):
                row_bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
                row_frame = ctk.CTkFrame(scroll, fg_color=row_bg, height=32, corner_radius=0)
                row_frame.grid(row=idx, column=0, sticky="ew", pady=1)
                row_frame.grid_columnconfigure(0, weight=3, uniform="col")
                row_frame.grid_columnconfigure(1, weight=1, uniform="col")
                row_frame.grid_columnconfigure(2, weight=1, uniform="col")
                
                var = tk.BooleanVar(value=True)
                self.extraction_file_checkbox_vars[f_info["name"]] = var
                
                chk = ctk.CTkCheckBox(
                    row_frame,
                    text=f_info["name"],
                    variable=var,
                    font=FONT_LABEL,
                    text_color=COLOR_TEXT,
                    fg_color=COLOR_PRIMARY,
                    border_color=COLOR_BORDER,
                    command=lambda: self.extraction_mode_var.set("custom")
                )
                chk.grid(row=0, column=0, sticky="w", padx=10, pady=4)
                
                type_color = COLOR_SECONDARY if f_info["type"] == "Saved PDF" else COLOR_FAILURE
                type_lbl = ctk.CTkLabel(row_frame, text=f_info["type"], font=FONT_LABEL_BOLD, text_color=type_color)
                type_lbl.grid(row=0, column=1, sticky="w", padx=10, pady=4)
                
                est_sec = self.avg_digital_time if f_info["type"] == "Saved PDF" else self.avg_scanned_time
                est_lbl = ctk.CTkLabel(row_frame, text=fmt_est_time(est_sec), font=FONT_LABEL, text_color=COLOR_MUTED)
                est_lbl.grid(row=0, column=2, sticky="w", padx=10, pady=4)

        # 4. Progress Status Panel (Hidden initially)
        self.progress_panel = ctk.CTkFrame(self, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        self.progress_panel.grid_columnconfigure((0, 1, 2, 3), weight=1)
        
        # Col 0: Batch ID & State
        self.batch_id_lbl = ctk.CTkLabel(self.progress_panel, text="Batch ID: N/A", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        self.batch_id_lbl.grid(row=0, column=0, sticky="w", padx=20, pady=(15, 5))
        self.batch_status_lbl = ctk.CTkLabel(self.progress_panel, text="Status: INACTIVE", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED)
        self.batch_status_lbl.grid(row=1, column=0, sticky="w", padx=20, pady=(5, 15))
        
        # Col 1: File Counts
        self.files_counts_frame = ctk.CTkFrame(self.progress_panel, fg_color="transparent")
        self.files_counts_frame.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=20, pady=10)
        self.total_count_lbl = ctk.CTkLabel(self.files_counts_frame, text="📋 Total PDFs: 0", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        self.total_count_lbl.pack(anchor="w") 
        
        self.batch_size_note_lbl = ctk.CTkLabel(
            self.files_counts_frame, 
            text="(Default batch size is 10. After processing 1 batch, click 'Start Extraction' again for other batches.)", 
            font=ctk.CTkFont(family="Segoe UI", size=9, slant="italic"), 
            text_color=COLOR_MUTED,
            justify="left",
            wraplength=220
        )
        self.batch_size_note_lbl.pack(anchor="w", pady=(2, 6))
        
        self.success_count_lbl = ctk.CTkLabel(self.files_counts_frame, text="✓ Successful PDFs: 0", font=FONT_LABEL_BOLD, text_color=COLOR_SUCCESS)
        self.success_count_lbl.pack(anchor="w")
        self.failed_count_lbl = ctk.CTkLabel(self.files_counts_frame, text="✗ Failed PDFs: 0", font=FONT_LABEL_BOLD, text_color=COLOR_FAILURE)
        self.failed_count_lbl.pack(anchor="w")
        self.skipped_count_lbl = ctk.CTkLabel(self.files_counts_frame, text="⊘ Skipped PDFs: 0", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED)
        self.skipped_count_lbl.pack(anchor="w")
        
        # Col 2: Current PDFs
        self.current_file_lbl = ctk.CTkLabel(self.progress_panel, text="Current PDFs:\nNone", font=FONT_LABEL, text_color=COLOR_TEXT, justify="left")
        self.current_file_lbl.grid(row=0, column=2, rowspan=2, sticky="w", padx=20, pady=10)
        
        # Col 3: Timing
        self.timing_frame = ctk.CTkFrame(self.progress_panel, fg_color="transparent")
        self.timing_frame.grid(row=0, column=3, rowspan=2, sticky="nsew", padx=20, pady=10)
        self.elapsed_time_lbl = ctk.CTkLabel(self.timing_frame, text="Elapsed Time: 00:00:00", font=FONT_LABEL, text_color=COLOR_TEXT)
        self.elapsed_time_lbl.pack(anchor="w")
        self.remaining_time_lbl = ctk.CTkLabel(self.timing_frame, text="Remaining: Calculating...", font=FONT_LABEL, text_color=COLOR_MUTED)
        self.remaining_time_lbl.pack(anchor="w")
        
        # Row 2: Progress Bar (span 4 cols)
        self.extract_progress_bar = ctk.CTkProgressBar(self.progress_panel, fg_color=COLOR_BORDER, progress_color=COLOR_PRIMARY, height=10)
        self.extract_progress_bar.set(0)
        self.extract_progress_bar.grid(row=2, column=0, columnspan=4, sticky="ew", padx=20, pady=(5, 5))
        
        # Row 3: Progress percentage
        self.extract_progress_pct_lbl = ctk.CTkLabel(self.progress_panel, text="0%", font=FONT_CAPTION_BOLD, text_color=COLOR_PRIMARY)
        self.extract_progress_pct_lbl.grid(row=3, column=0, columnspan=4, pady=(0, 15))

        # Check if queue_processor is currently active (recovery loop)
        if queue_processor.is_running:
            self.show_progress_panel()
            queue_processor.register_progress_callback(self.on_progress_update)
            self.update_control_buttons(queue_processor.state)
            self.batch_start_time = time.time()
            self.update_elapsed_time_loop()
        else:
            self.progress_panel.grid_forget()
            if queue_processor.session_id:
                self.update_control_buttons("stopped")
            else:
                self.update_control_buttons("idle")

    def show_progress_panel(self):
        self.progress_panel.grid(row=3, column=0, sticky="ew", padx=10, pady=10)

    def get_awaiting_extraction_files(self):
        true_dir = self.config_manager.get_val("paths", "true_pdf_dir", "data/valid_pdfs")
        digital_dir = os.path.join(true_dir, "save_as_pdfs")
        scanned_dir = os.path.join(true_dir, "print_to_pdfs")
        
        files = []
        if os.path.exists(digital_dir):
            for f in os.listdir(digital_dir):
                if f.lower().endswith(".pdf"):
                    clean_name = os.path.splitext(f)[0]
                    final_json = os.path.join("processed_data", "json", clean_name, "consolidated_report.json")
                    old_final_json = os.path.join("outputs", "json", clean_name, "final_report.json")
                    if not os.path.exists(final_json) and not os.path.exists(old_final_json):
                        files.append({"name": f, "type": "Saved PDF", "path": os.path.join(digital_dir, f)})
        if os.path.exists(scanned_dir):
            for f in os.listdir(scanned_dir):
                if f.lower().endswith(".pdf"):
                    clean_name = os.path.splitext(f)[0]
                    final_json = os.path.join("processed_data", "json", clean_name, "consolidated_report.json")
                    old_final_json = os.path.join("outputs", "json", clean_name, "final_report.json")
                    if not os.path.exists(final_json) and not os.path.exists(old_final_json):
                        files.append({"name": f, "type": "Printed PDF", "path": os.path.join(scanned_dir, f)})
        return files

    def update_control_buttons(self, state):
        # Forget all buttons in the control box first
        self.btn_start_extract.pack_forget()
        self.btn_pause_extract.pack_forget()
        self.btn_resume_extract.pack_forget()
        self.btn_stop_extract.pack_forget()
        self.btn_retry_failed.pack_forget()
        self.btn_restart_extract.pack_forget()
        
        state = state.upper()
        if state == "RUNNING":
            self.btn_pause_extract.configure(state="normal")
            self.btn_stop_extract.configure(state="normal")
            
            self.btn_pause_extract.pack(side="left", fill="x", expand=True, padx=(0, 5), pady=4)
            self.btn_stop_extract.pack(side="left", fill="x", expand=True, padx=(5, 0), pady=4)
        elif state == "PAUSED":
            self.btn_resume_extract.configure(state="normal")
            self.btn_stop_extract.configure(state="normal")
            
            self.btn_resume_extract.pack(side="left", fill="x", expand=True, padx=(0, 5), pady=4)
            self.btn_stop_extract.pack(side="left", fill="x", expand=True, padx=(5, 0), pady=4)
        elif state == "STOPPING":
            self.btn_stop_extract.configure(state="disabled")
            self.btn_stop_extract.pack(fill="x", pady=4)
        elif state == "STOPPED":
            self.btn_restart_extract.configure(state="normal")
            self.btn_start_extract.configure(state="normal")
            
            self.btn_restart_extract.pack(side="left", fill="x", expand=True, padx=(0, 5), pady=4)
            self.btn_start_extract.pack(side="left", fill="x", expand=True, padx=(5, 0), pady=4)
        else: # IDLE, COMPLETED, FAILED
            self.btn_start_extract.configure(state="normal")
            self.btn_retry_failed.configure(state="normal")
            
            self.btn_start_extract.pack(side="left", fill="x", expand=True, padx=(0, 5), pady=4)
            self.btn_retry_failed.pack(side="left", fill="x", expand=True, padx=(5, 0), pady=4)

    def trigger_extraction_run(self):
        selected_files = []
        for f in self.awaiting_files:
            if self.extraction_file_checkbox_vars.get(f["name"]) and self.extraction_file_checkbox_vars[f["name"]].get():
                selected_files.append((f["path"], f["type"]))
                
        if not selected_files:
            messagebox.showinfo("Extraction Inactive", "No files selected for extraction.")
            return
            
        self.show_progress_panel()
        self.update_control_buttons("running")
        
        # Load and run via Queue Processor
        queue_processor.create_session(selected_files)
        queue_processor.register_progress_callback(self.on_progress_update)
        
        self.controller.indicator_color.configure(text_color=COLOR_WARNING)
        self.controller.indicator_text.configure(text="EXTRACTING BATCH...")
        self.controller.append_live_log("WQAP queue batch extraction started.")
        self.batch_start_time = time.time()
        
        # Start elapsed clock loop
        self.update_elapsed_time_loop()
        
        queue_processor.start_processing()

    def pause_extraction(self):
        queue_processor.pause()
        self.update_control_buttons("paused")
        self.batch_status_lbl.configure(text="Status: PAUSED", text_color=COLOR_WARNING)
        self.controller.append_live_log("Batch run execution paused.")

    def resume_extraction(self):
        queue_processor.resume()
        self.update_control_buttons("running")
        self.batch_status_lbl.configure(text="Status: RUNNING", text_color=COLOR_PRIMARY)
        self.controller.append_live_log("Batch run execution resumed.")

    def stop_extraction(self):
        # Count files currently in processing/retrying states before calling cancel
        processing_files = [i["name"] for i in queue_processor.queue if i["status"] in [STATE_PROCESSING, STATE_RETRYING]]
        num_processing = len(processing_files)
        
        queue_processor.cancel()
        self.update_control_buttons("stopping")
        self.batch_status_lbl.configure(text="Status: STOPPING", text_color=COLOR_FAILURE)
        
        if num_processing > 0:
            msg = f"{num_processing} file(s) are already in processing. The batch will stop after completing the processing of those files."
            messagebox.showinfo("Stop Batch", msg)
            self.controller.append_live_log(f"Batch run stop requested. {num_processing} file(s) ({', '.join(processing_files)}) are already in processing and will complete before the batch fully stops.")
        else:
            messagebox.showinfo("Stop Batch", "Batch run stopped by user request.")
            self.controller.append_live_log("Batch run stopped by user request.")

    def retry_failed_extraction_files(self):
        if not self.awaiting_files:
            messagebox.showinfo("Retry Status", "No awaiting PDFs currently found in WQAP queue.")
            return
        self.extraction_mode_var.set("custom")
        for f in self.awaiting_files:
            self.extraction_file_checkbox_vars[f["name"]].set(True)
        messagebox.showinfo("Retry Configured", "All failed/unextracted files in the queue have been selected. Click 'Start Extraction' to run.")

    def restart_stopped_batch(self):
        if queue_processor.state != "STOPPED":
            messagebox.showwarning("Batch Busy", "The batch is not fully stopped yet. Please wait.")
            return
            
        self.show_progress_panel()
        self.update_control_buttons("running")
        self.batch_status_lbl.configure(text="Status: RUNNING", text_color=COLOR_PRIMARY)
        self.controller.indicator_color.configure(text_color=COLOR_WARNING)
        self.controller.indicator_text.configure(text="EXTRACTING BATCH...")
        self.controller.append_live_log("WQAP stopped batch extraction restarted.")
        self.batch_start_time = time.time()
        
        # Start elapsed clock loop
        self.update_elapsed_time_loop()
        
        # Start processing remaining items
        queue_processor.restart_stopped_session()

    def update_elapsed_time_loop(self):
        if queue_processor.is_running:
            # Calculate elapsed time
            elapsed = time.time() - self.batch_start_time
            self.elapsed_time_lbl.configure(text=f"Elapsed Time: {format_duration(elapsed)}")
            # Re-schedule in 1 second
            self.after(1000, self.update_elapsed_time_loop)

    def on_progress_update(self, file_name, stage, pct):
        """Standard thread-safe callback handler for queue updates."""
        self.after(0, lambda: self._safe_progress_update(file_name, stage, pct))

    def _safe_progress_update(self, file_name, stage, pct):
        """Internal main-thread progress updater."""
        try:
            if stage == "Finished":
                self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
                self.controller.indicator_text.configure(text="SYSTEM READY")
                
                qp_state = queue_processor.state.upper()
                self.update_control_buttons(qp_state)
                
                # Automatically refresh the dashboard stats if cached/active and exists
                if "Dashboard" in self.controller.frames:
                    try:
                        dash = self.controller.frames["Dashboard"]
                        if dash.winfo_exists():
                            dash.refresh()
                            print("[DATABASE] Auto-refreshed Dashboard Page statistics.")
                    except Exception as re:
                        print(f"Dashboard auto-refresh failed: {re}")
                
                if qp_state == "STOPPED":
                    # Keep progress panel visible to show stopped counts and batch status
                    self.batch_status_lbl.configure(text="Status: STOPPED", text_color=COLOR_FAILURE)
                    self.remaining_time_lbl.configure(text="Remaining: Stopped")
                    messagebox.showinfo("Batch Stopped", "Batch execution stopped by user. You can click 'Restart Batch' to run the remaining files.")
                else:
                    self.progress_panel.grid_forget()
                    messagebox.showinfo("Batch Complete", "Manual batch extraction completed.")
                    self.controller.switch_panel("Extract Data")
                return
                
            # Query all files currently processing or retrying to show concurrency
            processing_files = [i["name"] for i in queue_processor.queue if i["status"] in [STATE_PROCESSING, STATE_RETRYING]]
            if processing_files:
                self.current_file_lbl.configure(text="Current PDFs:\n" + "\n".join(processing_files))
            else:
                self.current_file_lbl.configure(text="Current PDFs:\nNone")
                
            self.extract_progress_bar.set(pct)
            self.extract_progress_pct_lbl.configure(text=f"{int(pct * 100)}%")
            
            # File counts: completed, failed, skipped, total
            total = len(queue_processor.queue)
            completed = sum(1 for i in queue_processor.queue if i["status"] == STATE_COMPLETED)
            failed = sum(1 for i in queue_processor.queue if i["status"] == STATE_FAILED)
            skipped = sum(1 for i in queue_processor.queue if i["status"] == STATE_SKIPPED)
            
            self.total_count_lbl.configure(text=f"📋 Total PDFs: {total}")
            self.success_count_lbl.configure(text=f"✓ Successful PDFs: {completed}")
            self.failed_count_lbl.configure(text=f"✗ Failed PDFs: {failed}")
            self.skipped_count_lbl.configure(text=f"⊘ Skipped PDFs: {skipped}")
            
            # Update Batch ID & State labels
            self.batch_id_lbl.configure(text=f"Batch ID: {queue_processor.active_batch_id or 'N/A'}")
            self.batch_status_lbl.configure(text=f"Status: {queue_processor.state}")
            
            # Estimate remaining time
            if hasattr(self, 'batch_start_time') and (completed + failed + skipped) > 0:
                elapsed = time.time() - self.batch_start_time
                done_files = completed + failed + skipped
                avg = elapsed / done_files
                rem_files = total - done_files
                est_rem = rem_files * avg
                self.remaining_time_lbl.configure(text=f"Remaining: {format_duration(est_rem)}")
            else:
                self.remaining_time_lbl.configure(text="Remaining: Calculating...")
        except Exception as e:
            print(f"Main thread GUI update skipped: {e}")
