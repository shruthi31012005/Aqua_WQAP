# src/ui/dashboard_page.py
import customtkinter as ctk
import tkinter as tk
from src.database.database_manager import get_dashboard_stats, get_processed_reports, log_application_message
from src.report_generation.process_array_excel_generator import normalize_processing_pipeline
from src.ui.theme import *

class DashboardPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Title & Header Frame
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 15))
        
        lbl = ctk.CTkLabel(
            header_frame, 
            text="Dashboard Statistics", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        lbl.pack(side="left")
        
        # KPI Cards Container
        cards_container = ctk.CTkFrame(self, fg_color="transparent")
        cards_container.grid(row=1, column=0, sticky="ew", padx=5)
        
        stats = get_dashboard_stats()
        
        # Row 1: Operational Metrics Header
        op_title = ctk.CTkLabel(cards_container, text="📊 Operational Metrics", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        op_title.pack(anchor="w", padx=10, pady=(5, 5))
        
        op_frame = ctk.CTkFrame(cards_container, fg_color="transparent")
        op_frame.pack(fill="x", pady=(0, 10))
        for i in range(4):
            op_frame.grid_columnconfigure(i, weight=1)
            
        op_metrics = [
            ("Saved PDFs", str(stats["digital_count"]), "💻", COLOR_SECONDARY),
            ("Printed PDFs", str(stats["scanned_count"]), "🖨️", COLOR_WARNING),
            ("False PDFs", str(stats.get("false_count", 0)), "⚠️", COLOR_WARNING),
            ("Success Rate", f"{stats['success_rate']}%", "📈", COLOR_SUCCESS)
        ]
        
        self.kpi_labels = {}
        for idx, (title, value, icon, color) in enumerate(op_metrics):
            card = ctk.CTkFrame(op_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, height=95, corner_radius=8)
            card.grid(row=0, column=idx, padx=6, sticky="ew")
            card.grid_propagate(False)
            card.grid_columnconfigure(0, weight=1)
            
            card_title = ctk.CTkLabel(
                card, 
                text=f"{icon} {title}", 
                font=FONT_LABEL_BOLD,
                text_color=COLOR_MUTED
            )
            card_title.pack(pady=(12, 2))
            
            card_val = ctk.CTkLabel(
                card, 
                text=value, 
                font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
                text_color=color
            )
            card_val.pack(pady=(2, 8))
            self.kpi_labels[title] = card_val
            
        # Row 2: Processing Metrics Header
        proc_title = ctk.CTkLabel(cards_container, text="⚙️ Processing Metrics", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        proc_title.pack(anchor="w", padx=10, pady=(10, 5))
        
        proc_frame = ctk.CTkFrame(cards_container, fg_color="transparent")
        proc_frame.pack(fill="x", pady=(0, 10))
        for i in range(5):
            proc_frame.grid_columnconfigure(i, weight=1)
            
        proc_metrics = [
            ("Total Ingested PDFs", str(stats["total_processed"]), "📊", COLOR_PRIMARY),
            ("Processed PDFs", str(stats["processed"]), "📥", COLOR_TEXT),
            ("Successful PDFs", str(stats["successful"]), "✓", COLOR_SUCCESS),
            ("Failed PDFs", str(stats["failed_count"]), "✗", COLOR_FAILURE),
            ("Skipped PDFs", str(stats.get("skipped_count", 0)), "⊘", COLOR_MUTED)
        ]
        
        for idx, (title, value, icon, color) in enumerate(proc_metrics):
            card = ctk.CTkFrame(proc_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, height=95, corner_radius=8)
            card.grid(row=0, column=idx, padx=6, sticky="ew")
            card.grid_propagate(False)
            card.grid_columnconfigure(0, weight=1)
            
            card_title = ctk.CTkLabel(
                card, 
                text=f"{icon} {title}", 
                font=FONT_LABEL_BOLD,
                text_color=COLOR_MUTED
            )
            card_title.pack(pady=(12, 2))
            
            card_val = ctk.CTkLabel(
                card, 
                text=value, 
                font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
                text_color=color
            )
            card_val.pack(pady=(2, 8))
            self.kpi_labels[title] = card_val
            
        # Bottom Area: Recent Processing History Table (Full Width)
        split_frame = ctk.CTkFrame(self, fg_color="transparent")
        split_frame.grid(row=2, column=0, sticky="nsew", pady=(15, 10))
        split_frame.grid_rowconfigure(0, weight=1)
        split_frame.grid_columnconfigure(0, weight=1)
        
        history_frame = ctk.CTkFrame(split_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        history_frame.grid(row=0, column=0, sticky="nsew", padx=5)
        history_frame.grid_rowconfigure(1, weight=1)
        history_frame.grid_columnconfigure(0, weight=1)
        
        hist_title = ctk.CTkLabel(
            history_frame, 
            text="📋 Recent Processing Run History", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        hist_title.grid(row=0, column=0, sticky="w", padx=20, pady=15)
        
        self.table_container = ctk.CTkScrollableFrame(history_frame, fg_color="transparent")
        self.table_container.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        self.table_container.grid_columnconfigure(0, weight=1)
        
        headers = ["PDF Name", "Type", "Size", "Pipeline", "Status", "Sample ID", "Processed At"]
        header_row = ctk.CTkFrame(self.table_container, fg_color="#EEF2F6", height=32, corner_radius=4)
        header_row.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        header_row.grid_columnconfigure((0, 1, 2, 3, 4, 5, 6), weight=1, uniform="col")
        
        for col_idx, h_text in enumerate(headers):
            h_lbl = ctk.CTkLabel(
                header_row, 
                text=h_text, 
                font=FONT_LABEL_BOLD,
                text_color=COLOR_PRIMARY
            )
            h_lbl.grid(row=0, column=col_idx, padx=12, pady=4, sticky="w")
            
        self.repopulate_history_table()
        
        # Start periodic auto-refresh timer (runs every 5 seconds)
        self.cancel_refresh_timer()
        self.schedule_refresh()

    def repopulate_history_table(self):
        reports = get_processed_reports()
        if not reports:
            empty_lbl = ctk.CTkLabel(
                self.table_container, 
                text="No reports processed yet.", 
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=COLOR_MUTED
            )
            empty_lbl.grid(row=1, column=0, pady=40)
        else:
            for row_idx, rep in enumerate(reports[:15], start=1):
                row_bg = "#FFFFFF" if row_idx % 2 == 0 else "#F8FAFC"
                row_frame = ctk.CTkFrame(self.table_container, fg_color=row_bg, height=32, corner_radius=0)
                row_frame.grid(row=row_idx, column=0, sticky="ew", pady=1)
                row_frame.grid_columnconfigure((0, 1, 2, 3, 4, 5, 6), weight=1, uniform="col")
                
                status_color = COLOR_SUCCESS if rep["status"] == "success" else COLOR_FAILURE
                row_data = [
                    rep["file_name"],
                    rep["pdf_type"].upper() if rep["pdf_type"] else "UNKNOWN",
                    f"{rep['file_size_mb']} MB" if rep["file_size_mb"] is not None else "0.0 MB",
                    normalize_processing_pipeline(rep["pipeline"]) if rep["pipeline"] else "None",
                    rep["status"].upper() if rep["status"] else "UNKNOWN",
                    rep["sample_id"] or "N/A",
                    rep["processed_at"]
                ]
                for col_idx, cell_val in enumerate(row_data):
                    t_color = status_color if col_idx == 4 else COLOR_TEXT
                    val_lbl = ctk.CTkLabel(
                        row_frame, 
                        text=cell_val, 
                        font=FONT_LABEL,
                        text_color=t_color
                    )
                    val_lbl.grid(row=0, column=col_idx, padx=12, pady=4, sticky="w")

    def schedule_refresh(self):
        self.refresh_timer = self.after(5000, self.auto_refresh)

    def auto_refresh(self):
        if self.winfo_exists():
            self.refresh_dashboard()
        else:
            self.cancel_refresh_timer()

    def cancel_refresh_timer(self):
        if hasattr(self, "refresh_timer") and self.refresh_timer:
            try:
                self.after_cancel(self.refresh_timer)
            except Exception:
                pass
            self.refresh_timer = None

    def refresh_dashboard(self):
        """Refreshes the dashboard stats and re-draws the UI widgets dynamically."""
        self.cancel_refresh_timer()
        
        try:
            log_application_message("Dashboard refresh started", "INFO")
            
            # 1. Reload statistics
            stats = get_dashboard_stats()
            log_application_message("Dashboard statistics loaded", "INFO")
            
            # 2. Update KPI Cards
            if hasattr(self, "kpi_labels") and self.kpi_labels:
                metrics_data = {
                    "Saved PDFs": str(stats["digital_count"]),
                    "Printed PDFs": str(stats["scanned_count"]),
                    "False PDFs": str(stats.get("false_count", 0)),
                    "Success Rate": f"{stats['success_rate']}%",
                    "Total Ingested PDFs": str(stats["total_processed"]),
                    "Processed PDFs": str(stats["processed"]),
                    "Successful PDFs": str(stats["successful"]),
                    "Failed PDFs": str(stats["failed_count"]),
                    "Skipped PDFs": str(stats.get("skipped_count", 0))
                }
                for title, value in metrics_data.items():
                    if title in self.kpi_labels:
                        self.kpi_labels[title].configure(text=value)
                        
            # 3. Reload processing run history
            # Clear old rows (preserve header row gridded at row 0)
            if hasattr(self, "table_container") and self.table_container:
                for child in self.table_container.winfo_children():
                    grid_info = child.grid_info()
                    if grid_info and int(grid_info.get("row", 0)) > 0:
                        child.destroy()
                
                # Re-execute query and populate rows
                self.repopulate_history_table()
            
            log_application_message("Processing history loaded", "INFO")
            log_application_message("Dashboard refresh completed", "INFO")
            
        except Exception as e:
            print(f"[ERROR] Failed to refresh dashboard: {e}")
            log_application_message(f"Failed to refresh dashboard: {e}", "ERROR")
            
        # Re-schedule timer
        self.schedule_refresh()

    def refresh(self):
        """Standard wrapper refresh method for backward compatibility."""
        self.refresh_dashboard()
