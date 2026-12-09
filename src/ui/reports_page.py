# src/ui/download_page.py
import os
import sys
import shutil
import subprocess
import threading
from tkinter import filedialog, messagebox
import customtkinter as ctk
from src.ui.theme import *
from src.config.config_manager import ConfigManager

class DownloadPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.config_manager = ConfigManager()
        
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        self.create_widgets()

    def create_widgets(self):
        # Clear existing widgets if refreshing
        for w in self.winfo_children():
            w.destroy()

        # Section Header
        lbl = ctk.CTkLabel(
            self, 
            text="📥 Step 4: Download Extracted WQAP Output PDFs", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        lbl.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 10))

        # Main scrollable container to prevent vertical truncation
        scroll_container = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll_container.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        scroll_container.grid_columnconfigure(0, weight=1)

        # Standard file paths
        process_array_path = self.config_manager.get_val("paths", "process_array_path", "reports/pdf_metadata/ProcessedFileMetadata_Master.xlsx")
        master_pa_path = process_array_path
        master_report_path = self.config_manager.get_val("paths", "excel_report_path", "reports/master_reports/MasterWaterQualityReport.xlsx")
        
        # Get dynamic statuses
        statuses = self.get_statuses()

        # ----------------------------------------------------
        # SECTION 1: STANDARD CONSOLIDATED LIMS EXCEL REPORTS
        # ----------------------------------------------------
        t_frame = ctk.CTkFrame(scroll_container, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        t_frame.pack(fill="x", padx=10, pady=10)
        t_frame.grid_columnconfigure(0, weight=1)
        
        t_label = ctk.CTkLabel(
            t_frame, 
            text="📑 Standard WQAP Excel Reports", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        t_label.pack(anchor="w", padx=20, pady=15)
        standard_reports = [
            ("Water Quality Master Report", master_report_path, statuses["master"][2]),
            ("PDF Metadata Master Report", master_pa_path, statuses["process"][2]),
            ("PDF Processing Performance Report", "reports/performance/pdf_processing/pdf_processing_report.xlsx", statuses["file_perf"][2]),
            ("Batch Processing Performance Report", "reports/performance/batch_processing/batch_processing_report.xlsx", statuses["batch_perf"][2])
        ]
        
        for rep_name, rep_path, exists in standard_reports:
            row_frame = ctk.CTkFrame(t_frame, fg_color="#F8F9FA", height=50, corner_radius=6)
            row_frame.pack(fill="x", padx=20, pady=5)
            
            lbl_name = ctk.CTkLabel(
                row_frame, 
                text=rep_name, 
                font=FONT_LABEL_BOLD,
                text_color=COLOR_TEXT
            )
            lbl_name.pack(side="left", padx=15, pady=12)
            
            lbl_status = ctk.CTkLabel(
                row_frame, 
                text="Available" if exists else "Not Generated Yet", 
                font=FONT_LABEL,
                text_color=COLOR_SUCCESS if exists else COLOR_FAILURE
            )
            lbl_status.pack(side="left", padx=30)
            
            btn_folder = ctk.CTkButton(
                row_frame, 
                text="📂 Open Folder", 
                font=FONT_LABEL,
                width=110, height=30, 
                fg_color=COLOR_SIDEBAR, hover_color="#D1D9E6",
                text_color=COLOR_TEXT,
                corner_radius=6,
                command=lambda path=rep_path: self.open_report_folder(path)
            )
            btn_folder.pack(side="right", padx=10)
            
            if exists:
                btn_dl = ctk.CTkButton(
                    row_frame, 
                    text="📥 Export File", 
                    font=FONT_LABEL_BOLD,
                    width=110, height=30, 
                    fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
                    corner_radius=6,
                    command=lambda path=rep_path: self.download_report_file(path)
                )
                btn_dl.pack(side="right", padx=10)

        # ----------------------------------------------------
        # SECTION 6: CUSTOM PARAMETER REPORTS
        # ----------------------------------------------------
        custom_frame = ctk.CTkFrame(scroll_container, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        custom_frame.pack(fill="x", padx=10, pady=10)
        custom_frame.grid_columnconfigure(0, weight=1)
        
        custom_lbl = ctk.CTkLabel(
            custom_frame, 
            text="🧪 Custom Parameter Reports", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        custom_lbl.pack(anchor="w", padx=20, pady=15)
        
        custom_dir = self.config_manager.get_val("paths", "custom_reports_dir", "reports/custom_reports")
        os.makedirs(custom_dir, exist_ok=True)
        custom_files = []
        if os.path.exists(custom_dir):
            custom_files = [f for f in os.listdir(custom_dir) if f.lower().endswith(".xlsx")]
        custom_files = sorted(custom_files)
        
        if not custom_files:
            empty_lbl = ctk.CTkLabel(
                custom_frame, 
                text="No custom parameter reports compiled yet. Select columns and generate one from the Parameters tab.", 
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=COLOR_MUTED
            )
            empty_lbl.pack(pady=30)
        else:
            custom_scroll = ctk.CTkScrollableFrame(custom_frame, fg_color="transparent", height=150)
            custom_scroll.pack(fill="x", padx=20, pady=(0, 20))
            custom_scroll.grid_columnconfigure(0, weight=1)
            
            for f in custom_files:
                file_path = os.path.join(custom_dir, f)
                row_frame = ctk.CTkFrame(custom_scroll, fg_color="#F8F9FA", height=48, corner_radius=6)
                row_frame.pack(fill="x", pady=3)
                
                lbl_name = ctk.CTkLabel(
                    row_frame, 
                    text=f"📊 {f}", 
                    font=FONT_LABEL_BOLD,
                    text_color=COLOR_TEXT
                )
                lbl_name.pack(side="left", padx=15, pady=10)
                
                lbl_status = ctk.CTkLabel(
                    row_frame, 
                    text="Available", 
                    font=FONT_LABEL,
                    text_color=COLOR_SUCCESS
                )
                lbl_status.pack(side="left", padx=30)
                
                btn_folder = ctk.CTkButton(
                    row_frame, 
                    text="📂 Open Folder", 
                    font=FONT_LABEL,
                    width=110, height=28, 
                    fg_color=COLOR_SIDEBAR, hover_color="#D1D9E6",
                    text_color=COLOR_TEXT,
                    corner_radius=6,
                    command=lambda path=file_path: self.open_report_folder(path)
                )
                btn_folder.pack(side="right", padx=10)
                
                btn_dl = ctk.CTkButton(
                    row_frame, 
                    text="📥 Export File", 
                    font=FONT_LABEL_BOLD,
                    width=110, height=28, 
                    fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
                    corner_radius=6,
                    command=lambda path=file_path: self.download_report_file(path)
                )
                btn_dl.pack(side="right", padx=10)

        # ----------------------------------------------------
        # SECTION 2: REPORT RECOVERY CENTER
        # ----------------------------------------------------
        rec_frame = ctk.CTkFrame(scroll_container, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        rec_frame.pack(fill="x", padx=10, pady=10)
        
        rec_lbl = ctk.CTkLabel(
            rec_frame, 
            text="🛡️ Report Recovery Center", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        rec_lbl.grid(row=0, column=0, columnspan=3, sticky="w", padx=20, pady=15)
        
        # Status Sub-headers
        status_box = ctk.CTkFrame(rec_frame, fg_color="#F8F9FA", corner_radius=6)
        status_box.grid(row=1, column=0, columnspan=3, sticky="ew", padx=20, pady=(0, 10))
        status_box.grid_columnconfigure((0, 1, 2), weight=1)
        
        labels_info = [
            ("JSON Status:", statuses["json"][0], statuses["json"][1]),
            ("Master Report Status:", statuses["master"][0], statuses["master"][1]),
            ("Validation Report Status:", statuses["process"][0], statuses["process"][1])
        ]
        
        for idx, (title, state, color) in enumerate(labels_info):
            stat_col = ctk.CTkFrame(status_box, fg_color="transparent")
            stat_col.grid(row=0, column=idx, padx=15, pady=12, sticky="ew")
            
            ctk.CTkLabel(stat_col, text=title, font=FONT_LABEL, text_color=COLOR_MUTED).pack(anchor="w")
            ctk.CTkLabel(stat_col, text=state, font=FONT_LABEL_BOLD, text_color=color).pack(anchor="w", pady=(2, 0))

        # Recovery Buttons Container
        btn_box = ctk.CTkFrame(rec_frame, fg_color="transparent")
        btn_box.grid(row=2, column=0, columnspan=3, sticky="ew", padx=20, pady=(5, 15))
        
        ctk.CTkButton(
            btn_box,
            text="Regenerate Master Report",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
            height=32, corner_radius=6,
            command=lambda: self.run_regeneration("master")
        ).pack(side="left", padx=5)
        
        ctk.CTkButton(
            btn_box,
            text="Regenerate Validation Report",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
            height=32, corner_radius=6,
            command=lambda: self.run_regeneration("validation")
        ).pack(side="left", padx=5)
        
        ctk.CTkButton(
            btn_box,
            text="Regenerate All Excel Reports",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_SUCCESS, hover_color="#218838",
            height=32, corner_radius=6,
            command=lambda: self.run_regeneration("all")
        ).pack(side="left", padx=5)

    

        # ----------------------------------------------------
        # SECTION 5: PERFORMANCE RECOVERY CENTER
        # ----------------------------------------------------
        perf_rec_frame = ctk.CTkFrame(scroll_container, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        perf_rec_frame.pack(fill="x", padx=10, pady=10)
        perf_rec_frame.grid_columnconfigure(0, weight=1)
        
        perf_rec_lbl = ctk.CTkLabel(
            perf_rec_frame, 
            text="📈 Performance Recovery Center", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        perf_rec_lbl.pack(anchor="w", padx=20, pady=15)
        
        # File Performance Excel Recovery Row
        f_row = ctk.CTkFrame(perf_rec_frame, fg_color="#F8F9FA", height=50, corner_radius=6)
        f_row.pack(fill="x", padx=20, pady=5)
        
        ctk.CTkLabel(f_row, text="PDF Processing Performance Report", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT).pack(side="left", padx=15, pady=12)
        
        f_status_lbl = ctk.CTkLabel(
            f_row, 
            text=statuses["file_perf"][0], 
            font=FONT_LABEL, 
            text_color=statuses["file_perf"][1]
        )
        f_status_lbl.pack(side="left", padx=30)
        
        ctk.CTkButton(
            f_row,
            text="Regenerate",
            font=FONT_LABEL_BOLD,
            width=120, height=30,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
            corner_radius=6,
            command=lambda: self.run_performance_regeneration("file")
        ).pack(side="right", padx=10)

        # Batch Performance Excel Recovery Row
        b_row = ctk.CTkFrame(perf_rec_frame, fg_color="#F8F9FA", height=50, corner_radius=6)
        b_row.pack(fill="x", padx=20, pady=5)
        
        ctk.CTkLabel(b_row, text="Batch Processing Performance Report", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT).pack(side="left", padx=15, pady=12)
        
        b_status_lbl = ctk.CTkLabel(
            b_row, 
            text=statuses["batch_perf"][0], 
            font=FONT_LABEL, 
            text_color=statuses["batch_perf"][1]
        )
        b_status_lbl.pack(side="left", padx=30)
        
        ctk.CTkButton(
            b_row,
            text="Regenerate",
            font=FONT_LABEL_BOLD,
            width=120, height=30,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
            corner_radius=6,
            command=lambda: self.run_performance_regeneration("batch")
        ).pack(side="right", padx=10)

        # Regenerate All button
        all_perf_box = ctk.CTkFrame(perf_rec_frame, fg_color="transparent")
        all_perf_box.pack(fill="x", padx=20, pady=(5, 15))
        
        ctk.CTkButton(
            all_perf_box,
            text="Regenerate All Processing Performance Reports",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_SUCCESS, hover_color="#218838",
            height=32, corner_radius=6,
            command=lambda: self.run_performance_regeneration("all")
        ).pack(side="left", padx=5)

        # ----------------------------------------------------
        # SECTION 4: INDIVIDUAL PDF OUTPUTS EXPLORER
        # ----------------------------------------------------
        outputs_frame = ctk.CTkFrame(scroll_container, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        outputs_frame.pack(fill="x", padx=10, pady=10)
        outputs_frame.grid_columnconfigure(0, weight=1)
        
        out_lbl = ctk.CTkLabel(
            outputs_frame,
            text="📂 Extracted Individual PDF Output Folders (JSON PDFs)",
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        out_lbl.pack(anchor="w", padx=20, pady=15)
        
        json_dir = "processed_data/json"
        os.makedirs(json_dir, exist_ok=True)
        folders = [d for d in os.listdir(json_dir) if os.path.isdir(os.path.join(json_dir, d))]
        
        # Merge with outputs/json for backward compatibility
        old_json_dir = "outputs/json"
        if os.path.exists(old_json_dir):
            old_folders = [d for d in os.listdir(old_json_dir) if os.path.isdir(os.path.join(old_json_dir, d))]
            for of in old_folders:
                if of not in folders:
                    folders.append(of)
        folders = sorted(folders)
        
        if not folders:
            empty_lbl = ctk.CTkLabel(
                outputs_frame, 
                text="No individual report extractions found yet.", 
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=COLOR_MUTED
            )
            empty_lbl.pack(pady=40)
        else:
            folders_scroll = ctk.CTkScrollableFrame(outputs_frame, fg_color="transparent", height=150)
            folders_scroll.pack(fill="x", padx=20, pady=(0, 20))
            folders_scroll.grid_columnconfigure(0, weight=1)
            
            for f in folders:
                row_frame = ctk.CTkFrame(folders_scroll, fg_color="#F8F9FA", height=48, corner_radius=6)
                row_frame.pack(fill="x", pady=3)
                
                lbl_name = ctk.CTkLabel(
                    row_frame, 
                    text=f"📁 {f}/", 
                    font=FONT_LABEL_BOLD,
                    text_color=COLOR_TEXT
                )
                lbl_name.pack(side="left", padx=15, pady=10)
                
                btn_explore = ctk.CTkButton(
                    row_frame, 
                    text="📂 Open Folder", 
                    font=FONT_LABEL,
                    width=110, height=28, 
                    fg_color=COLOR_SIDEBAR, hover_color="#D1D9E6",
                    text_color=COLOR_TEXT,
                    corner_radius=6,
                    command=lambda name=f: self.explore_output_files(name)
                )
                btn_explore.pack(side="right", padx=10)
                
                btn_view = ctk.CTkButton(
                    row_frame, 
                    text="👁️ View JSON Report", 
                    font=FONT_LABEL_BOLD,
                    width=140, height=28, 
                    fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
                    corner_radius=6,
                    command=lambda name=f: self.view_json_report_from_download(name)
                )
                btn_view.pack(side="right", padx=10)

    def get_statuses(self):
        # 1. JSON status
        json_dir = "processed_data/json"
        old_json_dir = "outputs/json"
        has_json = False
        if os.path.exists(json_dir):
            folders = [d for d in os.listdir(json_dir) if os.path.isdir(os.path.join(json_dir, d))]
            has_json = any(os.path.exists(os.path.join(json_dir, f, "consolidated_report.json")) or os.path.exists(os.path.join(json_dir, f, "final_report.json")) for f in folders)
        if not has_json and os.path.exists(old_json_dir):
            folders = [d for d in os.listdir(old_json_dir) if os.path.isdir(os.path.join(old_json_dir, d))]
            has_json = any(os.path.exists(os.path.join(old_json_dir, f, "final_report.json")) or os.path.exists(os.path.join(old_json_dir, f, "consolidated_report.json")) for f in folders)
            
        json_status = "✓ Available" if has_json else "✗ Missing"
        json_color = COLOR_SUCCESS if has_json else COLOR_FAILURE
        
        # 2. Master Report status
        master_report_path = self.config_manager.get_val("paths", "excel_report_path", "reports/master_reports/MasterWaterQualityReport.xlsx")
        master_exists = os.path.exists(master_report_path)
        master_status = "✓ Available" if master_exists else "✗ Missing"
        master_color = COLOR_SUCCESS if master_exists else COLOR_FAILURE
        
        # 3. Validation Report status (Process Array Master)
        process_array_path = self.config_manager.get_val("paths", "process_array_path", "reports/pdf_metadata/ProcessedFileMetadata_Master.xlsx")
        master_process_path = process_array_path
        process_exists = os.path.exists(master_process_path) or os.path.exists(process_array_path)
        process_status = "✓ Available" if process_exists else "✗ Missing"
        process_color = COLOR_SUCCESS if process_exists else COLOR_FAILURE
        
        # 4. Performance File Status
        from src.database.database_manager import get_file_performance, get_batch_performance
        try:
            file_perf_records = get_file_performance()
            file_perf_records_exist = len(file_perf_records) > 0
        except Exception:
            file_perf_records_exist = False
            
        file_perf_excel_path = "reports/performance/pdf_processing/pdf_processing_report.xlsx"
        file_perf_excel_exists = os.path.exists(file_perf_excel_path)
        if file_perf_excel_exists:
            file_perf_status = "Available"
            file_perf_color = COLOR_SUCCESS
        elif file_perf_records_exist:
            file_perf_status = "Performance Excel Missing"
            file_perf_color = COLOR_WARNING
        else:
            file_perf_status = "Missing"
            file_perf_color = COLOR_FAILURE

        # 5. Performance Batch Status
        try:
            batch_perf_records = get_batch_performance()
            batch_perf_records_exist = len(batch_perf_records) > 0
        except Exception:
            batch_perf_records_exist = False
            
        batch_perf_excel_path = "reports/performance/batch_processing/batch_processing_report.xlsx"
        batch_perf_excel_exists = os.path.exists(batch_perf_excel_path)
        if batch_perf_excel_exists:
            batch_perf_status = "Available"
            batch_perf_color = COLOR_SUCCESS
        elif batch_perf_records_exist:
            batch_perf_status = "Performance Excel Missing"
            batch_perf_color = COLOR_WARNING
        else:
            batch_perf_status = "Missing"
            batch_perf_color = COLOR_FAILURE
        
        return {
            "json": (json_status, json_color, has_json),
            "master": (master_status, master_color, master_exists),
            "process": (process_status, process_color, process_exists),
            "file_perf": (file_perf_status, file_perf_color, file_perf_excel_exists),
            "batch_perf": (batch_perf_status, batch_perf_color, batch_perf_excel_exists)
        }
 
    def run_regeneration(self, target):
        statuses = self.get_statuses()
        if not statuses["json"][2]:
            messagebox.showerror("Error", "Cannot regenerate reports. No extracted JSON data found.")
            return
            
        self.controller.append_live_log(f"Excel regeneration requested for target: {target.upper()}")
        self.controller.indicator_color.configure(text_color=COLOR_WARNING)
        self.controller.indicator_text.configure(text="REGENERATING...")
        
        def worker():
            from src.report_generation.report_updater import regenerate_reports_from_json
            
            success = regenerate_reports_from_json(target=target, ui_callback=self.controller.append_live_log)
            
            self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
            self.controller.indicator_text.configure(text="SYSTEM READY")
            
            if success:
                self.after(0, lambda: messagebox.showinfo("Success", f"{target.capitalize()} Report(s) regenerated successfully."))
                self.after(0, self.refresh_ui)
            else:
                self.after(0, lambda: messagebox.showerror("Error", "Regeneration failed. Check logs for details."))
                
        threading.Thread(target=worker, daemon=True).start()

    def run_performance_regeneration(self, target):
        self.controller.append_live_log(f"Performance report regeneration requested for target: {target.upper()}")
        
        # Immediate GUI checks before thread
        statuses = self.get_statuses()
        if target == "file" and statuses["file_perf"][0] == "Missing":
            messagebox.showerror("Error", "No file performance data found in SQLite database to regenerate.")
            return
        elif target == "batch" and statuses["batch_perf"][0] == "Missing":
            messagebox.showerror("Error", "No batch performance data found in SQLite database to regenerate.")
            return
        elif target == "all" and statuses["file_perf"][0] == "Missing" and statuses["batch_perf"][0] == "Missing":
            messagebox.showerror("Error", "No performance data found in SQLite database to regenerate.")
            return

        self.controller.indicator_color.configure(text_color=COLOR_WARNING)
        self.controller.indicator_text.configure(text="REGENERATING...")
        
        def worker():
            try:
                from src.database.performance_monitor import regenerate_performance_reports
                regenerate_performance_reports(target=target)
                
                self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
                self.controller.indicator_text.configure(text="SYSTEM READY")
                
                self.after(0, lambda: messagebox.showinfo("Success", f"{target.capitalize()} Performance Report(s) regenerated successfully."))
                self.after(0, self.refresh_ui)
            except PermissionError as pe:
                self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
                self.controller.indicator_text.configure(text="SYSTEM READY")
                self.after(0, lambda: messagebox.showerror("Error", "Cannot overwrite file because it is currently open. Please close the Excel file and try again."))
            except Exception as e:
                self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
                self.controller.indicator_text.configure(text="SYSTEM READY")
                self.after(0, lambda: messagebox.showerror("Error", f"Regeneration failed: {e}"))
                
        threading.Thread(target=worker, daemon=True).start()

    def refresh_ui(self):
        self.create_widgets()
 
    def open_report_folder(self, file_path):
        folder = os.path.dirname(os.path.abspath(file_path))
        os.makedirs(folder, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        else:
            subprocess.run(["open", folder])
 
    def download_report_file(self, source_path):
        filename = os.path.basename(source_path)
        dest_path = filedialog.asksaveasfilename(
            initialfile=filename,
            defaultextension=os.path.splitext(filename)[1],
            filetypes=[("All files", "*.*")]
        )
        if dest_path:
            try:
                shutil.copy2(source_path, dest_path)
                messagebox.showinfo("Export Successful", f"Report successfully exported to:\n{dest_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to export report: {e}")
 
    def explore_output_files(self, folder_name):
        path = os.path.abspath(os.path.join("processed_data", "json", folder_name))
        if not os.path.exists(path):
            path = os.path.abspath(os.path.join("outputs", "json", folder_name))
        if os.path.exists(path):
            try:
                if sys.platform == "win32":
                    os.startfile(path)
                else:
                    subprocess.run(["open", path])
            except Exception as e:
                messagebox.showerror("Error", f"Failed to open folder: {e}")
 
    def view_json_report_from_download(self, folder_name):
        path = os.path.join("processed_data", "json", folder_name, "consolidated_report.json")
        if not os.path.exists(path):
            path = os.path.join("processed_data", "json", folder_name, "final_report.json")
        if not os.path.exists(path):
            path = os.path.join("outputs", "json", folder_name, "final_report.json")
        if os.path.exists(path):
            self.controller.switch_panel("Debug")
            try:
                debug_page = self.controller.frames["Debug"]
                debug_page.debug_tabview.set("Configuration Editor")
                debug_page.load_config_to_editor(path)
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load JSON report in editor: {e}")
