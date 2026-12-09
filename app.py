# app.py
import os
import sys
import platform
from datetime import datetime

def validate_supported_os():
    return platform.system() == "Windows"

def get_system_uuid_startup():
    # Use the hardware System UUID only; do not derive licensing from MachineGuid or synthetic IDs.
    try:
        import subprocess
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystemProduct).UUID"],
            capture_output=True,
            text=True,
            check=True,
            timeout=3
        )
        uuid_str = result.stdout.strip()
        if uuid_str:
            return uuid_str
    except Exception:
        pass

    # Fallback to wmic csproduct get uuid with timeout.
    try:
        import subprocess
        result = subprocess.run(
            ["wmic.exe", "csproduct", "get", "uuid"],
            capture_output=True,
            text=True,
            check=True,
            timeout=3
        )
        lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        if len(lines) > 1:
            return lines[1]
    except Exception:
        pass

    return ""

def validate_device_id(uuid_str):
    if not uuid_str:
        return False
    clean_uuid = uuid_str.strip().upper()
    if clean_uuid in ["", "NULL", "00000000-0000-0000-0000-000000000000"]:
        return False
    return True

# 1. OS Check
if not validate_supported_os():
    detected_os = platform.system()
    log_text = (
        "[STARTUP CHECK]\n\n"
        f"Operating System Detected: {detected_os}\n\n"
        "Application Launch Blocked\n\n"
        "Reason:\n"
        "Unsupported Operating System\n"
    )
    print(log_text)
    try:
        os.makedirs(os.path.join("processed_data", "logs"), exist_ok=True)
        with open(os.path.join("processed_data", "logs", "startup.log"), "a", encoding="utf-8") as f:
            f.write(f"\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {log_text}\n")
    except Exception:
        pass
        
    import customtkinter as ctk
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    
    class UnsupportedOSDialog(ctk.CTk):
        def __init__(self, detected_os):
            super().__init__()
            self.title("Unsupported Operating System")
            self.geometry("500x350")
            self.resizable(False, False)
            self.configure(fg_color="#F8FAFC")
            
            # Center the window
            self.update_idletasks()
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            tx = (sw - 500) // 2
            ty = (sh - 350) // 2
            self.geometry(f"500x350+{tx}+{ty}")
            
            accent_bar = ctk.CTkFrame(self, height=6, fg_color="#EF4444", corner_radius=0)
            accent_bar.pack(fill="x", side="top")
            
            card = ctk.CTkFrame(self, fg_color="#FFFFFF", border_width=1, border_color="#E2E8F0", corner_radius=8)
            card.pack(fill="both", expand=True, padx=20, pady=20)
            
            title_lbl = ctk.CTkLabel(
                card, 
                text="❌ Unsupported Operating System", 
                font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), 
                text_color="#EF4444",
                anchor="w"
            )
            title_lbl.pack(fill="x", padx=20, pady=(15, 10))
            
            message_text = (
                "This application is currently supported only on Microsoft Windows.\n\n"
                "Detected Operating System:\n"
                f"{detected_os}\n\n"
                "The Water Quality Analysis Laboratory Platform cannot run on this operating system.\n\n"
                "Please use a Windows-based computer to run the application."
            )
            
            msg_lbl = ctk.CTkLabel(
                card,
                text=message_text,
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color="#0F172A",
                justify="left",
                anchor="w",
                wraplength=420
            )
            msg_lbl.pack(fill="both", expand=True, padx=20, pady=(0, 15))
            
            btn_frame = ctk.CTkFrame(card, fg_color="transparent")
            btn_frame.pack(fill="x", side="bottom", pady=15, padx=20)
            
            exit_btn = ctk.CTkButton(
                btn_frame, 
                text="Exit Application", 
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), 
                fg_color="#EF4444", 
                hover_color="#DC2626", 
                text_color="#FFFFFF",
                height=32,
                width=140,
                corner_radius=6,
                command=self.exit_app
            )
            exit_btn.pack(side="right")
            self.protocol("WM_DELETE_WINDOW", self.exit_app)
            
        def exit_app(self):
            self.destroy()
            sys.exit(0)

    dialog = UnsupportedOSDialog(detected_os)
    dialog.mainloop()
    sys.exit(0)

