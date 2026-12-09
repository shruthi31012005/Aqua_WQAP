# src/ui/notifications_page.py
import os
import sys
import sqlite3
from datetime import datetime
import customtkinter as ctk
from src.ui.theme import *
from src.database.database_manager import get_db_connection

class NotificationsPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        self.current_filter = "ALL"
        self.create_widgets()
        
    def create_widgets(self):
        # Clear existing widgets
        for w in self.winfo_children():
            w.destroy()
            
        # 1. Page Title & Header
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        header_frame.grid_columnconfigure(0, weight=1)
        
        title_lbl = ctk.CTkLabel(
            header_frame, 
            text="🔔 WQAP Notification Center & Processing Timeline", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        title_lbl.grid(row=0, column=0, sticky="w")
        
        sub_lbl = ctk.CTkLabel(
            header_frame,
            text="Real-time timeline tracking backend operations, extraction milestones, and recovery actions.",
            font=FONT_CAPTION,
            text_color=COLOR_MUTED
        )
        sub_lbl.grid(row=1, column=0, sticky="w", pady=(2, 0))
        
        # 2. Control & Filter Panel
        control_panel = ctk.CTkFrame(self, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        control_panel.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        
        # Filter menu options
        self.filter_options = ["ALL", "SUCCESS", "WARNING", "ERROR", "BATCH_SUMMARY"]
        self.filter_display_names = {
            "ALL": "All Events",
            "SUCCESS": "✓ Success",
            "WARNING": "⚠ Warnings",
            "ERROR": "✗ Errors",
            "BATCH_SUMMARY": "📊 Batch Summaries"
        }
        
        self.filter_menu = ctk.CTkOptionMenu(
            control_panel,
            values=[self.filter_display_names[k] for k in self.filter_options],
            command=self.on_filter_menu_change,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_PRIMARY,
            button_hover_color=COLOR_SECONDARY,
            font=FONT_LABEL_BOLD,
            dropdown_font=FONT_LABEL
        )
        self.filter_menu.set(self.filter_display_names.get(self.current_filter, "All Events"))
        self.filter_menu.pack(side="left", padx=5)
            
        # Action Buttons
        clear_btn = ctk.CTkButton(
            control_panel,
            text="🗑️ Clear Timeline",
            font=FONT_LABEL,
            width=130, height=28,
            fg_color="#DC3545", hover_color="#C82333",
            text_color="#FFFFFF",
            corner_radius=6,
            command=self.clear_history
        )
        clear_btn.pack(side="right", padx=15, pady=12)
        
        read_btn = ctk.CTkButton(
            control_panel,
            text="👁️ Mark All Read",
            font=FONT_LABEL,
            width=130, height=28,
            fg_color=COLOR_SIDEBAR, hover_color="#D1D9E6",
            text_color=COLOR_TEXT,
            corner_radius=6,
            command=self.mark_all_read
        )
        read_btn.pack(side="right", padx=4)

        # 3. Notification Timeline Container (Scrollable Frame)
        self.timeline_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.timeline_scroll.grid(row=2, column=0, sticky="nsew", padx=5, pady=(5, 10))
        self.timeline_scroll.grid_columnconfigure(0, weight=1)
        
        self.draw_timeline()
        
    def draw_timeline(self):
        # Fetch matching records
        records = self.fetch_notifications(self.current_filter)
        
        if not records:
            empty_lbl = ctk.CTkLabel(
                self.timeline_scroll, 
                text="No notifications recorded matching the current filter.", 
                font=ctk.CTkFont(family="Segoe UI", size=13, slant="italic"),
                text_color=COLOR_MUTED
            )
            empty_lbl.pack(pady=80)
            return
            
        # Bulk mark unread notifications as read to avoid database locking inside the render loop
        unread_ids = [rec["id"] for rec in records if rec.get("status") == "Unread"]
        if unread_ids:
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute(f"UPDATE notifications SET status = 'Read' WHERE id IN ({','.join('?' for _ in unread_ids)})", unread_ids)
                conn.commit()
                conn.close()
                self.controller.update_unread_count()
            except Exception as e:
                print(f"[ERROR] Failed bulk marking notifications as read: {e}")
            
        for rec in records:
            n_type = rec["type"].upper()
            title = rec["title"]
            message = rec["message"]
            cause = rec.get("cause")
            action = rec.get("action")
            status = rec.get("status", "Unread")
            ts = rec["timestamp"]
            
            # Format Timestamp nicely: e.g. "30-05-2026 12:49:02 PM"
            try:
                from datetime import timezone
                dt_utc = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                dt_local = dt_utc.astimezone()
                time_str = dt_local.strftime("%I:%M:%S %p  |  %d-%m-%Y")
            except Exception:
                time_str = str(ts)
                
            # Formatting configurations by type
            if n_type == "SUCCESS":
                icon = "✓"
                color = "#28A745"
                bg_card_color = "#F4FDF6"
            elif n_type == "WARNING":
                icon = "⚠"
                color = "#D39E00"
                bg_card_color = "#FFFDF0"
            elif n_type == "ERROR":
                icon = "✗"
                color = "#DC3545"
                bg_card_color = "#FDF5F6"
            elif n_type == "BATCH_SUMMARY":
                icon = "📊"
                color = "#6F42C1"
                bg_card_color = "#F9F6FD"
            else: # Fallback / RECOVERY
                icon = "🔄"
                color = "#17A2B8"
                bg_card_color = "#F4FBFD"
                
            card = ctk.CTkFrame(self.timeline_scroll, fg_color=bg_card_color, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
            card.pack(fill="x", padx=10, pady=6)
            card.grid_columnconfigure(1, weight=1)
            
            # Icon Badge
            icon_lbl = ctk.CTkLabel(card, text=icon, font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"), text_color=color)
            icon_lbl.grid(row=0, column=0, rowspan=4, padx=20, sticky="n", pady=15)
            
            # Title & Time Header
            hdr_frame = ctk.CTkFrame(card, fg_color="transparent")
            hdr_frame.grid(row=0, column=1, sticky="ew", pady=(12, 4), padx=(0, 20))
            hdr_frame.grid_columnconfigure(0, weight=1)
            
            title_lbl = ctk.CTkLabel(hdr_frame, text=title, font=FONT_LABEL_BOLD, text_color="#1F2937", anchor="w")
            title_lbl.grid(row=0, column=0, sticky="w")
            
            time_lbl = ctk.CTkLabel(hdr_frame, text=time_str, font=FONT_CAPTION, text_color=COLOR_MUTED)
            time_lbl.grid(row=0, column=1, sticky="e")
            
            # Badge Status
            badge_text = " NEW " if status == "Unread" else " READ "
            badge_bg = COLOR_PRIMARY if status == "Unread" else COLOR_SIDEBAR
            badge_fg = "#FFFFFF" if status == "Unread" else COLOR_TEXT
            
            badge_lbl = ctk.CTkLabel(
                hdr_frame, 
                text=badge_text, 
                font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"),
                fg_color=badge_bg,
                text_color=badge_fg,
                corner_radius=4
            )
            badge_lbl.grid(row=0, column=2, sticky="e", padx=(10, 0))
            
            # Message
            msg_lbl = ctk.CTkLabel(card, text=message, font=FONT_LABEL, text_color="#4B5563", anchor="w", justify="left", wraplength=900)
            msg_lbl.grid(row=1, column=1, sticky="w", pady=(0, 10), padx=(0, 20))
            
            # Collaborative Cause & Action elements (For Warnings & Errors)
            if (cause or action) and n_type in ["WARNING", "ERROR"]:
                coll_frame = ctk.CTkFrame(card, fg_color="#FFFFFF", border_width=1, border_color="#E5E7EB", corner_radius=6)
                coll_frame.grid(row=2, column=1, sticky="ew", pady=(0, 15), padx=(0, 20))
                coll_frame.grid_columnconfigure(0, weight=1)
                
                crow = 0
                if cause:
                    ctk.CTkLabel(coll_frame, text="Possible Cause:", font=FONT_CAPTION_BOLD, text_color=color).grid(row=crow, column=0, sticky="w", padx=12, pady=(8, 2))
                    ctk.CTkLabel(coll_frame, text=cause, font=FONT_CAPTION, text_color="#4B5563", justify="left", anchor="w", wraplength=850).grid(row=crow+1, column=0, sticky="w", padx=12, pady=(0, 8))
                    crow += 2
                    
                if action:
                    ctk.CTkLabel(coll_frame, text="Recommended Action:", font=FONT_CAPTION_BOLD, text_color="#28A745").grid(row=crow, column=0, sticky="w", padx=12, pady=(0, 2))
                    ctk.CTkLabel(coll_frame, text=action, font=FONT_CAPTION, text_color="#4B5563", justify="left", anchor="w", wraplength=850).grid(row=crow+1, column=0, sticky="w", padx=12, pady=(0, 8))

    def fetch_notifications(self, filter_type):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # Verify table schema exists
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                cause TEXT,
                action TEXT,
                status TEXT DEFAULT 'Unread'
            )
            """)
            if filter_type == "ALL":
                cursor.execute("SELECT * FROM notifications ORDER BY timestamp DESC")
            else:
                cursor.execute("SELECT * FROM notifications WHERE type = ? ORDER BY timestamp DESC", (filter_type,))
            rows = [dict(row) for row in cursor.fetchall()]
            conn.close()
            return rows
        except Exception as e:
            print(f"[ERROR] Failed to query notifications: {e}")
            return []

    def on_filter_menu_change(self, selected_display_name):
        for k, v in self.filter_display_names.items():
            if v == selected_display_name:
                self.set_filter(k)
                break

    def set_filter(self, filter_type):
        self.current_filter = filter_type
        self.create_widgets()
        
    def mark_all_read(self):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE notifications SET status = 'Read' WHERE status = 'Unread'")
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[ERROR] Failed to mark read: {e}")
        self.controller.update_unread_count()
        self.refresh_ui()
        
    def mark_single_read(self, n_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE notifications SET status = 'Read' WHERE id = ?", (n_id,))
            conn.commit()
            conn.close()
        except Exception:
            pass
        self.controller.update_unread_count()

    def clear_history(self):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM notifications")
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[ERROR] Failed to clear timeline: {e}")
        self.controller.update_unread_count()
        self.refresh_ui()

    def refresh_ui(self):
        self.create_widgets()
