# src/ui/upload_page.py
import os
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from src.ui.theme import *
from src.config.config_manager import ConfigManager

class UploadPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.config_manager = ConfigManager()
        
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Section Header
        lbl = ctk.CTkLabel(
            self, 
            text="📤 Step 1: Upload Laboratory PDFs", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        lbl.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 10))
        
        # Ingest controls
        box = ctk.CTkFrame(self, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        box.grid(row=1, column=0, sticky="ew", padx=10, pady=10)
        
        desc = ctk.CTkLabel(
            box, 
            text="📁 Select raw PDF water analysis reports to ingest them into the platform queue.", 
            font=FONT_LABEL,
            text_color=COLOR_TEXT
        )
        desc.pack(side="left", padx=25, pady=25)
        
        btn_select = ctk.CTkButton(
            box,
            text="Browse & Upload PDFs",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_SECONDARY,
            height=36,
            corner_radius=6,
            command=self.copy_pdf_files
        )
        btn_select.pack(side="right", padx=25, pady=15)
        
        # Ingestion Queue Table Frame (Clinical layout)
        queue_frame = ctk.CTkFrame(self, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        queue_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=(10, 10))
        queue_frame.grid_rowconfigure(1, weight=1)
        queue_frame.grid_columnconfigure(0, weight=1)
        
        q_title = ctk.CTkLabel(
            queue_frame, 
            text="⏳ Ingestion Queue (Awaiting Validation & Classification)", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        q_title.grid(row=0, column=0, sticky="w", padx=20, pady=15)
        
        # Scrollable table container
        table_container = ctk.CTkScrollableFrame(queue_frame, fg_color="transparent")
        table_container.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        table_container.grid_columnconfigure(0, weight=1)
        
        # Headers frame
        headers = ["PDF Name", "Size (MB)", "Status"]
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
            
        # Get raw files
        queued_files = self.get_queued_files()
        if not queued_files:
            empty_lbl = ctk.CTkLabel(
                table_container, 
                text="The upload queue is empty. Upload PDFs to get started.", 
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=COLOR_MUTED
            )
            empty_lbl.grid(row=1, column=0, pady=40)
        else:
            for row_idx, f_info in enumerate(queued_files, start=1):
                row_bg = "#FFFFFF" if row_idx % 2 == 0 else "#F8FAFC"
                row_frame = ctk.CTkFrame(table_container, fg_color=row_bg, height=32, corner_radius=0)
                row_frame.grid(row=row_idx, column=0, sticky="ew", pady=1)
                row_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="col")
                
                name_lbl = ctk.CTkLabel(row_frame, text=f_info["name"], font=FONT_LABEL, text_color=COLOR_TEXT)
                name_lbl.grid(row=0, column=0, padx=12, pady=4, sticky="w")
                
                size_lbl = ctk.CTkLabel(row_frame, text=f"{f_info['size']} MB", font=FONT_LABEL, text_color=COLOR_MUTED)
                size_lbl.grid(row=0, column=1, padx=12, pady=4, sticky="w")
                
                status_lbl = ctk.CTkLabel(row_frame, text="Awaiting Validation", font=FONT_LABEL, text_color=COLOR_WARNING)
                status_lbl.grid(row=0, column=2, padx=12, pady=4, sticky="w")
 
    def get_queued_files(self):
        raw_dir = self.config_manager.get_val("paths", "uploads_dir", "data/input_pdfs")
        if not os.path.exists(raw_dir):
            return []
        files = []
        for f in os.listdir(raw_dir):
            if f.lower().endswith(".pdf"):
                path = os.path.join(raw_dir, f)
                try:
                     size_mb = round(os.path.getsize(path) / (1024 * 1024), 2)
                     files.append({"name": f, "size": size_mb})
                except Exception:
                     pass
        return files
 
    def copy_pdf_files(self):
        files = filedialog.askopenfilenames(filetypes=[("PDFs", "*.pdf")])
        if not files:
            return
        
        raw_dir = self.config_manager.get_val("paths", "uploads_dir", "data/input_pdfs")
        os.makedirs(raw_dir, exist_ok=True)
        copied_count = 0
        
        for file in files:
            dest = os.path.join(raw_dir, os.path.basename(file))
            try:
                shutil.copy2(file, dest)
                copied_count += 1
            except Exception as e:
                messagebox.showerror("Error", f"Failed to copy file {os.path.basename(file)}: {e}")
                
        messagebox.showinfo("Success", f"Successfully loaded {copied_count} PDFs into the Ingestion Queue.\nProceed to 'Validate Inputs' to run classification.")
        self.controller.switch_panel("Upload PDFs")