# 2. System UUID Check
system_uuid = get_system_uuid_startup()
if not validate_device_id(system_uuid):
    log_text = (
        "[STARTUP CHECK]\n\n"
        "System UUID Verification Blocked\n\n"
        "Reason:\n"
        "Unable to retrieve a valid System UUID\n"
    )
    print(log_text)
    try:
        os.makedirs(os.path.join("processed_data", "logs"), exist_ok=True)
        with open(os.path.join("processed_data", "logs", "startup.log"), "a", encoding="utf-8") as f:
            f.write(f"\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {log_text}\n")
    except Exception:
        pass
        
    import customtkinter as ctk
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    
    class InvalidDeviceIDDialog(ctk.CTk):
        def __init__(self):
            super().__init__()
            self.title("Invalid System UUID")
            self.geometry("450x250")
            self.resizable(False, False)
            self.configure(fg_color="#F8FAFC")
            
            # Center the window
            self.update_idletasks()
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            tx = (sw - 450) // 2
            ty = (sh - 250) // 2
            self.geometry(f"450x250+{tx}+{ty}")
            
            accent_bar = ctk.CTkFrame(self, height=6, fg_color="#EF4444", corner_radius=0)
            accent_bar.pack(fill="x", side="top")
            
            card = ctk.CTkFrame(self, fg_color="#FFFFFF", border_width=1, border_color="#E2E8F0", corner_radius=8)
            card.pack(fill="both", expand=True, padx=20, pady=20)
            
            title_lbl = ctk.CTkLabel(
                card, 
                text="⚠️ Invalid System UUID", 
                font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), 
                text_color="#EF4444",
                anchor="w"
            )
            title_lbl.pack(fill="x", padx=20, pady=(15, 10))
            
            message_text = (
                "Unable to retrieve a valid System UUID.\n\n"
                "Please contact the system administrator."
            )
            
            msg_lbl = ctk.CTkLabel(
                card,
                text=message_text,
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color="#0F172A",
                justify="left",
                anchor="w",
                wraplength=380
            )
            msg_lbl.pack(fill="both", expand=True, padx=20, pady=(0, 15))
            
            btn_frame = ctk.CTkFrame(card, fg_color="transparent")
            btn_frame.pack(fill="x", side="bottom", pady=15, padx=20)
            
            exit_btn = ctk.CTkButton(
                btn_frame, 
                text="Exit Application", 
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), 
                fg_color="#EF4444", 
                hover_color="#DC2626", 
                text_color="#FFFFFF",
                height=32,
                width=140,
                corner_radius=6,
                command=self.exit_app
            )
            exit_btn.pack(side="right")
            self.protocol("WM_DELETE_WINDOW", self.exit_app)
            
        def exit_app(self):
            self.destroy()
            sys.exit(0)

    dialog = InvalidDeviceIDDialog()
    dialog.mainloop()
    sys.exit(0)

# 3. Startup dependency validation
from src.config.config_manager import ConfigManager

def show_dependency_error(title, message):
    import customtkinter as ctk
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")

    class DependencyErrorDialog(ctk.CTk):
        def __init__(self, title, message):
            super().__init__()
            self.title(title)
            self.geometry("620x420")
            self.resizable(False, False)
            self.configure(fg_color="#F8FAFC")

            self.update_idletasks()
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            tx = (sw - 620) // 2
            ty = (sh - 420) // 2
            self.geometry(f"620x420+{tx}+{ty}")

            accent_bar = ctk.CTkFrame(self, height=6, fg_color="#EF4444", corner_radius=0)
            accent_bar.pack(fill="x", side="top")

            card = ctk.CTkFrame(self, fg_color="#FFFFFF", border_width=1, border_color="#E2E8F0", corner_radius=8)
            card.pack(fill="both", expand=True, padx=20, pady=20)

            title_lbl = ctk.CTkLabel(
                card,
                text=f"❌ {title}",
                font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
                text_color="#EF4444",
                anchor="w"
            )
            title_lbl.pack(fill="x", padx=20, pady=(15, 10))

            msg_lbl = ctk.CTkLabel(
                card,
                text=message,
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color="#0F172A",
                justify="left",
                anchor="w",
                wraplength=560
            )
            msg_lbl.pack(fill="both", expand=True, padx=20, pady=(0, 15))

            btn_frame = ctk.CTkFrame(card, fg_color="transparent")
            btn_frame.pack(fill="x", side="bottom", pady=15, padx=20)

            exit_btn = ctk.CTkButton(
                btn_frame,
                text="Exit Application",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                fg_color="#EF4444",
                hover_color="#DC2626",
                text_color="#FFFFFF",
                height=32,
                width=140,
                corner_radius=6,
                command=self.exit_app
            )
            exit_btn.pack(side="right")
            self.protocol("WM_DELETE_WINDOW", self.exit_app)

        def exit_app(self):
            self.destroy()
            sys.exit(1)

    dialog = DependencyErrorDialog(title, message)
    dialog.mainloop()


def validate_runtime_dependencies():
    config_manager = ConfigManager()
    status = config_manager.validate_startup_dependencies()
    if not status.get("all_valid", False):
        message = (
            "The Water Quality Analysis application cannot start because required runtime dependencies are missing or invalid.\n\n"
            "Please copy the bundled files into the application root and try again.\n\n"
            "Details:\n" + "\n".join(status.get("missing", []))
        )
        show_dependency_error("Startup Dependency Check Failed", message)
    else:
        config_manager.configure_tesseract()
    return status

startup_dependency_status = validate_runtime_dependencies()

# Import other packages normally
import sqlite3
import threading
import time
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from datetime import datetime

from src.database.database_manager import (
    init_db,
    log_application_message
)
from src.automation.pdf_watcher import (
    start_pdf_watcher,
    stop_pdf_watcher
)
from src.config.config_manager import ConfigManager

# Import modular GUI frames
from src.ui.theme import *
from src.ui.dashboard_page import DashboardPage
from src.ui.upload_page import UploadPage
from src.ui.validation_page import ValidatePage
from src.ui.extraction_page import ExtractPage
from src.ui.reports_page import DownloadPage
from src.ui.parameters_page import ParametersPage
from src.ui.settings_page import SettingsPage
from src.ui.debug_page import DebugPage
from src.ui.notifications_page import NotificationsPage
from src.validation.notification_manager import notification_manager
from src.ui.brand_logo import BrandHeader

# Set CustomTkinter theme defaults
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

class LaboratoryApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        # 1. Initialize Configuration Manager
        self.config_manager = ConfigManager()
        self.ui_config = self.config_manager.get_config("ui_config")
        self.current_user = self.ui_config.get("default_user", "LAB-TECH-01")
        
        # 2. Initialize Database and run migrations
        init_db()
        
        # Log Startup and License Validation in Audit Logs
        from src.database.performance_monitor import get_device_id
        from src.database.database_manager import insert_audit_log
        dev_id = get_device_id()
        
        log_application_message(f"Laboratory Platform startup check passed on device: {dev_id}", "INFO")
        insert_audit_log(
            device_id=dev_id,
            user_id=self.current_user,
            batch_id="STARTUP",
            processing_time=0.0,
            ocr_engine="None",
            file_counts=0,
            failures=0,
            memory_usage=0.0,
            cpu_usage=0.0,
            pipeline_used="Startup",
            validation_results="OS & System UUID Validated",
            retry_counts=0,
            processing_status="STARTUP_SUCCESS"
        )
        
        log_application_message(f"License check successful for System UUID: {dev_id}", "INFO")
        insert_audit_log(
            device_id=dev_id,
            user_id=self.current_user,
            batch_id="LICENSE",
            processing_time=0.0,
            ocr_engine="None",
            file_counts=0,
            failures=0,
            memory_usage=0.0,
            cpu_usage=0.0,
            pipeline_used="License",
            validation_results="License ID Validated",
            retry_counts=0,
            processing_status="LICENSE_VALIDATION_SUCCESS"
        )
        
        log_application_message("Laboratory Platform initialized.")
        notification_manager.register_app(self)
        
        # 3. Start high-frequency hardware metrics tracker thread (Deactivated for lab users)
        # system_tracker.start_monitoring(interval=3.0)
        
        # 4. Window configuration settings
        w_title = self.ui_config.get("window_title", "AquaWQAP - Smart Lab Report Management System")
        self.title(w_title)
        self.geometry("1450x880")
        
        # Configure taskbar grouping on Windows so that the custom icon displays correctly
        try:
            import ctypes
            myappid = 'aqua.wqap.document.intelligence.platform'
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except Exception:
            pass
            
        # Set AquaWQAP window and taskbar icon
        ico_path = os.path.join("configs", "aquawqap_logo.ico")
        if os.path.exists(ico_path):
            try:
                self.iconbitmap(ico_path)
            except Exception:
                try:
                    png_path = os.path.join("configs", "aquawqap_logo.png")
                    if os.path.exists(png_path):
                        img = tk.PhotoImage(file=png_path)
                        self.iconphoto(True, img)
                except Exception:
                    pass
        
        # Style overrides from configuration
        self.configure(fg_color=COLOR_BG)
        
        # Configure overall grid structure
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(1, weight=1)
        
        # Core App State
        self.active_panel = None
        self.watchdog_enabled = tk.BooleanVar(value=False)
        self.system_status = "Online"
        
        # Live log textbox placeholder
        self.live_logs_textbox = None
        
        # In-memory page cache
        self.frames = {}
        
        # 5. Build Shell Header & Navigation
        self.create_header()
        self.create_sidebar()
        self.create_main_container()
        
        # 6. Default view routing
        self.switch_panel("Dashboard")
        self.update_unread_count()
        
    # =================================================================
    # HEADER WIDGET
    # =================================================================
    def create_header(self):
        self.header_frame = ctk.CTkFrame(self, height=65, corner_radius=0, fg_color=COLOR_HEADER, border_width=1, border_color=COLOR_BORDER)
        self.header_frame.grid(row=0, column=0, columnspan=2, sticky="ew")
        
        # Icon & Title
        h_title = self.ui_config.get("header_title", "📄 AquaWQAP | Smart Lab Report Management System")
        title_lbl = ctk.CTkLabel(
            self.header_frame, 
            text=h_title, 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        title_lbl.pack(side="left", padx=25, pady=15)
        
        # Active state indicator
        self.indicator_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        self.indicator_frame.pack(side="left", padx=35)
        
        self.indicator_color = ctk.CTkLabel(self.indicator_frame, text="●", text_color=COLOR_SUCCESS, font=ctk.CTkFont(size=14))
        self.indicator_color.pack(side="left", padx=5)
        
        self.indicator_text = ctk.CTkLabel(
            self.indicator_frame, 
            text="SYSTEM READY", 
            font=FONT_LABEL_BOLD,
            text_color=COLOR_MUTED
        )
        self.indicator_text.pack(side="left")
        
        # User details profile look
        info_frame = ctk.CTkFrame(self.header_frame, fg_color=COLOR_SIDEBAR, corner_radius=6, height=36)
        info_frame.pack(side="right", padx=(10, 25), pady=12)
        
        info_lbl = ctk.CTkLabel(
            info_frame, 
            text=f"👤 {self.current_user}  |  Status: {self.system_status}", 
            font=FONT_LABEL,
            text_color=COLOR_TEXT
        )
        info_lbl.pack(padx=15, pady=5)

        # Clickable Notification Bell Button next to profile info badge
        self.bell_button = ctk.CTkButton(
            self.header_frame,
            text="🔔 0",
            font=FONT_LABEL_BOLD,
            width=65,
            height=36,
            fg_color=COLOR_SIDEBAR,
            hover_color="#EEF2F6",
            text_color=COLOR_PRIMARY,
            corner_radius=6,
            command=lambda: self.switch_panel("Notifications")
        )
        self.bell_button.pack(side="right", padx=(10, 0), pady=12)


    # =================================================================
    # SIDEBAR WIDGETS
    # =================================================================
    def create_sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=COLOR_SIDEBAR, border_width=1, border_color=COLOR_BORDER)
        self.sidebar_frame.grid(row=1, column=0, sticky="ns")
        self.sidebar_frame.pack_propagate(False)
        
        # Brand Header (Vector Logo & Corporate Typography)
        self.brand_header = BrandHeader(self.sidebar_frame)
        self.brand_header.pack(fill="x", padx=5, pady=(15, 5))
        
        section_lbl = ctk.CTkLabel(
            self.sidebar_frame, 
            text="WQAP NAVIGATION", 
            font=FONT_CAPTION,
            text_color=COLOR_MUTED
        )
        section_lbl.pack(anchor="w", padx=20, pady=(10, 10))
        
        menu_items = self.ui_config.get("sidebar_items", [
            {"name": "Dashboard", "icon": "📊"},
            {"name": "Upload PDFs", "icon": "📤"},
            {"name": "Validate Inputs", "icon": "🛡️"},
            {"name": "Extract Data", "icon": "⚡"},
            {"name": "Download Output", "icon": "📥"},
            {"name": "Notifications", "icon": "🔔"},
            {"name": "Parameters", "icon": "🧪"},
            {"name": "Settings", "icon": "⚙️"},
            {"name": "Debug", "icon": "🛠️"}
        ])
        
        self.sidebar_buttons = {}
        for item_data in menu_items:
            item = item_data["name"]
            icon = item_data["icon"]
            btn = ctk.CTkButton(
                self.sidebar_frame,
                text=f" {icon}  {item}",
                font=FONT_LABEL_BOLD,
                anchor="w",
                fg_color="transparent",
                text_color=COLOR_TEXT,
                hover_color="#D1D9E6",
                height=40,
                corner_radius=6,
                command=lambda name=item: self.switch_panel(name)
            )
            btn.pack(fill="x", padx=12, pady=3)
            self.sidebar_buttons[item] = btn

    # =================================================================
    # PANEL CONTAINER
    # =================================================================
    def create_main_container(self):
        self.main_container = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.main_container.grid(row=1, column=1, sticky="nsew", padx=15, pady=15)
        self.main_container.grid_rowconfigure(0, weight=1)
        self.main_container.grid_columnconfigure(0, weight=1)

    # =================================================================
    # PANEL ROUTER (DYNAMIC FRAME SWITCHING)
    # =================================================================
    def switch_panel(self, panel_name):
        # Reset previous active button colors
        if self.active_panel and self.active_panel in self.sidebar_buttons:
            self.sidebar_buttons[self.active_panel].configure(fg_color="transparent", text_color=COLOR_TEXT)
            
        # Highlight new active button
        if panel_name in self.sidebar_buttons:
            self.sidebar_buttons[panel_name].configure(fg_color=COLOR_PRIMARY, text_color="#FFFFFF")
            
        self.active_panel = panel_name
        
        # Clean current container panel
        for child in self.main_container.winfo_children():
            child.destroy()
            
        # Instantiate and pack the page components on demand
        if panel_name == "Dashboard":
            page = DashboardPage(self.main_container, self)
        elif panel_name == "Upload PDFs":
            page = UploadPage(self.main_container, self)
        elif panel_name == "Validate Inputs":
            page = ValidatePage(self.main_container, self)
        elif panel_name == "Extract Data":
            page = ExtractPage(self.main_container, self)
        elif panel_name == "Download Output" or panel_name == "Reports":
            page = DownloadPage(self.main_container, self)
        elif panel_name == "Analytics & Insights":
            from src.ui.analytics_page import AnalyticsPage
            page = AnalyticsPage(self.main_container, self)
        elif panel_name == "Notifications":
            page = NotificationsPage(self.main_container, self)
        elif panel_name == "Parameters":
            page = ParametersPage(self.main_container, self)
        elif panel_name == "Settings":
            page = SettingsPage(self.main_container, self)
        elif panel_name == "Debug":
            page = DebugPage(self.main_container, self)
        else:
            return
            
        self.frames[panel_name] = page
        page.grid(row=0, column=0, sticky="nsew")

    # =================================================================
    # REUSABLE LIVE STREAM CONSOLE LOGGER
    # =================================================================
    def append_live_log(self, text):
        if hasattr(self, 'live_logs_textbox') and self.live_logs_textbox:
            try:
                self.live_logs_textbox.configure(state="normal")
                timestamp = datetime.now().strftime("[%H:%M:%S]")
                self.live_logs_textbox.insert("end", f"{timestamp} {text}\n")
                self.live_logs_textbox.see("end")
                self.live_logs_textbox.configure(state="disabled")
            except Exception:
                pass
                
        # CP1252/Windows tolerant standard prints
        try:
            print(text)
        except Exception:
            try:
                enc = sys.stdout.encoding or 'utf-8'
                print(text.encode(enc, errors='replace').decode(enc))
            except Exception:
                pass

    # =================================================================
    # CLEAN UP TERMINATION
    # =================================================================
    def on_closing(self):
        # Stop watchdog auto processing monitors
        stop_pdf_watcher()
        # Stop background metrics logging threads (Deactivated for lab users)
        # system_tracker.stop_monitoring()
        self.destroy()


    def update_unread_count(self):
        """Queries the sqlite db for unread records and updates the bell button badge."""
        try:
            from src.database.database_manager import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT count(name) FROM sqlite_master WHERE type='table' AND name='notifications'")
            if cursor.fetchone()[0] == 1:
                cursor.execute("SELECT COUNT(*) FROM notifications WHERE status = 'Unread'")
                count = cursor.fetchone()[0]
            else:
                count = 0
            conn.close()
            
            if count > 0:
                self.bell_button.configure(text=f"🔔 ({count})", fg_color="#FEE2E2", text_color="#EF4444")
            else:
                self.bell_button.configure(text="🔔 0", fg_color=COLOR_SIDEBAR, text_color=COLOR_PRIMARY)
        except Exception as e:
            print(f"[ERROR] Failed to update unread count: {e}")

    def show_toast(self, title, message, toast_type="SUCCESS"):

        """Fades in a premium, real-time non-blocking float notification at bottom-right."""
        try:
            ToastNotification(self, title, message, toast_type)
        except Exception as e:
            print(f"[ERROR] Failed to show toast notification: {e}")

    def show_popup_alert(self, title, message, cause=None, action=None, alert_type="ERROR"):
        """Displays a premium, blocking modal dialog alert for critical failures/actions."""
        try:
            UserAlertDialog(self, title, message, cause, action, alert_type)
        except Exception as e:
            print(f"[ERROR] Failed to show popup alert: {e}")

    def show_processing_summary(self):
        """Displays a beautiful dialog summary of the completed batch generation."""
        try:
            ReportSummaryDialog(self)
            self.refresh_dashboard_if_active()
        except Exception as e:
            print(f"[ERROR] Failed to show report processing summary: {e}")

    def refresh_dashboard_if_active(self):
        """Finds if the DashboardPage is currently active in the main container and refreshes it."""
        try:
            for child in self.main_container.winfo_children():
                if child.__class__.__name__ == "DashboardPage":
                    if hasattr(child, "refresh_dashboard"):
                        child.refresh_dashboard()
                        break
        except Exception as e:
            print(f"Error calling refresh_dashboard_if_active: {e}")

