import os
import sqlite3
from datetime import datetime
from src.database.database_manager import get_db_connection

class NotificationManager:
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(NotificationManager, cls).__new__(cls, *args, **kwargs)
            cls._instance.app_controller = None
        return cls._instance
        
    def register_app(self, app):
        """Registers the main GUI controller to schedule toasts on the main thread."""
        self.app_controller = app
        
    def log_notification(self, notify_type, title, message, cause=None, action=None, show_popup=False):
        """
        Logs a notification to the SQLite database and triggers a real-time UI toast or popup.
        Thread-safe wrapper scheduling UI events on the Tkinter main loop.
        """
        # 1. Insert into SQLite
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # Verify table exists (migration fallback)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                type TEXT NOT NULL, -- 'SUCCESS', 'WARNING', 'ERROR', 'RECOVERY'
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                cause TEXT,
                action TEXT,
                status TEXT DEFAULT 'Unread'
            )
            """)
            cursor.execute("""
            INSERT INTO notifications (type, title, message, cause, action)
            VALUES (?, ?, ?, ?, ?)
            """, (notify_type.upper(), title, message, cause, action))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[ERROR] Failed to save notification to DB: {e}")
            
        # 2. Trigger real-time UI Toast safely on main thread
        if self.app_controller:
            try:
                if show_popup:
                    self.app_controller.after(0, lambda: self.app_controller.show_popup_alert(title, message, cause, action, notify_type))
                else:
                    self.app_controller.after(0, lambda: self.app_controller.show_toast(title, message, notify_type))
                # Update the unread count badge on the header bell
                self.app_controller.after(0, self.app_controller.update_unread_count)
                # Trigger a redraw of the notifications panel if it is currently active
                if hasattr(self.app_controller, 'active_panel') and self.app_controller.active_panel == "Notifications":
                    page = self.app_controller.frames.get("Notifications")
                    if page:
                        self.app_controller.after(0, page.refresh_ui)
            except Exception as e:
                print(f"[ERROR] Failed to dispatch UI: {e}")

# Global Singleton instance
notification_manager = NotificationManager()
