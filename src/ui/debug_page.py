# src/ui/debug_page.py
import os
import sys
import json
import sqlite3
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from PIL import Image
from src.ui.theme import *
from src.config.config_manager import ConfigManager
from src.database.database_manager import (
    get_application_logs,
    get_audit_logs,
    log_application_message,
    init_db
)
from src.automation.pdf_watcher import start_pdf_watcher, stop_pdf_watcher

class DebugPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.config_manager = ConfigManager()
        self.active_file_path = None
        
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Section Header
        lbl = ctk.CTkLabel(
            self, 
            text="🛠️ Consolidated Advanced Debug & Developers Suite", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        lbl.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 10))
        
        # Build Tabview
        self.debug_tabview = ctk.CTkTabview(self, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER)
        self.debug_tabview.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 20))
        
        # Define tabs
        self.debug_tabview.add("Pipeline Settings")
        self.debug_tabview.add("System Diagnostics")
        self.debug_tabview.add("Configuration Editor")
        self.debug_tabview.add("Workspace Explorer")
        self.debug_tabview.add("Script Editor")
        self.debug_tabview.add("SQLite Logs")
        self.debug_tabview.add("Background Watchdog")
        self.debug_tabview.add("Live Processing Logs")
        self.debug_tabview.add("OCR Debug Viewer")
        self.debug_tabview.add("Garbage Collection Inspector")
        self.debug_tabview.add("Intermediate Output Viewer")
        
        # Setup tabs
        self.setup_pipeline_settings_tab(self.debug_tabview.tab("Pipeline Settings"))
        self.setup_system_diagnostics_tab(self.debug_tabview.tab("System Diagnostics"))
        self.setup_config_editor_tab(self.debug_tabview.tab("Configuration Editor"))
        self.setup_workspace_explorer_tab(self.debug_tabview.tab("Workspace Explorer"))
        self.setup_script_editor_tab(self.debug_tabview.tab("Script Editor"))
        self.setup_system_logs_tab(self.debug_tabview.tab("SQLite Logs"))
        self.setup_watchdog_tab(self.debug_tabview.tab("Background Watchdog"))
        self.setup_live_logs_tab(self.debug_tabview.tab("Live Processing Logs"))
        self.setup_ocr_debug_tab(self.debug_tabview.tab("OCR Debug Viewer"))
        self.setup_gc_inspector_tab(self.debug_tabview.tab("Garbage Collection Inspector"))
        self.setup_intermediate_viewer_tab(self.debug_tabview.tab("Intermediate Output Viewer"))

    # =================================================================
    # TAB: PIPELINE SETTINGS
    # =================================================================
    def setup_pipeline_settings_tab(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        box = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        box.pack(fill="both", expand=True, padx=15, pady=15)
        
        title = ctk.CTkLabel(
            box, 
            text="🛠️ Pipeline Modular Components Settings", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        title.pack(anchor="w", padx=25, pady=20)
        
        pipelines_data = self.config_manager.get_config("pipelines")
        self.pipeline_vars = {}
        for key, val in pipelines_data.items():
            var = tk.BooleanVar(value=bool(val))
            chk = ctk.CTkCheckBox(
                box, 
                text=key.replace("_", " ").title(), 
                variable=var, 
                font=FONT_LABEL
            )
            chk.pack(anchor="w", pady=10, padx=45)
            self.pipeline_vars[key] = var
            
        btn_save = ctk.CTkButton(
            box,
            text="Save Pipeline Configurations",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
            height=36,
            corner_radius=6,
            command=self.save_pipeline_config
        )
        btn_save.pack(pady=25, padx=45, anchor="w")

    def save_pipeline_config(self):
        for key, var in self.pipeline_vars.items():
            self.config_manager.set_val("pipelines", key, var.get())
            
        if self.config_manager.save_config("pipelines"):
            messagebox.showinfo("Success", "Pipeline configurations saved successfully.")
            log_application_message("Pipeline configurations saved.")
        else:
            messagebox.showerror("Error", "Failed to save pipeline configs.")

    # =================================================================
    # TAB: SYSTEM DIAGNOSTICS
    # =================================================================
    def setup_system_diagnostics_tab(self, parent):
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        container = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        container.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        container.grid_rowconfigure(1, weight=1)

        title = ctk.CTkLabel(
            container,
            text="🧪 System Diagnostics",
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        title.grid(row=0, column=0, sticky="w", padx=20, pady=(20, 10))

        self.diagnostics_frame = ctk.CTkFrame(container, fg_color="transparent")
        self.diagnostics_frame.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 15))
        self.diagnostics_frame.grid_columnconfigure(0, weight=1)

        self.diagnostic_labels = {}
        self._create_diagnostic_row("Application Version", "application_version")
        self._create_diagnostic_row("Tesseract Status", "tesseract")
        self._create_diagnostic_row("Tessdata Status", "tessdata")
        self._create_diagnostic_row("Poppler Status", "poppler")
        self._create_diagnostic_row("OCR Models Status", "models")
        self._create_diagnostic_row("Configuration Status", "configs")

        refresh_btn = ctk.CTkButton(
            container,
            text="Refresh Diagnostics",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_SECONDARY,
            height=34,
            corner_radius=6,
            command=self.refresh_system_diagnostics
        )
        refresh_btn.grid(row=2, column=0, sticky="e", padx=20, pady=(0, 20))

        self.refresh_system_diagnostics()

    def _create_diagnostic_row(self, label_text, field_key):
        row = ctk.CTkFrame(self.diagnostics_frame, fg_color="transparent")
        row.grid(sticky="ew", pady=10)
        row.grid_columnconfigure(1, weight=1)

        lbl = ctk.CTkLabel(row, text=label_text + ":", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT)
        lbl.grid(row=0, column=0, sticky="w")

        value_lbl = ctk.CTkLabel(row, text="Checking...", font=FONT_LABEL, text_color=COLOR_TEXT)
        value_lbl.grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.diagnostic_labels[field_key] = value_lbl

    def refresh_system_diagnostics(self):
        status = self.config_manager.validate_startup_dependencies()
        self.diagnostic_labels["application_version"].configure(text=status.get("application_version", "Unknown"))

        tess_exec = status.get("tesseract_executable", "Missing")
        tess_ok = os.path.isfile(tess_exec)
        self.diagnostic_labels["tesseract"].configure(
            text=("Installed" if tess_ok else "Missing") + f" — {os.path.basename(tess_exec)}"
        )

        tessdata_dir = status.get("tessdata_dir", "Missing")
        tessdata_ok = os.path.isdir(tessdata_dir)
        self.diagnostic_labels["tessdata"].configure(
            text=("Available" if tessdata_ok else "Missing") + f" — {tessdata_dir}"
        )

        poppler_dir = status.get("poppler_bin_dir", "Missing")
        poppler_ok = os.path.isdir(poppler_dir) and os.path.isfile(os.path.join(poppler_dir, "pdfinfo.exe"))
        self.diagnostic_labels["poppler"].configure(
            text=("Available" if poppler_ok else "Missing") + f" — {poppler_dir}"
        )

        model_rows = status.get("models", [])
        if model_rows:
            model_details = []
            for model in model_rows:
                if model["valid"]:
                    model_details.append(f"OK ({os.path.basename(model['path'])})")
                else:
                    model_details.append(f"Missing files in {os.path.basename(model['path'])}")
            self.diagnostic_labels["models"].configure(text="; ".join(model_details))
        else:
            self.diagnostic_labels["models"].configure(text="No model status available")

        config_paths = self.config_manager.get_required_config_files()
        missing_configs = [os.path.basename(p) for p in config_paths if not os.path.isfile(p)]
        self.diagnostic_labels["configs"].configure(
            text=("All valid" if not missing_configs else "Missing: " + ", ".join(missing_configs))
        )

    # =================================================================
    # TAB: CONFIGURATION EDITOR
    # =================================================================
    def setup_config_editor_tab(self, parent):
        parent.grid_rowconfigure(2, weight=1)
        parent.grid_columnconfigure(0, weight=1)
        
        selector_frame = ctk.CTkFrame(parent, fg_color="transparent")
        selector_frame.grid(row=0, column=0, sticky="ew", padx=15, pady=5)
        
        sel_lbl = ctk.CTkLabel(selector_frame, text="Select Configuration File:", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        sel_lbl.pack(side="left", padx=5)
        
        configs_dir = os.path.join(self.config_manager.base_dir, "configs")
        files = [f for f in os.listdir(configs_dir) if f.endswith(".json")]
        if not files:
            files = ["No files found"]
            
        self.config_selector = ctk.CTkOptionMenu(
            selector_frame, 
            values=files,
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_SECONDARY,
            button_hover_color=COLOR_PRIMARY,
            corner_radius=6,
            command=self.load_config_to_editor
        )
        self.config_selector.pack(side="left", padx=10)
        
        act_frame = ctk.CTkFrame(parent, fg_color="transparent")
        act_frame.grid(row=1, column=0, sticky="ew", padx=15, pady=5)
        
        btn_save = ctk.CTkButton(
            act_frame,
            text="💾 Save Configuration",
            font=FONT_LABEL_BOLD,
            height=30,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
            corner_radius=6,
            command=self.save_config_from_editor
        )
        btn_save.pack(side="left", padx=5)
        
        btn_reload = ctk.CTkButton(
            act_frame,
            text="🔄 Reload File",
            font=FONT_LABEL,
            height=30,
            fg_color=COLOR_SIDEBAR, hover_color="#D1D9E6",
            text_color=COLOR_TEXT,
            corner_radius=6,
            command=lambda: self.load_config_to_editor(self.config_selector.get())
        )
        btn_reload.pack(side="left", padx=5)
        
        editor_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        editor_frame.grid(row=2, column=0, sticky="nsew", padx=15, pady=(5, 15))
        editor_frame.grid_rowconfigure(0, weight=1)
        editor_frame.grid_columnconfigure(0, weight=1)
        
        self.config_textbox = ctk.CTkTextbox(
            editor_frame, 
            font=FONT_MONO,
            fg_color="#FFFFFF",
            text_color=COLOR_TEXT,
            border_width=0
        )
        self.config_textbox.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        
        if files and files[0] != "No files found":
            self.load_config_to_editor(files[0])

    def load_config_to_editor(self, filename):
        if filename == "No files found":
            return
            
        path = filename if os.path.exists(filename) else os.path.join(self.config_manager.configs_dir, filename)
        self.active_file_path = path
        
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.config_textbox.delete("1.0", "end")
            self.config_textbox.insert("1.0", content)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load configuration: {e}")

    def save_config_from_editor(self):
        if not self.active_file_path:
            return
            
        content = self.config_textbox.get("1.0", "end-1c")
        
        try:
            json.loads(content)
        except Exception as ex:
            messagebox.showerror("Invalid JSON", f"Format validation failed! Please check syntax:\n{ex}")
            return
            
        try:
            with open(self.active_file_path, "w", encoding="utf-8") as f:
                f.write(content)
            messagebox.showinfo("Saved", "Configuration file saved successfully.")
            log_application_message(f"Saved configuration file: {os.path.basename(self.active_file_path)}")
            # Clear config manager cache for reload
            self.config_manager.load_all_configs()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save configuration: {e}")

    # =================================================================
    # TAB: WORKSPACE EXPLORER
    # =================================================================
    def setup_workspace_explorer_tab(self, parent):
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)
        
        tree_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        tree_frame.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        self.tree_scrollable = ctk.CTkScrollableFrame(tree_frame, fg_color="transparent")
        self.tree_scrollable.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        
        self.expanded_folders = set()
        self.expanded_folders.add(".") 
        self.render_directory_tree()

    def render_directory_tree(self):
        for child in self.tree_scrollable.winfo_children():
            child.destroy()
        self.draw_tree_node(".", level=0)

    def draw_tree_node(self, current_dir, level):
        try:
            items = sorted(os.listdir(current_dir))
        except Exception:
            return
            
        for item in items:
            if item in [".git", "venv310", ".gemini", "__pycache__", ".ipynb_checkpoints", "scratch"]:
                continue
                
            full_path = os.path.join(current_dir, item)
            is_dir = os.path.isdir(full_path)
            
            indent = "    " * level
            icon = "📁" if is_dir else "📄"
            if is_dir and full_path in self.expanded_folders:
                icon = "📂"
                
            btn_text = f"{indent}{icon}  {item}"
            
            node_btn = ctk.CTkButton(
                self.tree_scrollable,
                text=btn_text,
                anchor="w",
                font=FONT_LABEL,
                fg_color="transparent",
                text_color=COLOR_PRIMARY if is_dir else COLOR_TEXT,
                hover_color="#E1E7EF",
                height=26,
                corner_radius=4,
                command=lambda p=full_path, d=is_dir: self.on_tree_node_click(p, d)
            )
            node_btn.pack(fill="x", anchor="w", pady=1)
            
            if is_dir and full_path in self.expanded_folders:
                self.draw_tree_node(full_path, level + 1)

    def on_tree_node_click(self, path, is_dir):
        if is_dir:
            if path in self.expanded_folders:
                self.expanded_folders.remove(path)
            else:
                self.expanded_folders.add(path)
            self.render_directory_tree()
        else:
            self.open_file_in_editor(path)
            self.debug_tabview.set("Script Editor")

    # =================================================================
    # TAB: SCRIPT EDITOR
    # =================================================================
    def setup_script_editor_tab(self, parent):
        parent.grid_rowconfigure(2, weight=1)
        parent.grid_columnconfigure(0, weight=1)
        
        self.editor_path_lbl = ctk.CTkLabel(
            parent, 
            text="No active script loaded. Select a file from the Workspace Explorer tab.", 
            font=FONT_LABEL,
            text_color=COLOR_MUTED
        )
        self.editor_path_lbl.grid(row=0, column=0, sticky="w", padx=15, pady=5)
        
        act_frame = ctk.CTkFrame(parent, fg_color="transparent")
        act_frame.grid(row=1, column=0, sticky="ew", padx=15, pady=5)
        
        self.btn_save_script = ctk.CTkButton(
            act_frame,
            text="💾 Save",
            font=FONT_LABEL_BOLD,
            width=90,
            height=30,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
            corner_radius=6,
            state="disabled",
            command=self.save_script_content
        )
        self.btn_save_script.pack(side="left", padx=5)
        
        self.btn_reload_script = ctk.CTkButton(
            act_frame,
            text="🔄 Reload",
            font=FONT_LABEL,
            width=90,
            height=30,
            fg_color=COLOR_SIDEBAR, hover_color="#D1D9E6",
            text_color=COLOR_TEXT,
            corner_radius=6,
            state="disabled",
            command=self.reload_script_content
        )
        self.btn_reload_script.pack(side="left", padx=5)
        
        self.btn_run_script = ctk.CTkButton(
            act_frame,
            text="▶ Run File",
            font=FONT_LABEL_BOLD,
            width=100,
            height=30,
            fg_color=COLOR_SUCCESS, hover_color="#218838",
            corner_radius=6,
            state="disabled",
            command=self.run_active_script
        )
        self.btn_run_script.pack(side="left", padx=5)
        
        editor_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        editor_frame.grid(row=2, column=0, sticky="nsew", padx=15, pady=(5, 15))
        editor_frame.grid_rowconfigure(0, weight=1)
        editor_frame.grid_columnconfigure(0, weight=1)
        
        self.script_textbox = ctk.CTkTextbox(
            editor_frame, 
            font=FONT_MONO,
            fg_color="#FFFFFF",
            text_color=COLOR_TEXT,
            border_width=0
        )
        self.script_textbox.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)

    def open_file_in_editor(self, filepath):
        self.active_file_path = filepath
        self.editor_path_lbl.configure(text=f"Editing: {filepath}", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            self.script_textbox.delete("1.0", "end")
            self.script_textbox.insert("1.0", content)
            
            self.btn_save_script.configure(state="normal")
            self.btn_reload_script.configure(state="normal")
            if filepath.lower().endswith(".py"):
                self.btn_run_script.configure(state="normal")
            else:
                self.btn_run_script.configure(state="disabled")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to read file: {e}")

    def save_script_content(self):
        if not self.active_file_path:
            return
        content = self.script_textbox.get("1.0", "end-1c")
        try:
            with open(self.active_file_path, "w", encoding="utf-8") as f:
                f.write(content)
            messagebox.showinfo("Saved", "Script file successfully saved.")
            log_application_message(f"Saved script file: {os.path.basename(self.active_file_path)}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save script: {e}")

    def reload_script_content(self):
        if self.active_file_path:
            self.open_file_in_editor(self.active_file_path)

    def run_active_script(self):
        if not self.active_file_path or not self.active_file_path.lower().endswith(".py"):
            return
            
        script_name = os.path.basename(self.active_file_path)
        self.controller.append_live_log(f"Running script: {script_name}...")
        self.controller.indicator_color.configure(text_color=COLOR_WARNING)
        self.controller.indicator_text.configure(text="RUNNING SCRIPT...")
        
        def run_thread():
            try:
                import sys
                extra_args = {}
                if sys.platform == 'win32':
                    extra_args['creationflags'] = 0x08000000
                py_exec = os.path.join("venv310", "Scripts", "python")
                if not os.path.exists(py_exec):
                    py_exec = sys.executable
                    
                process = subprocess.Popen(
                    [py_exec, self.active_file_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    **extra_args
                )
                
                for line in process.stdout:
                    clean_line = line.strip()
                    if clean_line:
                        self.controller.append_live_log(f"[{script_name}] {clean_line}")
                        
                process.wait()
                self.controller.append_live_log(f"Execution of {script_name} completed with exit code: {process.returncode}")
            except Exception as e:
                self.controller.append_live_log(f"Failed to execute script {script_name}: {e}")
            finally:
                self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
                self.controller.indicator_text.configure(text="SYSTEM READY")
                
        threading.Thread(target=run_thread, daemon=True).start()

    # =================================================================
    # TAB: SQLITE LOGS
    # =================================================================
    def setup_system_logs_tab(self, parent):
        parent.grid_rowconfigure(1, weight=1)
        parent.grid_columnconfigure(0, weight=1)
        
        sel_frame = ctk.CTkFrame(parent, fg_color="transparent")
        sel_frame.grid(row=0, column=0, sticky="ew", padx=15, pady=5)
        
        lbl = ctk.CTkLabel(sel_frame, text="Select SQLite Log Database Table:", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        lbl.pack(side="left", padx=5)
        
        self.sqlite_logs_table_selector = ctk.CTkOptionMenu(
            sel_frame,
            values=["WQAP Audit Logs", "Application System Logs"],
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_SECONDARY,
            corner_radius=6,
            command=self.load_sqlite_logs_view
        )
        self.sqlite_logs_table_selector.pack(side="left", padx=10)
        
        self.sqlite_logs_table_container = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        self.sqlite_logs_table_container.grid(row=1, column=0, sticky="nsew", padx=15, pady=(5, 15))
        self.sqlite_logs_table_container.grid_rowconfigure(0, weight=1)
        self.sqlite_logs_table_container.grid_columnconfigure(0, weight=1)
        
        self.load_sqlite_logs_view("WQAP Audit Logs")

    def load_sqlite_logs_view(self, selection):
        for child in self.sqlite_logs_table_container.winfo_children():
            child.destroy()
            
        scroll = ctk.CTkScrollableFrame(self.sqlite_logs_table_container, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        scroll.grid_columnconfigure(0, weight=1)
        
        if selection == "Application System Logs":
            header_frame = ctk.CTkFrame(scroll, fg_color="#EEF2F6", height=32, corner_radius=4)
            header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))
            header_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="col")
            
            ctk.CTkLabel(header_frame, text="Timestamp", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=12, pady=4)
            ctk.CTkLabel(header_frame, text="Log Level", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=1, sticky="w", padx=12, pady=4)
            ctk.CTkLabel(header_frame, text="Event Message", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=2, sticky="w", padx=12, pady=4)
            
            db_logs = get_application_logs(100)
            for idx, item in enumerate(db_logs, start=1):
                row_bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
                row_frame = ctk.CTkFrame(scroll, fg_color=row_bg, height=32, corner_radius=0)
                row_frame.grid(row=idx, column=0, sticky="ew", pady=1)
                row_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="col")
                
                ctk.CTkLabel(row_frame, text=item["timestamp"], font=FONT_MONO, text_color=COLOR_MUTED).grid(row=0, column=0, sticky="w", padx=12, pady=4)
                c_color = COLOR_PRIMARY if item["log_level"] == "INFO" else COLOR_FAILURE
                ctk.CTkLabel(row_frame, text=item["log_level"], font=FONT_LABEL_BOLD, text_color=c_color).grid(row=0, column=1, sticky="w", padx=12, pady=4)
                ctk.CTkLabel(row_frame, text=item["message"], font=FONT_LABEL, text_color=COLOR_TEXT).grid(row=0, column=2, sticky="w", padx=12, pady=4)
                
        else: 
            header_frame = ctk.CTkFrame(scroll, fg_color="#EEF2F6", height=32, corner_radius=4)
            header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))
            header_frame.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1, uniform="col")
            
            ctk.CTkLabel(header_frame, text="Created At", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=10, pady=4)
            ctk.CTkLabel(header_frame, text="Batch ID", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=1, sticky="w", padx=10, pady=4)
            ctk.CTkLabel(header_frame, text="Pipeline Stage", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=2, sticky="w", padx=10, pady=4)
            ctk.CTkLabel(header_frame, text="Duration", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=3, sticky="w", padx=10, pady=4)
            ctk.CTkLabel(header_frame, text="Resource profile", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=4, sticky="w", padx=10, pady=4)
            ctk.CTkLabel(header_frame, text="Status", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=5, sticky="w", padx=10, pady=4)
            
            audit_logs = get_audit_logs(100)
            if not audit_logs:
                ctk.CTkLabel(scroll, text="No audit logs recorded yet in SQLite.", font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"), text_color=COLOR_MUTED).grid(row=1, column=0, columnspan=6, pady=40)
            else:
                for idx, item in enumerate(audit_logs, start=1):
                    row_bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
                    row_frame = ctk.CTkFrame(scroll, fg_color=row_bg, height=32, corner_radius=0)
                    row_frame.grid(row=idx, column=0, sticky="ew", pady=1)
                    row_frame.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1, uniform="col")
                    
                    ctk.CTkLabel(row_frame, text=item["created_at"], font=FONT_MONO, text_color=COLOR_MUTED).grid(row=0, column=0, sticky="w", padx=10, pady=4)
                    ctk.CTkLabel(row_frame, text=item["batch_id"] or "N/A", font=FONT_LABEL, text_color=COLOR_TEXT).grid(row=0, column=1, sticky="w", padx=10, pady=4)
                    ctk.CTkLabel(row_frame, text=item["pipeline_used"] or "Unknown", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).grid(row=0, column=2, sticky="w", padx=10, pady=4)
                    ctk.CTkLabel(row_frame, text=f"{item['processing_time'] or 0.0:.2f}s", font=FONT_LABEL, text_color=COLOR_TEXT).grid(row=0, column=3, sticky="w", padx=10, pady=4)
                    
                    mem_lbl = f"RAM: {item['memory_usage'] or 0.0:.1f}% | CPU: {item['cpu_usage'] or 0.0:.1f}%"
                    ctk.CTkLabel(row_frame, text=mem_lbl, font=FONT_LABEL, text_color=COLOR_MUTED).grid(row=0, column=4, sticky="w", padx=10, pady=4)
                    
                    status = (item["processing_status"] or "SUCCESS").upper()
                    s_color = COLOR_SUCCESS if "SUCCESS" in status or "ACTIVE" in status else COLOR_FAILURE
                    ctk.CTkLabel(row_frame, text=status, font=FONT_LABEL_BOLD, text_color=s_color).grid(row=0, column=5, sticky="w", padx=10, pady=4)

    # =================================================================
    # TAB: BACKGROUND WATCHDOG
    # =================================================================
    def setup_watchdog_tab(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        box = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        box.pack(fill="both", expand=True, padx=15, pady=15)
        
        title = ctk.CTkLabel(
            box, 
            text="🛠️ Watchdog Automated Services Control", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        title.pack(anchor="w", padx=25, pady=20)
        
        self.watchdog_switch = ctk.CTkSwitch(
            box,
            text="Enable Background PDF Auto-Processing Monitor",
            variable=self.controller.watchdog_enabled,
            font=FONT_LABEL_BOLD,
            text_color=COLOR_TEXT,
            progress_color=COLOR_SUCCESS,
            command=self.toggle_watchdog
        )
        self.watchdog_switch.pack(anchor="w", padx=45, pady=15)
        
        info = ctk.CTkLabel(
            box,
            text="System Settings Info:\n"
                 "- Monitored Folder: data/input_pdfs/\n"
                 "- SQLite Database File: data/laboratory.db\n"
                 "- Extraction Engines: OCR (PaddleOCR) & Native Text Parsers",
            font=ctk.CTkFont(family="Segoe UI", size=11, slant="italic"),
            text_color=COLOR_MUTED,
            justify="left"
        )
        info.pack(anchor="w", padx=45, pady=25)

    def toggle_watchdog(self):
        enabled = self.controller.watchdog_enabled.get()
        if enabled:
            start_success = start_pdf_watcher(
                ui_log_callback=self.controller.append_live_log,
                ui_refresh_callback=self.on_watchdog_processed_refresh
            )
            if start_success:
                self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
                self.controller.indicator_text.configure(text="SYSTEM ACTIVE (WATCHING)")
                log_application_message("PDF Auto Processing service started.")
        else:
            stop_pdf_watcher()
            self.controller.indicator_color.configure(text_color=COLOR_FAILURE)
            self.controller.indicator_text.configure(text="SYSTEM IDLE")
            log_application_message("PDF Auto Processing service stopped.")

    def on_watchdog_processed_refresh(self):
        if self.controller.active_panel in ["Dashboard", "Parameters", "Settings"]:
            self.after(0, lambda: self.controller.switch_panel(self.controller.active_panel))

    # =================================================================
    # TAB: LIVE PROCESSING LOGS
    # =================================================================
    def setup_live_logs_tab(self, parent):
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)
        
        l_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        l_frame.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        l_frame.grid_rowconfigure(1, weight=1)
        l_frame.grid_columnconfigure(0, weight=1)
        
        lbl = ctk.CTkLabel(l_frame, text="System Standard Output Stream Log View", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        lbl.grid(row=0, column=0, sticky="w", padx=20, pady=(20, 10))
        
        # Link controller's logging textbox directly here
        self.controller.live_logs_textbox = ctk.CTkTextbox(
            l_frame,
            font=FONT_MONO,
            fg_color="#FFFFFF",
            text_color=COLOR_TEXT,
            border_width=1,
            border_color=COLOR_BORDER,
            corner_radius=6
        )
        self.controller.live_logs_textbox.grid(row=1, column=0, sticky="nsew", padx=20, pady=(5, 20))
        self.controller.live_logs_textbox.configure(state="disabled")

    # =================================================================
    # TAB: OCR DEBUG VIEWER
    # =================================================================
    def setup_ocr_debug_tab(self, parent):
        parent.grid_rowconfigure(1, weight=1)
        parent.grid_columnconfigure((0, 1), weight=1)
        
        sel_frame = ctk.CTkFrame(parent, fg_color="transparent")
        sel_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=15, pady=5)
        
        lbl = ctk.CTkLabel(sel_frame, text="Select Extracted Report Folder:", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        lbl.pack(side="left", padx=5)
        
        json_dir = "processed_data/json"
        folders = []
        if os.path.exists(json_dir):
            folders = [d for d in os.listdir(json_dir) if os.path.isdir(os.path.join(json_dir, d))]
        
        # Merge with outputs/json for backward compatibility
        old_json_dir = "outputs/json"
        if os.path.exists(old_json_dir):
            old_folders = [d for d in os.listdir(old_json_dir) if os.path.isdir(os.path.join(old_json_dir, d))]
            for of in old_folders:
                if of not in folders:
                    folders.append(of)
                    
        if not folders:
            folders = ["No extractions found"]
            
        self.ocr_debug_folder_selector = ctk.CTkOptionMenu(
            sel_frame,
            values=folders,
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_SECONDARY,
            corner_radius=6,
            command=self.load_ocr_debug_data
        )
        self.ocr_debug_folder_selector.pack(side="left", padx=10)
        
        left_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        left_frame.grid(row=1, column=0, sticky="nsew", padx=(15, 7), pady=15)
        left_frame.grid_rowconfigure(1, weight=1)
        left_frame.grid_columnconfigure(0, weight=1)
        
        lbl_left = ctk.CTkLabel(left_frame, text="📝 Extracted Raw OCR Text", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        lbl_left.grid(row=0, column=0, sticky="w", padx=15, pady=10)
        
        self.ocr_debug_textbox = ctk.CTkTextbox(left_frame, font=FONT_MONO, fg_color="#FFFFFF", border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        self.ocr_debug_textbox.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)
        
        right_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        right_frame.grid(row=1, column=1, sticky="nsew", padx=(7, 15), pady=15)
        right_frame.grid_rowconfigure(1, weight=1)
        right_frame.grid_columnconfigure(0, weight=1)
        
        lbl_right = ctk.CTkLabel(right_frame, text="📊 Structured Combined OCR Data (JSON)", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        lbl_right.grid(row=0, column=0, sticky="w", padx=15, pady=10)
        
        self.ocr_debug_json_textbox = ctk.CTkTextbox(right_frame, font=FONT_MONO, fg_color="#FFFFFF", border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        self.ocr_debug_json_textbox.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)
        
        if folders and folders[0] != "No extractions found":
            self.load_ocr_debug_data(folders[0])

    def load_ocr_debug_data(self, folder_name):
        if folder_name == "No extractions found":
            return
        
        base_path = os.path.join("processed_data/json", folder_name)
        if not os.path.exists(base_path):
            base_path = os.path.join("outputs/json", folder_name)
            
        # Left Text Box (Raw OCR text or Debug logs)
        txt_path = None
        txt_type = None  # 'json_debug', 'json_text', 'raw'
        
        possible_txt = [
            ("processing_debug_log.json", "json_debug"),
            ("debug.txt", "raw"),
            ("extracted_text.json", "json_text"),
            ("direct_text.txt", "raw")
        ]
        
        for name, p_type in possible_txt:
            p = os.path.join(base_path, name)
            if os.path.exists(p):
                txt_path = p
                txt_type = p_type
                break
                
        text_content = ""
        if txt_path:
            try:
                with open(txt_path, "r", encoding="utf-8") as f:
                    if txt_type == "json_debug":
                        data = json.load(f)
                        text_content = data.get("debug_log", "")
                    elif txt_type == "json_text":
                        data = json.load(f)
                        text_content = data.get("extracted_text", "")
                    else:
                        text_content = f.read()
            except Exception as e:
                # If json parsing fails, try reading raw content as fallback
                try:
                    with open(txt_path, "r", encoding="utf-8") as f:
                        text_content = f.read()
                except Exception as inner_e:
                    text_content = f"Error loading text: {e}\nFallback error: {inner_e}"
        else:
            text_content = "No raw OCR text or debug log file found."
            
        self.ocr_debug_textbox.delete("1.0", "end")
        self.ocr_debug_textbox.insert("1.0", text_content)
        
        # Right Text Box (Combined OCR JSON or Direct tables JSON)
        json_path = None
        possible_json = [
            "ocr_results.json",
            "combined_ocr.json",
            "extracted_tables.json",
            "direct_tables.json"
        ]
        for name in possible_json:
            p = os.path.join(base_path, name)
            if os.path.exists(p):
                json_path = p
                break
                
        json_content = ""
        if json_path:
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    json_content = json.dumps(json.load(f), indent=4)
            except Exception as e:
                json_content = f"Error loading json: {e}"
        else:
            json_content = "No ocr_results or extracted_tables JSON file found."
            
        self.ocr_debug_json_textbox.delete("1.0", "end")
        self.ocr_debug_json_textbox.insert("1.0", json_content)

    # =================================================================
    # TAB: GARBAGE COLLECTION INSPECTOR
    # =================================================================
    def setup_gc_inspector_tab(self, parent):
        parent.grid_rowconfigure(1, weight=1)
        parent.grid_columnconfigure((0, 1), weight=1)
        
        sel_frame = ctk.CTkFrame(parent, fg_color="transparent")
        sel_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=15, pady=5)
        
        lbl = ctk.CTkLabel(sel_frame, text="Select Garbage Collection Folder:", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        lbl.pack(side="left", padx=5)
        
        # Resolve gc_dir with fallbacks
        self.gc_dir = "processed_data/garbage_collection"
        if not os.path.exists(self.gc_dir):
            try:
                with open("configs/report_config.json", "r", encoding="utf-8") as f:
                    self.gc_dir = json.load(f).get("garbage_collection_dir", "garbage_collection")
            except Exception:
                self.gc_dir = "garbage_collection"
                
        folders = []
        if os.path.exists(self.gc_dir):
            folders = [d for d in os.listdir(self.gc_dir) if os.path.isdir(os.path.join(self.gc_dir, d))]
        if not folders:
            folders = ["No folders archived"]
            
        self.gc_folder_selector = ctk.CTkOptionMenu(
            sel_frame,
            values=folders,
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_SECONDARY,
            corner_radius=6,
            command=self.load_gc_inspector_data
        )
        self.gc_folder_selector.pack(side="left", padx=10)
        
        left_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        left_frame.grid(row=1, column=0, sticky="nsew", padx=(15, 7), pady=15)
        left_frame.grid_rowconfigure(1, weight=1)
        left_frame.grid_columnconfigure(0, weight=1)
        
        lbl_left = ctk.CTkLabel(left_frame, text="📁 GC Archived Files Queue", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        lbl_left.grid(row=0, column=0, sticky="w", padx=15, pady=10)
        
        self.gc_files_scrollable = ctk.CTkScrollableFrame(left_frame, fg_color="transparent")
        self.gc_files_scrollable.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)
        
        right_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        right_frame.grid(row=1, column=1, sticky="nsew", padx=(7, 15), pady=15)
        right_frame.grid_rowconfigure(1, weight=1)
        right_frame.grid_columnconfigure(0, weight=1)
        
        lbl_right = ctk.CTkLabel(right_frame, text="🔍 Archived File Content Inspector", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        lbl_right.grid(row=0, column=0, sticky="w", padx=15, pady=10)
        
        self.gc_inspector_textbox = ctk.CTkTextbox(right_frame, font=FONT_MONO, fg_color="#FFFFFF", border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        self.gc_inspector_textbox.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)
        
        if folders and folders[0] != "No folders archived":
            self.load_gc_inspector_data(folders[0])

    def load_gc_inspector_data(self, folder_name):
        for child in self.gc_files_scrollable.winfo_children():
            child.destroy()
            
        if folder_name == "No folders archived":
            return
            
        path = os.path.join(self.gc_dir, folder_name)
        if not os.path.exists(path):
            return
            
        files = sorted(os.listdir(path))
        if not files:
            lbl = ctk.CTkLabel(self.gc_files_scrollable, text="Folder is empty", font=FONT_LABEL)
            lbl.pack(pady=20)
            return
            
        for f in files:
            btn = ctk.CTkButton(
                self.gc_files_scrollable,
                text=f"📄 {f}",
                font=FONT_LABEL,
                anchor="w",
                fg_color="transparent",
                text_color=COLOR_TEXT,
                hover_color="#E1E7EF",
                height=28,
                corner_radius=4,
                command=lambda fname=f, ffolder=folder_name: self.inspect_gc_file(ffolder, fname)
            )
            btn.pack(fill="x", pady=2)
            
    def inspect_gc_file(self, folder, file):
        path = os.path.join(self.gc_dir, folder, file)
        content = ""
        
        if file.lower().endswith(".png"):
            content = f"[IMAGE FILE]\nArchived cropped table or preprocessed page image.\nPath: {path}\n"
            try:
                with Image.open(path) as img:
                    content += f"Dimensions: {img.width}x{img.height}\nFormat: {img.format}\n"
            except Exception as e:
                content += f"Could not load image metadata: {e}"
        else:
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read(20000)
                    if len(content) >= 20000:
                        content += "\n... [TRUNCATED]"
            except Exception as e:
                content = f"Failed to read file: {e}"
                
        self.gc_inspector_textbox.delete("1.0", "end")
        self.gc_inspector_textbox.insert("1.0", content)

    # =================================================================
    # TAB: INTERMEDIATE OUTPUT VIEWER
    # =================================================================
    def setup_intermediate_viewer_tab(self, parent):
        parent.grid_rowconfigure(1, weight=1)
        parent.grid_columnconfigure((0, 1), weight=1)
        
        sel_frame = ctk.CTkFrame(parent, fg_color="transparent")
        sel_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=15, pady=5)
        
        lbl = ctk.CTkLabel(sel_frame, text="Select Output Folder to View Intermediate Logs:", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        lbl.pack(side="left", padx=5)
        
        json_dir = "processed_data/json"
        folders = []
        if os.path.exists(json_dir):
            folders = [d for d in os.listdir(json_dir) if os.path.isdir(os.path.join(json_dir, d))]
        
        # Merge with outputs/json for backward compatibility
        old_json_dir = "outputs/json"
        if os.path.exists(old_json_dir):
            old_folders = [d for d in os.listdir(old_json_dir) if os.path.isdir(os.path.join(old_json_dir, d))]
            for of in old_folders:
                if of not in folders:
                    folders.append(of)
                    
        if not folders:
            folders = ["No folders found"]
            
        self.inter_folder_selector = ctk.CTkOptionMenu(
            sel_frame,
            values=folders,
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_SECONDARY,
            corner_radius=6,
            command=self.load_intermediate_data
        )
        self.inter_folder_selector.pack(side="left", padx=10)
        
        left_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        left_frame.grid(row=1, column=0, sticky="nsew", padx=(15, 7), pady=15)
        left_frame.grid_rowconfigure(1, weight=1)
        left_frame.grid_columnconfigure(0, weight=1)
        
        lbl_left = ctk.CTkLabel(left_frame, text="📂 Intermediate Output Assets", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        lbl_left.grid(row=0, column=0, sticky="w", padx=15, pady=10)
        
        self.inter_files_scrollable = ctk.CTkScrollableFrame(left_frame, fg_color="transparent")
        self.inter_files_scrollable.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)
        
        right_frame = ctk.CTkFrame(parent, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        right_frame.grid(row=1, column=1, sticky="nsew", padx=(7, 15), pady=15)
        right_frame.grid_rowconfigure(1, weight=1)
        right_frame.grid_columnconfigure(0, weight=1)
        
        lbl_right = ctk.CTkLabel(right_frame, text="👁️ Asset Content Preview", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        lbl_right.grid(row=0, column=0, sticky="w", padx=15, pady=10)
        
        self.inter_content_textbox = ctk.CTkTextbox(right_frame, font=FONT_MONO, fg_color="#FFFFFF", border_width=1, border_color=COLOR_BORDER, corner_radius=6)
        self.inter_content_textbox.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)
        
        if folders and folders[0] != "No folders found":
            self.load_intermediate_data(folders[0])

    def load_intermediate_data(self, folder_name):
        for child in self.inter_files_scrollable.winfo_children():
            child.destroy()
            
        if folder_name == "No folders found":
            return
            
        assets = []
        
        # Check both processed_data/json and outputs/json
        json_src = os.path.join("processed_data/json", folder_name)
        if not os.path.exists(json_src):
            json_src = os.path.join("outputs/json", folder_name)
        if os.path.exists(json_src):
            for f in os.listdir(json_src):
                assets.append((os.path.join(json_src, f), f"JSON/Text Output: {f}"))
                
        # Check both processed_data/images and outputs/images
        img_src = os.path.join("processed_data/images", folder_name)
        if not os.path.exists(img_src):
            img_src = os.path.join("outputs/images", folder_name)
        if os.path.exists(img_src):
            for f in os.listdir(img_src):
                assets.append((os.path.join(img_src, f), f"Page Original: {f}"))
                
        # Check both processed_data/preprocessed and outputs/preprocessed
        prep_src = os.path.join("processed_data/preprocessed", folder_name)
        if not os.path.exists(prep_src):
            prep_src = os.path.join("outputs/preprocessed", folder_name)
        if os.path.exists(prep_src):
            for f in os.listdir(prep_src):
                assets.append((os.path.join(prep_src, f), f"Page Preprocessed: {f}"))
                
        # Check both processed_data/tables and outputs/tables
        tab_src = os.path.join("processed_data/tables", folder_name)
        if not os.path.exists(tab_src):
            tab_src = os.path.join("outputs/tables", folder_name)
        if os.path.exists(tab_src):
            for f in os.listdir(tab_src):
                assets.append((os.path.join(tab_src, f), f"Cropped Table: {f}"))
                
        if not assets:
            lbl = ctk.CTkLabel(self.inter_files_scrollable, text="No intermediate assets found", font=FONT_LABEL)
            lbl.pack(pady=20)
            return
            
        for path, display_name in sorted(assets, key=lambda x: x[1]):
            btn = ctk.CTkButton(
                self.inter_files_scrollable,
                text=display_name,
                font=FONT_LABEL,
                anchor="w",
                fg_color="transparent",
                text_color=COLOR_TEXT,
                hover_color="#E1E7EF",
                height=28,
                corner_radius=4,
                command=lambda p=path: self.preview_intermediate_asset(p)
            )
            btn.pack(fill="x", pady=2)
            
    def preview_intermediate_asset(self, path):
        content = ""
        if path.lower().endswith(".png"):
            content = f"[IMAGE ASSET]\nPath: {path}\n"
            try:
                with Image.open(path) as img:
                    content += f"Dimensions: {img.width}x{img.height}\nFormat: {img.format}\n"
            except Exception as e:
                content += f"Could not preview image metadata: {e}"
        else:
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read(15000)
                    if len(content) >= 15000:
                        content += "\n... [TRUNCATED]"
            except Exception as e:
                content = f"Failed to read asset: {e}"
                
        self.inter_content_textbox.delete("1.0", "end")
        self.inter_content_textbox.insert("1.0", content)