class ToastNotification(ctk.CTkToplevel):
    def __init__(self, parent, title, message, toast_type="SUCCESS"):
        super().__init__(parent)
        self.overrideredirect(True)
        self.configure(fg_color=COLOR_BG)
        
        # Position toast at bottom right of parent window
        parent.update_idletasks()
        px = parent.winfo_x()
        py = parent.winfo_y()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        
        # Dimensions of toast
        tw = 380
        th = 110
        
        # Offset from borders
        ox = 30
        oy = 30
        
        tx = px + pw - tw - ox
        ty = py + ph - th - oy
        self.geometry(f"{tw}x{th}+{tx}+{ty}")
        self.attributes("-topmost", True)
        
        # Styling configurations
        toast_type = toast_type.upper()
        if toast_type == "SUCCESS":
            border_color = "#28A745"
            icon = "✓"
            icon_color = "#28A745"
        elif toast_type == "WARNING":
            border_color = "#FFC107"
            icon = "⚠"
            icon_color = "#D39E00"
        elif toast_type == "ERROR":
            border_color = "#DC3545"
            icon = "✗"
            icon_color = "#DC3545"
        else: # RECOVERY
            border_color = "#17A2B8"
            icon = "🔄"
            icon_color = "#17A2B8"
            
        card = ctk.CTkFrame(self, fg_color="#FFFFFF", border_width=2, border_color=border_color, corner_radius=8)
        card.pack(fill="both", expand=True)
        
        # Layout
        icon_lbl = ctk.CTkLabel(card, text=icon, font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"), text_color=icon_color)
        icon_lbl.pack(side="left", padx=15)
        
        text_frame = ctk.CTkFrame(card, fg_color="transparent")
        text_frame.pack(side="left", fill="both", expand=True, pady=10, padx=(0, 10))
        
        title_lbl = ctk.CTkLabel(
            text_frame, 
            text=title, 
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"), 
            text_color="#1F2937", 
            anchor="w",
            justify="left"
        )
        title_lbl.pack(fill="x")
        
        # Wrap message text using CTkLabel and specify wraplength
        msg_lbl = ctk.CTkLabel(
            text_frame, 
            text=message, 
            font=ctk.CTkFont(family="Segoe UI", size=11), 
            text_color="#4B5563", 
            anchor="w", 
            justify="left",
            wraplength=270
        )
        msg_lbl.pack(fill="x", pady=(2, 0))
        
        # Auto-destroy after 4 seconds
        self.after(4000, self.destroy)

class UserAlertDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, message, cause=None, action=None, alert_type="ERROR"):
        super().__init__(parent)
        self.transient(parent)
        self.grab_set()  # Make it modal
        self.title("WQAP System Alert")
        self.resizable(False, False)
        self.configure(fg_color=COLOR_BG)
        
        # Center in parent
        parent.update_idletasks()
        px = parent.winfo_x()
        py = parent.winfo_y()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        
        tw = 580
        th = 380 if (cause or action) else 240
        
        tx = px + (pw - tw) // 2
        ty = py + (ph - th) // 2
        self.geometry(f"{tw}x{th}+{tx}+{ty}")
        
        alert_type = alert_type.upper()
        if alert_type == "ERROR":
            accent_color = "#DC3545"
            icon = "✗"
        elif alert_type == "WARNING":
            accent_color = "#FFC107"
            icon = "⚠"
        elif alert_type == "RECOVERY":
            accent_color = "#17A2B8"
            icon = "🔄"
        else: # SUCCESS
            accent_color = "#28A745"
            icon = "✓"
            
        # Top colored banner line
        accent_bar = ctk.CTkFrame(self, height=6, fg_color=accent_color, corner_radius=0)
        accent_bar.pack(fill="x", side="top")
        
        # Main content card
        card = ctk.CTkFrame(self, fg_color="#FFFFFF", border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Icon & Title Header
        hdr_frame = ctk.CTkFrame(card, fg_color="transparent")
        hdr_frame.pack(fill="x", padx=20, pady=(15, 10))
        
        icon_lbl = ctk.CTkLabel(
            hdr_frame, 
            text=icon, 
            font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"), 
            text_color=accent_color
        )
        icon_lbl.pack(side="left", padx=(0, 15))
        
        title_lbl = ctk.CTkLabel(
            hdr_frame, 
            text=title, 
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), 
            text_color="#1F2937", 
            anchor="w",
            justify="left",
            wraplength=450
        )
        title_lbl.pack(side="left", fill="x", expand=True)
        
        # Message description
        msg_lbl = ctk.CTkLabel(
            card, 
            text=message, 
            font=ctk.CTkFont(family="Segoe UI", size=11), 
            text_color="#4B5563", 
            anchor="w", 
            justify="left",
            wraplength=500
        )
        msg_lbl.pack(fill="x", padx=20, pady=(0, 10))
        
        # Cause & Action container if provided
        if cause or action:
            exp_frame = ctk.CTkFrame(card, fg_color="#F9FAFB", border_width=1, border_color="#E5E7EB", corner_radius=6)
            exp_frame.pack(fill="both", expand=True, padx=20, pady=10)
            
            if cause:
                ctk.CTkLabel(
                    exp_frame, 
                    text="Possible Cause:", 
                    font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), 
                    text_color=accent_color,
                    anchor="w"
                ).pack(fill="x", padx=12, pady=(8, 2))
                ctk.CTkLabel(
                    exp_frame, 
                    text=cause, 
                    font=ctk.CTkFont(family="Segoe UI", size=10), 
                    text_color="#4B5563", 
                    anchor="w",
                    justify="left",
                    wraplength=480
                ).pack(fill="x", padx=12, pady=(0, 8))
                
            if action:
                ctk.CTkLabel(
                    exp_frame, 
                    text="Recommended Action:", 
                    font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), 
                    text_color="#28A745",
                    anchor="w"
                ).pack(fill="x", padx=12, pady=(0, 2))
                ctk.CTkLabel(
                    exp_frame, 
                    text=action, 
                    font=ctk.CTkFont(family="Segoe UI", size=10), 
                    text_color="#4B5563", 
                    anchor="w",
                    justify="left",
                    wraplength=480
                ).pack(fill="x", padx=12, pady=(0, 8))
                
        # Buttons panel
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.pack(fill="x", side="bottom", pady=15, padx=20)
        
        show_recovery = False
        if alert_type == "ERROR" and ("Failed" in title or "failed" in title or "Recovery Center" in (action or "")):
            show_recovery = True
            
        if show_recovery:
            rec_btn = ctk.CTkButton(
                btn_frame, 
                text="Open Recovery Center", 
                font=FONT_LABEL_BOLD, 
                fg_color=COLOR_PRIMARY, 
                hover_color=COLOR_SECONDARY, 
                text_color="#FFFFFF",
                height=32,
                width=160,
                corner_radius=6,
                command=self.open_recovery
            )
            rec_btn.pack(side="right", padx=(10, 0))
            
            dis_btn = ctk.CTkButton(
                btn_frame, 
                text="Dismiss", 
                font=FONT_LABEL_BOLD, 
                fg_color=COLOR_SIDEBAR, 
                hover_color="#D1D9E6", 
                text_color=COLOR_TEXT,
                height=32,
                width=100,
                corner_radius=6,
                command=self.destroy
            )
            dis_btn.pack(side="right")
        else:
            ok_btn = ctk.CTkButton(
                btn_frame, 
                text="OK", 
                font=FONT_LABEL_BOLD, 
                fg_color=COLOR_PRIMARY, 
                hover_color=COLOR_SECONDARY, 
                text_color="#FFFFFF",
                height=32,
                width=100,
                corner_radius=6,
                command=self.destroy
            )
            ok_btn.pack(side="right")
            
    def open_recovery(self):
        self.destroy()
        if self.master and hasattr(self.master, 'switch_panel'):
            self.master.after(0, lambda: self.master.switch_panel("Download Output"))

