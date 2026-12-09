# src/ui/settings_page.py
import os
import sys
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
import subprocess
from src.ui.theme import *
from src.config.config_manager import ConfigManager
from src.database.database_manager import log_application_message

class CollapsibleFrame(ctk.CTkFrame):
    """A custom industrial collapsible card for desktop WQAP software."""
    def __init__(self, parent, title, **kwargs):
        super().__init__(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=6, **kwargs)
        self.collapsed = True
        
        self.header_btn = ctk.CTkButton(
            self,
            text=f"▶  {title}",
            font=FONT_SUBTITLE,
            anchor="w",
            fg_color="transparent",
            text_color=COLOR_PRIMARY,
            hover_color="#EEF2F6",
            height=36,
            corner_radius=4,
            command=self.toggle
        )
        self.header_btn.pack(fill="x", padx=15, pady=8)
        
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        
    def toggle(self):
        if self.collapsed:
            self.header_btn.configure(text=f"▼  {self.header_btn.cget('text')[3:]}")
            self.content_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))
            self.collapsed = False
        else:
            self.header_btn.configure(text=f"▶  {self.header_btn.cget('text')[3:]}")
            self.content_frame.pack_forget()
            self.collapsed = True

class SettingsPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.config_manager = ConfigManager()
        
        # Grid layout for main panel
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # 1. PAGE HEADER
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 15))
        
        title_lbl = ctk.CTkLabel(
            header_frame, 
            text="⚙️ Operational Performance Configuration Panel", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        title_lbl.pack(anchor="w")
        
        subtitle_lbl = ctk.CTkLabel(
            header_frame,
            text="Configure WQAP execution speed, resource allocations, OCR parsing limits, and automated resume parameters.",
            font=FONT_LABEL,
            text_color=COLOR_MUTED
        )
        subtitle_lbl.pack(anchor="w", pady=(2, 0))
        
        # 2. SCROLLABLE CONTENT BODY
        scroll_body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll_body.grid(row=1, column=0, sticky="nsew", padx=10, pady=0)
        scroll_body.grid_columnconfigure((0, 1), weight=1, uniform="cols")
        scroll_body.grid_rowconfigure(0, weight=1)
        
        self.perf_settings = self.config_manager.get_config("performance_config")
        
        # =================================================================
        # COLUMN 0: Performance, Controls & CPU Mode
        # =================================================================
        col0_frame = ctk.CTkFrame(scroll_body, fg_color="transparent")
        col0_frame.grid(row=0, column=0, sticky="nwe", padx=(0, 10))
        
        # --- Card 1: Performance Settings ---
        perf_card = ctk.CTkFrame(col0_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        perf_card.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(perf_card, text="Performance Settings", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(15, 10))
        
        p_grid = ctk.CTkFrame(perf_card, fg_color="transparent")
        p_grid.pack(fill="x", padx=20, pady=(0, 15))
        p_grid.grid_columnconfigure(0, weight=1)
        p_grid.grid_columnconfigure(1, weight=0)
        p_grid.grid_columnconfigure(2, weight=0)
        
        # Batch Size Row
        lbl_bs = ctk.CTkLabel(p_grid, text="Batch Size:", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT)
        lbl_bs.grid(row=0, column=0, sticky="w", pady=8)
        self.entry_batch_size = ctk.CTkEntry(p_grid, width=70, font=FONT_LABEL, fg_color="#FFFFFF", border_color=COLOR_BORDER, text_color=COLOR_TEXT)
        self.entry_batch_size.insert(0, str(self.perf_settings.get("batch_size", 5)))
        self.entry_batch_size.grid(row=0, column=1, sticky="e", padx=(10, 10), pady=8)
        ctk.CTkLabel(p_grid, text="(Rec: 5-10)", font=FONT_CAPTION, text_color=COLOR_MUTED).grid(row=0, column=2, sticky="w", pady=8)
        
        lbl_bs_desc = ctk.CTkLabel(p_grid, text="Controls how many PDFs are grouped and scheduled in a single processing batch.\n✓ Faster throughput, better resource utilization.\n⚠ Higher memory usage, higher CPU utilization.", font=FONT_CAPTION, text_color=COLOR_MUTED, justify="left")
        lbl_bs_desc.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 8), padx=(10, 0))
        
        # Max Workers Row
        lbl_mw = ctk.CTkLabel(p_grid, text="Max Workers:", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT)
        lbl_mw.grid(row=2, column=0, sticky="w", pady=8)
        self.entry_max_workers = ctk.CTkEntry(p_grid, width=70, font=FONT_LABEL, fg_color="#FFFFFF", border_color=COLOR_BORDER, text_color=COLOR_TEXT)
        self.entry_max_workers.insert(0, str(self.perf_settings.get("max_workers", 2)))
        self.entry_max_workers.grid(row=2, column=1, sticky="e", padx=(10, 10), pady=8)
        ctk.CTkLabel(p_grid, text="(Rec: 2-4)", font=FONT_CAPTION, text_color=COLOR_MUTED).grid(row=2, column=2, sticky="w", pady=8)
        
        lbl_mw_desc = ctk.CTkLabel(p_grid, text="Controls how many PDFs can be processed simultaneously.\n✓ Faster processing.\n⚠ Increased RAM usage, increased CPU usage.", font=FONT_CAPTION, text_color=COLOR_MUTED, justify="left")
        lbl_mw_desc.grid(row=3, column=0, columnspan=3, sticky="w", pady=(0, 8), padx=(10, 0))
        
        # OCR Threads Row
        lbl_ot = ctk.CTkLabel(p_grid, text="OCR Threads:", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT)
        lbl_ot.grid(row=4, column=0, sticky="w", pady=8)
        self.entry_ocr_threads = ctk.CTkEntry(p_grid, width=70, font=FONT_LABEL, fg_color="#FFFFFF", border_color=COLOR_BORDER, text_color=COLOR_TEXT)
        self.entry_ocr_threads.insert(0, str(self.perf_settings.get("ocr_threads", 4)))
        self.entry_ocr_threads.grid(row=4, column=1, sticky="e", padx=(10, 10), pady=8)
        ctk.CTkLabel(p_grid, text="(Rec: 2-4)", font=FONT_CAPTION, text_color=COLOR_MUTED).grid(row=4, column=2, sticky="w", pady=8)
        
        lbl_ot_desc = ctk.CTkLabel(p_grid, text="Controls CPU threads the OCR engine uses internally during text extraction.\nAffects PaddleOCR, OpenCV preprocessing, and Table extraction.\n✓ Faster OCR processing. ⚠ Increased CPU usage.", font=FONT_CAPTION, text_color=COLOR_MUTED, justify="left")
        lbl_ot_desc.grid(row=5, column=0, columnspan=3, sticky="w", pady=(0, 4), padx=(10, 0))
        
        # --- Card 2: Processing Controls ---
        proc_card = ctk.CTkFrame(col0_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        proc_card.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(proc_card, text="Processing Controls", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(15, 10))
        
        proc_grid = ctk.CTkFrame(proc_card, fg_color="transparent")
        proc_grid.pack(fill="x", padx=20, pady=(0, 15))
        proc_grid.grid_columnconfigure(0, weight=1)
        proc_grid.grid_columnconfigure(1, weight=0)
        proc_grid.grid_columnconfigure(2, weight=0)
        
        # Timeout Row
        lbl_to = ctk.CTkLabel(proc_grid, text="Timeout (seconds):", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT)
        lbl_to.grid(row=0, column=0, sticky="w", pady=8)
        self.entry_timeout = ctk.CTkEntry(proc_grid, width=110, font=FONT_LABEL, fg_color="#FFFFFF", border_color=COLOR_BORDER, text_color=COLOR_TEXT)
        self.entry_timeout.insert(0, str(self.perf_settings.get("timeout", 120)))
        self.entry_timeout.grid(row=0, column=1, sticky="e", padx=(10, 10), pady=8)
        ctk.CTkLabel(proc_grid, text="(Rec: 120s)", font=FONT_CAPTION, text_color=COLOR_MUTED).grid(row=0, column=2, sticky="w", pady=8)
        
        lbl_to_desc = ctk.CTkLabel(proc_grid, text="Maximum processing time allowed for a single PDF.\nIf exceeded, PDF is marked as failed, error is logged, and batch continues.", font=FONT_CAPTION, text_color=COLOR_MUTED, justify="left")
        lbl_to_desc.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 8), padx=(10, 0))
        
        # Retry Count Row
        lbl_rc = ctk.CTkLabel(proc_grid, text="Retry Count:", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT)
        lbl_rc.grid(row=2, column=0, sticky="w", pady=8)
        self.entry_retry_count = ctk.CTkEntry(proc_grid, width=70, font=FONT_LABEL, fg_color="#FFFFFF", border_color=COLOR_BORDER, text_color=COLOR_TEXT)
        self.entry_retry_count.insert(0, str(self.perf_settings.get("retry_count", 3)))
        self.entry_retry_count.grid(row=2, column=1, sticky="e", padx=(10, 10), pady=8)
        ctk.CTkLabel(proc_grid, text="(Rec: 3)", font=FONT_CAPTION, text_color=COLOR_MUTED).grid(row=2, column=2, sticky="w", pady=8)
        
        lbl_rc_desc = ctk.CTkLabel(proc_grid, text="Number of automatic retry attempts before a PDF is permanently marked as failed.", font=FONT_CAPTION, text_color=COLOR_MUTED, justify="left")
        lbl_rc_desc.grid(row=3, column=0, columnspan=3, sticky="w", pady=(0, 8), padx=(10, 0))
        
        # Memory Threshold Row
        lbl_mt = ctk.CTkLabel(proc_grid, text="Memory Threshold (%):", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT)
        lbl_mt.grid(row=4, column=0, sticky="w", pady=8)
        self.entry_memory_threshold = ctk.CTkEntry(proc_grid, width=90, font=FONT_LABEL, fg_color="#FFFFFF", border_color=COLOR_BORDER, text_color=COLOR_TEXT)
        self.entry_memory_threshold.insert(0, str(self.perf_settings.get("memory_threshold", 80)))
        self.entry_memory_threshold.grid(row=4, column=1, sticky="e", padx=(10, 10), pady=8)
        ctk.CTkLabel(proc_grid, text="(Rec: 75-85%)", font=FONT_CAPTION, text_color=COLOR_MUTED).grid(row=4, column=2, sticky="w", pady=8)
        
        lbl_mt_desc = ctk.CTkLabel(proc_grid, text="Maximum RAM usage allowed before the system begins throttling processing.\nWhen exceeded, new tasks are paused, workers reduced, and garbage collection is triggered.", font=FONT_CAPTION, text_color=COLOR_MUTED, justify="left")
        lbl_mt_desc.grid(row=5, column=0, columnspan=3, sticky="w", pady=(0, 4), padx=(10, 0))
        
        # --- Card 3: CPU Processing Mode ---
        cpu_card = ctk.CTkFrame(col0_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        cpu_card.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(cpu_card, text="CPU Processing Mode", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(15, 10))
        
        cpu_top = ctk.CTkFrame(cpu_card, fg_color="transparent")
        cpu_top.pack(fill="x", padx=20, pady=(0, 10))
        
        ctk.CTkLabel(cpu_top, text="Select Worker CPU Allocation Mode:", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT).pack(side="left")
        
        self.option_cpu_mode = ctk.CTkOptionMenu(
            cpu_top,
            values=["Single", "ThreadPool", "Multiprocess"],
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_SECONDARY,
            button_hover_color=COLOR_PRIMARY,
            corner_radius=4,
            width=130
        )
        # Normalize casing to match UI values
        cpu_mode_saved = str(self.perf_settings.get("cpu_mode", "Multiprocess")).lower()
        if cpu_mode_saved == "single":
            self.option_cpu_mode.set("Single")
        elif cpu_mode_saved == "threadpool":
            self.option_cpu_mode.set("ThreadPool")
        else:
            self.option_cpu_mode.set("Multiprocess")
            
        self.option_cpu_mode.pack(side="right")
        
        # Comparison Table Title
        ctk.CTkLabel(cpu_card, text="CPU Operating Modes Detailed Comparison Guide", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(10, 5))
        
        # Responsive Card-Based Grid Layout with Horizontal Scrolling
        comparison_container = ctk.CTkFrame(cpu_card, fg_color="transparent")
        comparison_container.pack(fill="both", expand=True, padx=20, pady=(0, 15))
        
        h_scroll = ctk.CTkScrollableFrame(comparison_container, orientation="horizontal", height=380, fg_color="transparent")
        h_scroll.pack(fill="both", expand=True)
        h_scroll.grid_columnconfigure((0, 1, 2), weight=1, minsize=280)
        h_scroll.grid_rowconfigure(0, weight=1)
        
        cards_data = [
            ("Single Mode 👤", "1 Worker", 
             "Stable, Lowest RAM footprint, easiest for debugging.", 
             "Slowest processing speed, processes one PDF at a time.", 
             "Testing & Debugging", COLOR_PRIMARY),
            ("ThreadPool Mode 🧵", "Multi-Threads", 
             "Shared Memory, Lower RAM usage, efficient for text-heavy PDFs.", 
             "Limited CPU scaling due to Python's Global Interpreter Lock (GIL) restriction.", 
             "Save_As_PDFs, Light work", COLOR_SECONDARY),
            ("Multiprocess Mode ⚡", "Multi-Processes", 
             "Best CPU utilization, fastest OCR & table extraction speeds.", 
             "Higher RAM memory utilization due to spawning multiple Python processes.", 
             "Printed PDFs, Heavy batches", COLOR_SUCCESS)
        ]
        
        for idx, (mode, worker, pros, cons, rec, accent_color) in enumerate(cards_data):
            card = ctk.CTkScrollableFrame(
                h_scroll, 
                fg_color=COLOR_CARD, 
                border_width=1, 
                border_color=COLOR_BORDER, 
                corner_radius=8, 
                orientation="vertical",
                height=350
            )
            card.grid(row=0, column=idx, padx=6, pady=5, sticky="nsew")
            
            # Mode Title Badge
            lbl_title = ctk.CTkLabel(
                card, 
                text=mode, 
                font=FONT_LABEL_BOLD, 
                text_color=accent_color,
                anchor="w"
            )
            lbl_title.pack(fill="x", padx=15, pady=(12, 4))
            
            # Divider
            ctk.CTkFrame(card, height=1, fg_color=COLOR_BORDER).pack(fill="x", padx=15, pady=4)
            
            # Worker Type
            lbl_worker = ctk.CTkLabel(
                card, 
                text=f"⚙️ Allocation: {worker}", 
                font=FONT_LABEL, 
                text_color=COLOR_TEXT,
                anchor="w"
            )
            lbl_worker.pack(fill="x", padx=15, pady=2)
            
            # Pros
            lbl_pros_hdr = ctk.CTkLabel(
                card, 
                text="➕ Pros:", 
                font=FONT_LABEL_BOLD, 
                text_color=COLOR_SUCCESS,
                anchor="w"
            )
            lbl_pros_hdr.pack(fill="x", padx=15, pady=(8, 0))
            
            lbl_pros = ctk.CTkLabel(
                card, 
                text=pros, 
                font=FONT_CAPTION, 
                text_color=COLOR_TEXT,
                justify="left",
                anchor="w"
            )
            lbl_pros.pack(fill="x", padx=25, pady=(2, 6))
            
            # Cons
            lbl_cons_hdr = ctk.CTkLabel(
                card, 
                text="➖ Cons:", 
                font=FONT_LABEL_BOLD, 
                text_color=COLOR_FAILURE,
                anchor="w"
            )
            lbl_cons_hdr.pack(fill="x", padx=15, pady=(4, 0))
            
            lbl_cons = ctk.CTkLabel(
                card, 
                text=cons, 
                font=FONT_CAPTION, 
                text_color=COLOR_TEXT,
                justify="left",
                anchor="w"
            )
            lbl_cons.pack(fill="x", padx=25, pady=(2, 6))
            
            # Recommended For
            lbl_rec_hdr = ctk.CTkLabel(
                card, 
                text="🎯 Recommended For:", 
                font=FONT_LABEL_BOLD, 
                text_color=COLOR_PRIMARY,
                anchor="w"
            )
            lbl_rec_hdr.pack(fill="x", padx=15, pady=(6, 0))
            
            lbl_rec = ctk.CTkLabel(
                card, 
                text=rec, 
                font=FONT_LABEL, 
                text_color=COLOR_MUTED,
                justify="left",
                anchor="w"
            )
            lbl_rec.pack(fill="x", padx=25, pady=(2, 12))
            
            # Bind card resize event to update wraplengths dynamically
            labels_to_wrap = [lbl_pros, lbl_cons, lbl_rec]
            card.bind("<Configure>", lambda event, lbls=labels_to_wrap: self.update_wraplengths(event, lbls))
            
        # =================================================================
        # COLUMN 1: Smart Resume, Recommendation & Explanation Guide
        # =================================================================
        col1_frame = ctk.CTkFrame(scroll_body, fg_color="transparent")
        col1_frame.grid(row=0, column=1, sticky="nwe", padx=(10, 0))
        
        # --- Card 4: Smart Resume Processing ---
        resume_card = ctk.CTkFrame(col1_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        resume_card.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(resume_card, text="Smart Resume Processing Controls", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(15, 10))
        
        self.var_smart_resume = tk.BooleanVar(value=bool(self.perf_settings.get("smart_resume_processing", True)))
        self.chk_smart_resume = ctk.CTkCheckBox(
            resume_card,
            text="Enable Smart Resume Processing Engine",
            variable=self.var_smart_resume,
            font=FONT_LABEL_BOLD,
            text_color=COLOR_TEXT,
            fg_color=COLOR_PRIMARY,
            border_color=COLOR_BORDER
        )
        self.chk_smart_resume.pack(anchor="w", padx=20, pady=(0, 10))
        
        # Features description
        feats_frame = ctk.CTkFrame(resume_card, fg_color="transparent")
        feats_frame.pack(fill="x", padx=25, pady=(0, 10))
        
        features_list = [
            "✓ Detect duplicate PDFs instantly using cryptographic algorithms.",
            "✓ Resume partially processed PDFs, skipping completed steps.",
            "✓ Recover interrupted extraction runs upon program crash or timeout.",
            "✓ Parse and extract only missing information parameters.",
            "✓ Preserve previously validated and entered data values safely.",
            "✓ Prevent redundant and duplicate OCR script executions."
        ]
        for f in features_list:
            lbl = ctk.CTkLabel(feats_frame, text=f, font=FONT_CAPTION, text_color=COLOR_SUCCESS, anchor="w", justify="left")
            lbl.pack(fill="x", pady=2)
            
        # Warning alert box for duplicate file handling
        warning_box = ctk.CTkFrame(resume_card, fg_color="#FFF9E6", border_width=1, border_color=COLOR_WARNING, corner_radius=4)
        warning_box.pack(fill="x", padx=20, pady=(5, 10))
        
        ctk.CTkLabel(
            warning_box,
            text="⚠ Duplicate PDF Detected",
            font=FONT_LABEL_BOLD,
            text_color="#B78103",
            anchor="w"
        ).pack(fill="x", padx=12, pady=(8, 2))
        
        ctk.CTkLabel(
            warning_box,
            text="When a duplicate is uploaded, the WQAP engine moves the PDF automatically to the Duplicate PDFs Directory (data/duplicate_pdfs/) and issues a system alert.\n\nDuplicate detection relies on:\n- SHA256 Cryptographic PDF Hash\n- Exact PDF Size (Bytes)\n- Sample Identification Number\n- Lab Report Sequence Code",
            font=FONT_CAPTION,
            text_color=COLOR_TEXT,
            justify="left",
            anchor="w"
        ).pack(fill="x", padx=12, pady=(2, 8))
        
        # Recovery and detection guides
        rec_guide_lbl = ctk.CTkLabel(
            resume_card,
            text="🔄 Partial PDF Recovery & Edited Detection\n"
                 "- Partial PDF Recovery: If a pipeline stops abruptly (e.g. Metadata ✓, OCR ✓, Parameters ✓, JSON ✗, Excel ✗), the system will resume exclusively from the first missing stage.\n"
                 "- Edited PDF Detection: If a modified version of the same PDF is uploaded, the system compares hashes, preserves unchanged validated data, and extracts only new metadata parameters.",
            font=FONT_CAPTION,
            text_color=COLOR_MUTED,
            justify="left",
            anchor="w"
        )
        rec_guide_lbl.pack(fill="x", padx=20, pady=(5, 15))
        
        # --- Card 5: System Recommendation Panel ---
        self.recommend_card = ctk.CTkFrame(col1_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        self.recommend_card.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(self.recommend_card, text="System Recommendation Panel", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(15, 10))
        
        # Sensing Hardware
        cores, ram_gb = self.detect_system_hardware()
        
        hardware_info_frame = ctk.CTkFrame(self.recommend_card, fg_color="#F1F5F9", corner_radius=4)
        hardware_info_frame.pack(fill="x", padx=20, pady=(0, 10))
        
        hw_lbl = ctk.CTkLabel(
            hardware_info_frame,
            text=f"💻 Detected Hardware Parameters:\n"
                 f"  - Detected CPU Cores:  {cores} cores\n"
                 f"  - Detected RAM (Memory): {ram_gb} GB",
            font=FONT_LABEL_BOLD,
            text_color=COLOR_TEXT,
            justify="left",
            anchor="w"
        )
        hw_lbl.pack(fill="x", padx=15, pady=10)
        
        rec_info_frame = ctk.CTkFrame(self.recommend_card, fg_color="transparent")
        rec_info_frame.pack(fill="x", padx=20, pady=(5, 15))
        
        recommendations = [
            "✓ CPU Mode = Multiprocess (recommended default for high-speed OCR)",
            "✓ Batch Size = 5 (optimal ratio of speed vs memory footprint)",
            "✓ Max Workers = 2–4 (dynamically handles multiple pipelines)",
            "✓ OCR Threads = 4 (optimizes core-scaling for table digitizers)",
            "✓ Memory Threshold = 80% (secures stability and triggers GC automatically)"
        ]
        
        ctk.CTkLabel(rec_info_frame, text="Recommended WQAP Configurations:", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY, anchor="w").pack(fill="x", pady=(0, 5))
        for r in recommendations:
            lbl = ctk.CTkLabel(rec_info_frame, text=r, font=FONT_CAPTION, text_color=COLOR_SUCCESS, anchor="w", justify="left")
            lbl.pack(fill="x", pady=2)
            
        # --- Card 7: System & License Information ---
        self.sys_info_card = ctk.CTkFrame(col1_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        self.sys_info_card.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(self.sys_info_card, text="System & License Information", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(15, 10))
        
        # System Info Labels
        import socket
        import platform
        from src.database.performance_monitor import get_device_id
        
        dev_name = socket.gethostname()
        dev_id = get_device_id()
        os_version = f"{platform.system()} {platform.release()}"
        
        sys_info_text = (
            f"System Name : {dev_name}\n"
            f"System UUID   : {dev_id}\n"
            f"Operating System : {os_version}"
        )
        
        ctk.CTkLabel(
            self.sys_info_card,
            text="System Information:",
            font=FONT_LABEL_BOLD,
            text_color=COLOR_PRIMARY,
            anchor="w"
        ).pack(fill="x", padx=20, pady=(5, 2))
        
        ctk.CTkLabel(
            self.sys_info_card,
            text=sys_info_text,
            font=FONT_MONO,
            text_color=COLOR_TEXT,
            justify="left",
            anchor="w"
        ).pack(fill="x", padx=30, pady=(0, 10))
        
        # License Info
        ctk.CTkLabel(
            self.sys_info_card,
            text="License Information:",
            font=FONT_LABEL_BOLD,
            text_color=COLOR_PRIMARY,
            anchor="w"
        ).pack(fill="x", padx=20, pady=(5, 2))
        
        lic_info_text = (
            f"Licensed System UUID:\n"
            f"{dev_id}"
        )
        
        ctk.CTkLabel(
            self.sys_info_card,
            text=lic_info_text,
            font=FONT_MONO,
            text_color=COLOR_TEXT,
            justify="left",
            anchor="w"
        ).pack(fill="x", padx=30, pady=(0, 15))
            
        # --- Card 6: Settings Explanation Guide (Collapsible) ---
        self.guide_frame = CollapsibleFrame(col1_frame, title="📘 Settings Explanation Guide")
        self.guide_frame.pack(fill="x", pady=(0, 15))
        
        guide_text = (
            "This guide assists laboratory operators in tuning execution speeds:\n\n"
            "■ Batch Size\n"
            "Sets how many PDFs process as a grouped run. Larger batches boost overall throughput but demand more RAM.\n\n"
            "■ Max Workers\n"
            "Configures concurrent pipeline threads. Set to 1 for diagnostic safety; increase to 2-4 for concurrent pipelines.\n\n"
            "■ OCR Threads\n"
            "Allocates processing threads inside the PaddleOCR system. High thread count accelerates printed PDF processing.\n\n"
            "■ Timeout\n"
            "Seconds allowed before a heavy/damaged PDF is aborted, preventing engine locks.\n\n"
            "■ Retry Count\n"
            "Maximum automatic retry attempts for intermediate glitches (network, SQLite lock, etc.) before registering failure.\n\n"
            "■ Memory Threshold\n"
            "Defines high-water RAM usage. Exceeding this triggers automatic cache clear, worker reductions, and Python Garbage Collection.\n\n"
            "■ CPU Operating Modes\n"
            "- Single: Safest for testing/debugging. Processes one PDF at a time.\n"
            "- ThreadPool: Multi-threaded inside one process. Great for Save_As_PDFs.\n"
            "- Multiprocess: Spawns independent sub-processes. Recommended for bulk OCR runs.\n\n"
            "■ Smart Resume Processing\n"
            "Maintains a state tracker per PDF. Prevents duplicate tasks, and recovers from middle points seamlessly."
        )
        
        lbl_guide = ctk.CTkLabel(
            self.guide_frame.content_frame,
            text=guide_text,
            font=FONT_LABEL,
            text_color=COLOR_TEXT,
            justify="left",
            anchor="w",
            wraplength=520
        )
        lbl_guide.pack(fill="both", expand=True, padx=5, pady=5)
        
        # 3. BOTTOM BUTTONS ACTION BAR
        actions_bar = ctk.CTkFrame(self, fg_color=COLOR_HEADER, border_width=1, border_color=COLOR_BORDER, height=60, corner_radius=0)
        actions_bar.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        
        btn_save = ctk.CTkButton(
            actions_bar,
            text="Save Settings",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_SECONDARY,
            height=36,
            corner_radius=4,
            command=self.save_performance_config_ui
        )
        btn_save.pack(side="left", padx=(20, 10), pady=12)
        
        btn_reset = ctk.CTkButton(
            actions_bar,
            text="Reset Defaults",
            font=FONT_LABEL,
            fg_color=COLOR_SIDEBAR,
            hover_color="#D1D9E6",
            text_color=COLOR_TEXT,
            height=36,
            corner_radius=4,
            command=self.reset_performance_config_ui
        )
        btn_reset.pack(side="left", padx=10, pady=12)
        
        btn_apply = ctk.CTkButton(
            actions_bar,
            text="Apply Runtime Settings",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_SUCCESS,
            hover_color="#218838",
            height=36,
            corner_radius=4,
            command=self.apply_performance_config_ui
        )
        btn_apply.pack(side="left", padx=10, pady=12)

    def update_wraplengths(self, event, labels):
        card_width = event.width
        padding = 45
        wl = max(100, card_width - padding)
        for lbl in labels:
            try:
                lbl.configure(wraplength=wl)
            except Exception:
                pass

    def detect_system_hardware(self):
        """Dynamically captures system hardware values on Windows machines."""
        try:
            cores = os.cpu_count() or 4
        except Exception:
            cores = 4
            
        try:
            import psutil
            ram_gb = round(psutil.virtual_memory().total / (1024 ** 3), 1)
        except ImportError:
            try:
                import sys
                extra_args = {}
                if sys.platform == 'win32':
                    extra_args['creationflags'] = 0x08000000
                output = subprocess.check_output("wmic computersystem get TotalPhysicalMemory", shell=True, **extra_args)
                ram_bytes = int(output.decode().split()[1])
                ram_gb = round(ram_bytes / (1024 ** 3), 1)
            except Exception:
                ram_gb = 16.0
                
        return cores, ram_gb

    def save_performance_config_ui(self):
        try:
            batch_sz = int(self.entry_batch_size.get())
            max_wk = int(self.entry_max_workers.get())
            ocr_th = int(self.entry_ocr_threads.get())
            t_out = int(self.entry_timeout.get())
            retries = int(self.entry_retry_count.get())
            mem_th = int(self.entry_memory_threshold.get())
            
            # Validation
            if not (1 <= batch_sz <= 100):
                raise ValueError("Batch size must be between 1 and 100.")
            if not (1 <= max_wk <= 64):
                raise ValueError("Max Workers must be between 1 and 64.")
            if not (1 <= ocr_th <= 32):
                raise ValueError("OCR Threads must be between 1 and 32.")
            if not (10 <= t_out <= 3600):
                raise ValueError("Timeout must be between 10 and 3600 seconds.")
            if not (0 <= retries <= 10):
                raise ValueError("Retry count must be between 0 and 10.")
            if not (10 <= mem_th <= 99):
                raise ValueError("Memory Threshold must be between 10% and 99%.")
                
            self.config_manager.set_val("performance_config", "batch_size", batch_sz)
            self.config_manager.set_val("performance_config", "max_workers", max_wk)
            self.config_manager.set_val("performance_config", "ocr_threads", ocr_th)
            self.config_manager.set_val("performance_config", "timeout", t_out)
            self.config_manager.set_val("performance_config", "retry_count", retries)
            self.config_manager.set_val("performance_config", "memory_threshold", mem_th)
            self.config_manager.set_val("performance_config", "cpu_mode", self.option_cpu_mode.get().lower())
            self.config_manager.set_val("performance_config", "smart_resume_processing", self.var_smart_resume.get())
            
            if self.config_manager.save_config("performance_config"):
                messagebox.showinfo("Success", "Operational performance configurations saved successfully.")
                log_application_message("Operational performance configuration saved.")
            else:
                messagebox.showerror("Error", "Failed to write performance configurations.")
        except Exception as e:
            messagebox.showerror("Validation Error", f"Failed to save settings: {e}")
            
    def reset_performance_config_ui(self):
        try:
            default_settings = self.config_manager.get_defaults("performance_config")
            for k, v in default_settings.items():
                self.config_manager.set_val("performance_config", k, v)
                
            if self.config_manager.save_config("performance_config"):
                # Reload UI fields
                self.entry_batch_size.delete(0, "end")
                self.entry_batch_size.insert(0, str(default_settings["batch_size"]))
                self.entry_max_workers.delete(0, "end")
                self.entry_max_workers.insert(0, str(default_settings["max_workers"]))
                self.entry_ocr_threads.delete(0, "end")
                self.entry_ocr_threads.insert(0, str(default_settings["ocr_threads"]))
                self.entry_timeout.delete(0, "end")
                self.entry_timeout.insert(0, str(default_settings["timeout"]))
                self.entry_retry_count.delete(0, "end")
                self.entry_retry_count.insert(0, str(default_settings["retry_count"]))
                self.entry_memory_threshold.delete(0, "end")
                self.entry_memory_threshold.insert(0, str(default_settings["memory_threshold"]))
                
                cpu_mode = default_settings["cpu_mode"]
                if cpu_mode == "single":
                    self.option_cpu_mode.set("Single")
                elif cpu_mode == "threadpool":
                    self.option_cpu_mode.set("ThreadPool")
                else:
                    self.option_cpu_mode.set("Multiprocess")
                    
                self.var_smart_resume.set(default_settings["smart_resume_processing"])
                
                messagebox.showinfo("Success", "Settings reset to laboratory defaults.")
                log_application_message("Settings reset to laboratory defaults.")
            else:
                messagebox.showerror("Error", "Failed to save configuration.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to reset: {e}")
            
    def apply_performance_config_ui(self):
        self.save_performance_config_ui()
        messagebox.showinfo("Runtime Settings Applied", "Settings have been dynamically loaded into the active WQAP execution engine.")