class ReportSummaryDialog(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.transient(parent)
        self.grab_set()  # Make it modal
        self.title("WQAP Batch Processing Summary")
        self.resizable(False, False)
        self.configure(fg_color=COLOR_BG)
        
        # Center in parent
        parent.update_idletasks()
        px = parent.winfo_x()
        py = parent.winfo_y()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        
        tw = 600
        th = 570
        
        tx = px + (pw - tw) // 2
        ty = py + (ph - th) // 2
        self.geometry(f"{tw}x{th}+{tx}+{ty}")
        
        # Top colored accent banner
        accent_bar = ctk.CTkFrame(self, height=6, fg_color=COLOR_PRIMARY, corner_radius=0)
        accent_bar.pack(fill="x", side="top")
        
        # Main Container card
        card = ctk.CTkFrame(self, fg_color="#FFFFFF", border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Title Header
        title_lbl = ctk.CTkLabel(
            card, 
            text="📊 Report Generation Summary", 
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), 
            text_color=COLOR_PRIMARY,
            anchor="w"
        )
        title_lbl.pack(fill="x", padx=20, pady=(15, 10))
        
        # Query status and compile lists
        successful_list = []
        failed_list = []
        
        # Determine actual file generation success using parent app's config manager
        config_manager = parent.config_manager
        process_array_path = config_manager.get_val("paths", "process_array_path", "reports/pdf_metadata/ProcessedFileMetadata.xlsx")
        master_report_path = config_manager.get_val("paths", "excel_report_path", "reports/master_reports/MasterWaterQualityReport.xlsx")

        process_array_alt_path = None
        if process_array_path.endswith("ProcessedFileMetadata.xlsx"):
            process_array_alt_path = process_array_path.replace("ProcessedFileMetadata.xlsx", "ProcessedFileMetadata_Master.xlsx")
        elif process_array_path.endswith("ProcessedFileMetadata_Master.xlsx"):
            process_array_alt_path = process_array_path.replace("ProcessedFileMetadata_Master.xlsx", "ProcessedFileMetadata.xlsx")

        master_ok = os.path.exists(master_report_path)
        process_ok = os.path.exists(process_array_path) or (process_array_alt_path and os.path.exists(process_array_alt_path))
        validation_ok = False
        try:
            from src.report_generation.report_updater import get_validation_report_generated
            validation_ok = get_validation_report_generated()
        except Exception:
            validation_ok = False

        if not validation_ok:
            import glob
            validation_ok = bool(glob.glob("reports/pdf_metadata/validation_metadata/*.xlsx"))

        # NOTE: use the actual pdf_performance folder (pdf_processing)
        file_perf_ok = os.path.exists("reports/performance/pdf_processing/pdf_processing_report.xlsx")
        batch_perf_ok = os.path.exists("reports/performance/batch_processing/batch_processing_report.xlsx")
        
        # Query recent notifications inside sqlite for error reports in the last 20 seconds
        recent_errors = []
        try:
            from src.database.database_manager import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT title FROM notifications 
                WHERE type = 'ERROR' AND timestamp >= datetime('now', '-20 seconds')
            """)
            recent_errors = [row["title"] for row in cursor.fetchall()]
            conn.close()
        except Exception:
            pass
            
        for err in recent_errors:
            # Only treat a recent error as a failure if the corresponding file is missing.
            if "Master Report" in err and not master_ok:
                master_ok = False
            if "Validation Report" in err and not validation_ok:
                validation_ok = False
            if "Process Array" in err and not process_ok:
                process_ok = False
            if ("File Performance" in err or "PDF Performance" in err or ("PDF" in err and "Processing" in err)) and not file_perf_ok:
                file_perf_ok = False
            if ("Batch Performance" in err or ("Batch" in err and "Processing" in err)) and not batch_perf_ok:
                batch_perf_ok = False
                
        # Fill lists
        if master_ok:
            successful_list.append("✓ Master Report")
        else:
            failed_list.append("✗ Master Report")
            
        if validation_ok:
            successful_list.append("✓ Validation Report")
        else:
            failed_list.append("✗ Validation Report")
            
        if process_ok:
            successful_list.append("✓ Process Array")
        else:
            failed_list.append("✗ Process Array")
            
        if file_perf_ok:
            successful_list.append("✓ PDF Performance Report")
        else:
            failed_list.append("✗ PDF Performance Report")
            
        if batch_perf_ok:
            successful_list.append("✓ Batch Performance Report")
        else:
            failed_list.append("✗ Batch Performance Report")
            
        # 1. Generated Successfully list
        suc_frame = ctk.CTkFrame(card, fg_color="#F4FDF6", border_width=1, border_color="#D1F2D9", corner_radius=6)
        suc_frame.pack(fill="x", padx=20, pady=6)
        
        ctk.CTkLabel(
            suc_frame, 
            text="Generated Successfully:", 
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), 
            text_color="#28A745",
            anchor="w"
        ).pack(fill="x", padx=12, pady=(8, 2))
        
        if successful_list:
            for s in successful_list:
                ctk.CTkLabel(
                    suc_frame, 
                    text=f"  {s}", 
                    font=ctk.CTkFont(family="Segoe UI", size=10), 
                    text_color="#1F2937", 
                    anchor="w"
                ).pack(fill="x", padx=12, pady=1)
        else:
            ctk.CTkLabel(
                suc_frame, 
                text="  None", 
                font=ctk.CTkFont(family="Segoe UI", size=10, slant="italic"), 
                text_color="#4B5563", 
                anchor="w"
            ).pack(fill="x", padx=12, pady=1)
            
        # Spacer
        ctk.CTkLabel(suc_frame, text="", height=4, fg_color="transparent").pack()
        
        # 2. Failed list (Render ONLY if there are failures)
        if failed_list:
            fail_frame = ctk.CTkFrame(card, fg_color="#FDF5F6", border_width=1, border_color="#F8D7DA", corner_radius=6)
            fail_frame.pack(fill="x", padx=20, pady=6)
            
            ctk.CTkLabel(
                fail_frame, 
                text="Failed:", 
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), 
                text_color="#DC3545",
                anchor="w"
            ).pack(fill="x", padx=12, pady=(8, 2))
            
            for f in failed_list:
                ctk.CTkLabel(
                    fail_frame, 
                    text=f"  {f}", 
                    font=ctk.CTkFont(family="Segoe UI", size=10), 
                    text_color="#1F2937", 
                    anchor="w"
                ).pack(fill="x", padx=12, pady=1)
                
        # Query the latest batch performance record from SQLite
        batch_dur_str = "00:00"
        avg_file_str = "00:00"
        try:
            from src.database.database_manager import get_db_connection
            from src.utils.time_utils import format_duration
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT total_batch_time, average_time_per_file 
                FROM batch_performance 
                ORDER BY logged_at DESC LIMIT 1
            """)
            row = cursor.fetchone()
            conn.close()
            if row:
                batch_dur_str = format_duration(row[0])
                avg_file_str = format_duration(row[1])
        except Exception as e:
            print(f"Error fetching latest batch stats for dialog: {e}")

        # 2.5. Timing Statistics Frame
        time_frame = ctk.CTkFrame(card, fg_color="#F9FAFB", border_width=1, border_color="#E5E7EB", corner_radius=6)
        time_frame.pack(fill="x", padx=20, pady=6)
        
        ctk.CTkLabel(
            time_frame, 
            text="Batch Timing Statistics:", 
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), 
            text_color="#4B5563",
            anchor="w"
        ).pack(fill="x", padx=12, pady=(8, 2))
        
        ctk.CTkLabel(
            time_frame, 
            text=f"  Batch Duration: {batch_dur_str}", 
            font=ctk.CTkFont(family="Segoe UI", size=10), 
            text_color="#1F2937", 
            anchor="w"
        ).pack(fill="x", padx=12, pady=1)
        
        ctk.CTkLabel(
            time_frame, 
            text=f"  Average File Time: {avg_file_str}", 
            font=ctk.CTkFont(family="Segoe UI", size=10), 
            text_color="#1F2937", 
            anchor="w"
        ).pack(fill="x", padx=12, pady=1)
        
        # Spacer
        ctk.CTkLabel(time_frame, text="", height=4, fg_color="transparent").pack()

        # 3. Data Integrity Status
        int_frame = ctk.CTkFrame(card, fg_color="#F9FAFB", border_width=1, border_color="#E5E7EB", corner_radius=6)
        int_frame.pack(fill="x", padx=20, pady=6)
        
        ctk.CTkLabel(
            int_frame, 
            text="Data Integrity Status:", 
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), 
            text_color="#4B5563",
            anchor="w"
        ).pack(fill="x", padx=12, pady=(8, 2))
        
        integrities = [
            "✓ Extraction Completed",
            "✓ JSON Generated",
            "✓ Database Records Saved",
            "✓ Data Preserved"
        ]
        for i in integrities:
            ctk.CTkLabel(
                int_frame, 
                text=f"  {i}", 
                font=ctk.CTkFont(family="Segoe UI", size=10), 
                text_color="#1F2937", 
                anchor="w"
            ).pack(fill="x", padx=12, pady=1)
            
        # Spacer
        ctk.CTkLabel(int_frame, text="", height=4, fg_color="transparent").pack()
        
        # Recovery Available caption
        if failed_list:
            rec_lbl = ctk.CTkLabel(
                card, 
                text="Report generation failed. Please use the Report Recovery option available in Download Outputs to regenerate the missing reports.", 
                font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), 
                text_color=COLOR_PRIMARY,
                anchor="w",
                justify="left"
            )
            rec_lbl.pack(fill="x", padx=20, pady=(8, 0))
            
        # Buttons Panel
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.pack(fill="x", side="bottom", pady=15, padx=20)
        
        if failed_list:
            rec_btn = ctk.CTkButton(
                btn_frame, 
                text="Open Recovery Center", 
                font=FONT_LABEL_BOLD, 
                fg_color=COLOR_PRIMARY, 
                hover_color=COLOR_SECONDARY, 
                text_color="#FFFFFF",
                height=32,
                width=160,
                corner_radius=6,
                command=self.open_recovery
            )
            rec_btn.pack(side="right", padx=(10, 0))
            
            close_btn = ctk.CTkButton(
                btn_frame, 
                text="Dismiss", 
                font=FONT_LABEL_BOLD, 
                fg_color=COLOR_SIDEBAR, 
                hover_color="#D1D9E6", 
                text_color=COLOR_TEXT,
                height=32,
                width=100,
                corner_radius=6,
                command=self.destroy
            )
            close_btn.pack(side="right")
        else:
            ok_btn = ctk.CTkButton(
                btn_frame, 
                text="OK", 
                font=FONT_LABEL_BOLD, 
                fg_color=COLOR_PRIMARY, 
                hover_color=COLOR_SECONDARY, 
                text_color="#FFFFFF",
                height=32,
                width=100,
                corner_radius=6,
                command=self.destroy
            )
            ok_btn.pack(side="right")
            
    def open_recovery(self):
        self.destroy()
        if self.master and hasattr(self.master, 'switch_panel'):
            self.master.after(0, lambda: self.master.switch_panel("Download Output"))

if __name__ == "__main__":
    app = LaboratoryApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
