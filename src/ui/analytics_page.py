# src/ui/analytics_page.py
import os
import json
import threading
import sys
import subprocess
import math
from PIL import Image
import customtkinter as ctk
from tkinter import messagebox, filedialog

from src.ui.theme import *
from src.config.config_manager import ConfigManager

class CircularGauge(ctk.CTkCanvas):
    def __init__(self, parent, size=200, bg_color="#FFFFFF", **kwargs):
        super().__init__(parent, width=size, height=size//2 + 30, bg=bg_color, highlightthickness=0, bd=0, **kwargs)
        self.size = size
        self.bg_color = bg_color
        self.value = 0
        self.draw_gauge()

    def set_value(self, value, label="Score"):
        self.value = max(0.0, min(100.0, float(value)))
        self.draw_gauge(label)

    def draw_gauge(self, label="Score"):
        self.delete("all")
        width = self.size
        height = self.size // 2 + 20
        center_x = width // 2
        center_y = height - 10
        radius = width // 2 - 15

        # Draw base track
        self.create_arc(center_x - radius, center_y - radius, center_x + radius, center_y + radius,
                        start=180, extent=-180, style="arc", width=12, outline="#E2E8F0")
                        
        # Draw colored gauge segments
        self.create_arc(center_x - radius, center_y - radius, center_x + radius, center_y + radius,
                        start=180, extent=-72, style="arc", width=12, outline="#EF4444") # 0-40 Unsafe (Red)
        self.create_arc(center_x - radius, center_y - radius, center_x + radius, center_y + radius,
                        start=108, extent=-36, style="arc", width=12, outline="#F59E0B") # 40-60 Poor (Orange)
        self.create_arc(center_x - radius, center_y - radius, center_x + radius, center_y + radius,
                        start=72, extent=-36, style="arc", width=12, outline="#EAB308") # 60-80 Moderate (Yellow)
        self.create_arc(center_x - radius, center_y - radius, center_x + radius, center_y + radius,
                        start=36, extent=-36, style="arc", width=12, outline="#10B981") # 80-100 Excellent/Good (Green)

        # Calculate needle angle
        angle_deg = 180 - (self.value / 100.0 * 180.0)
        angle_rad = math.radians(angle_deg)
        needle_len = radius - 8
        needle_x = center_x + needle_len * math.cos(angle_rad)
        needle_y = center_y - needle_len * math.sin(angle_rad)

        # Draw needle line
        self.create_line(center_x, center_y, needle_x, needle_y, fill="#0F172A", width=3, arrow="last")
        # Draw needle center hub
        self.create_oval(center_x - 6, center_y - 6, center_x + 6, center_y + 6, fill="#0F172A", outline="")

        # Draw label & value text below needle hub
        self.create_text(center_x, center_y - 22, text=f"{self.value:.1f}", font=("Segoe UI", 16, "bold"), fill="#0F172A")
        self.create_text(center_x, center_y + 8, text=label, font=("Segoe UI", 9, "bold"), fill="#64748B")


class AnalyticsPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.config_manager = ConfigManager()
        
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Create a single parent CTkScrollableFrame that fills the entire right-side content region
        self.main_scrollable = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.main_scrollable.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.main_scrollable.grid_columnconfigure(0, weight=1)
        
        self.dashboard_cache = {}
        self.image_references = {}  # Keep PIL Image references to avoid garbage collection
        self.sections = {}
        
        self.create_widgets()
        self.load_analytics_data()

    def create_widgets(self):
        # 1. Page Header Frame (inside main_scrollable)
        self.header_frame = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=10, pady=(5, 10))
        self.header_frame.grid_columnconfigure(0, weight=1)
        
        title_lbl = ctk.CTkLabel(
            self.header_frame, 
            text="📈 Step 5: Analytics & Water Quality Insights Dashboard", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        title_lbl.grid(row=0, column=0, sticky="w", pady=(5, 2))
        
        desc_lbl = ctk.CTkLabel(
            self.header_frame,
            text="Automated statistical reports, BIS limit validation, trend calculations, health scores, and correlation heatmaps.",
            font=FONT_LABEL,
            text_color=COLOR_MUTED
        )
        desc_lbl.grid(row=1, column=0, sticky="w", pady=(0, 5))
        
        # Header controls
        btn_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        btn_box.grid(row=0, column=1, rowspan=2, sticky="e", padx=5)
        
        self.run_pipeline_btn = ctk.CTkButton(
            btn_box,
            text="⚡ Run Analytics Pipeline",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_SUCCESS, hover_color="#109669",
            height=32, corner_radius=6,
            command=self.run_analytics_pipeline
        )
        self.run_pipeline_btn.pack(side="left", padx=5)
        
        self.open_summary_btn = ctk.CTkButton(
            btn_box,
            text="📥 Download Full PDF Report",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_SECONDARY,
            height=32, corner_radius=6,
            command=self.download_and_view_pdf
        )
        self.open_summary_btn.pack(side="left", padx=5)
        
        self.refresh_btn = ctk.CTkButton(
            btn_box,
            text="🔄 Refresh",
            font=FONT_LABEL_BOLD,
            width=80, height=32,
            fg_color=COLOR_SIDEBAR, hover_color="#D1D9E6",
            text_color=COLOR_TEXT,
            corner_radius=6,
            command=self.load_analytics_data
        )
        self.refresh_btn.pack(side="left", padx=5)

        # 2. KPI Section Frame (2 rows of 4 cards - inside main_scrollable)
        self.kpi_container = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.kpi_container.pack(fill="x", padx=10, pady=(0, 10))
        for col in range(4):
            self.kpi_container.grid_columnconfigure(col, weight=1)
            
        self.kpi_cards = {}
        kpi_titles = [
            ("Total Water Samples", "total_reports", "N/A"),
            ("Water Quality Health Score", "avg_health_score", "N/A"),
            ("Overall Compliance Rate", "overall_compliance_pct", "N/A"),
            ("Total Limit Violations", "total_violations", "N/A"),
            ("Most Violated Parameter", "most_violated_param", "N/A"),
            ("Highest TDS (mg/L)", "highest_tds", "N/A"),
            ("Highest Hardness (mg/L)", "highest_hardness", "N/A"),
            ("Primary Assessment Type", "primary_assessment_type", "N/A")
        ]
        
        for idx, (title, cache_key, default_val) in enumerate(kpi_titles):
            row = idx // 4
            col = idx % 4
            
            card = ctk.CTkFrame(self.kpi_container, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8, height=95)
            card.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
            card.grid_propagate(False)
            card.grid_columnconfigure(0, weight=1)
            
            lbl_title = ctk.CTkLabel(card, text=title.upper(), font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED, anchor="w")
            lbl_title.grid(row=0, column=0, padx=12, pady=(8, 2), sticky="w")
            
            lbl_val = ctk.CTkLabel(card, text=default_val, font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"), text_color=COLOR_PRIMARY, anchor="w")
            lbl_val.grid(row=1, column=0, padx=12, pady=(0, 2), sticky="w")
            
            bottom_frm = ctk.CTkFrame(card, fg_color="transparent", height=22)
            bottom_frm.grid(row=2, column=0, padx=12, pady=(0, 6), sticky="ew")
            
            lbl_trend = ctk.CTkLabel(bottom_frm, text="▬", font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED)
            lbl_trend.pack(side="left")
            
            lbl_badge = ctk.CTkLabel(bottom_frm, text="ACTIVE", font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"), 
                                     text_color="#64748B", fg_color="#F1F5F9", corner_radius=4, height=16)
            lbl_badge.pack(side="left", padx=8)
            
            self.kpi_cards[cache_key] = {
                "val": lbl_val,
                "trend": lbl_trend,
                "badge": lbl_badge
            }

        # 3. Tab Navigation Segmented Button (inside main_scrollable)
        self.tab_nav = ctk.CTkSegmentedButton(
            self.main_scrollable,
            values=[
                "Overview", 
                "Assessment",
                "Health Score", 
                "Compliance", 
                "Trends", 
                "Correlations", 
                "Explorer", 
                "Statistics",
                "Summary"
            ],
            command=self.jump_to_section,
            font=FONT_LABEL_BOLD,
            selected_color=COLOR_PRIMARY,
            selected_hover_color=COLOR_SECONDARY,
            unselected_color=COLOR_CARD,
            unselected_hover_color=COLOR_SIDEBAR,
            fg_color=COLOR_CARD
        )
        self.tab_nav.pack(fill="x", padx=10, pady=(0, 10))
        self.tab_nav.set("Overview")

        # Scroll hook for active tab highlighting
        self.is_programmatic_scrolling = False
        original_set = self.main_scrollable._scrollbar.set
        def custom_set(*args):
            original_set(*args)
            self.on_scroll(*args)
        self.main_scrollable._parent_canvas.configure(yscrollcommand=custom_set)

    def jump_to_section(self, section_name):
        widget = self.sections.get(section_name)
        if not widget:
            return
            
        self.is_programmatic_scrolling = True
        self.update_idletasks()
        
        # Calculate fraction to scroll to using the inner scrollable frame's height
        total_height = self.main_scrollable.winfo_height()
        if total_height <= 0:
            total_height = self.main_scrollable.winfo_reqheight()
            
        if total_height > 0:
            y_pos = widget.winfo_y()
            fraction = max(0.0, min(1.0, (y_pos - 5) / total_height))
            self.smooth_scroll_to(fraction)
        else:
            self.is_programmatic_scrolling = False

    def smooth_scroll_to(self, target_fraction, duration_ms=250, steps=12):
        canvas = self.main_scrollable._parent_canvas
        start_fraction = canvas.yview()[0]
        delta = target_fraction - start_fraction
        
        if abs(delta) < 0.002:
            canvas.yview_moveto(target_fraction)
            self.after(100, self.reset_programmatic_scrolling)
            return
            
        step_time = duration_ms // steps
        
        def run_step(step_idx):
            if step_idx > steps:
                canvas.yview_moveto(target_fraction)
                self.after(100, self.reset_programmatic_scrolling)
                return
                
            # Ease-out cubic: f(t) = 1 - (1 - t)^3
            t = step_idx / steps
            factor = 1.0 - math.pow(1.0 - t, 3)
            current_pos = start_fraction + delta * factor
            canvas.yview_moveto(max(0.0, min(1.0, current_pos)))
            
            self.after(step_time, lambda: run_step(step_idx + 1))
            
        run_step(1)

    def reset_programmatic_scrolling(self):
        self.is_programmatic_scrolling = False

    def on_scroll(self, top_str, bottom_str):
        if self.is_programmatic_scrolling:
            return
            
        try:
            top_frac = float(top_str)
            total_height = self.main_scrollable.winfo_height()
            if total_height <= 0:
                total_height = self.main_scrollable.winfo_reqheight()
            if total_height <= 0:
                return
                
            current_y = top_frac * total_height
            
            best_section = None
            sorted_sections = sorted(self.sections.items(), key=lambda item: item[1].winfo_y())
            
            for name, widget in sorted_sections:
                w_y = widget.winfo_y()
                if w_y >= 0:
                    if w_y <= current_y + 35:
                        best_section = name
            
            if not best_section and sorted_sections:
                best_section = sorted_sections[0][0]
                
            if best_section and hasattr(self, "tab_nav") and self.tab_nav:
                self.tab_nav.set(best_section)
        except Exception as e:
            print(f"[SCROLL ERROR] {e}")

    def create_section_header(self, parent, title):
        hdr = ctk.CTkFrame(parent, fg_color="transparent")
        hdr.pack(fill="x", pady=(5, 10))
        lbl = ctk.CTkLabel(hdr, text=title, font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"), text_color=COLOR_PRIMARY)
        lbl.pack(side="left")
        line = ctk.CTkFrame(hdr, fg_color=COLOR_BORDER, height=2)
        line.pack(side="left", fill="x", expand=True, padx=(15, 0), pady=10)

    def recreate_sections(self):
        # Section 1: Executive Insights
        self.section_overview = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_overview.pack(fill="x", pady=(0, 15))
        
        # Section 1b: Water Quality Assessment
        self.section_assessment = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_assessment.pack(fill="x", pady=15)
        
        # Section 2: Water Quality Health Score
        self.section_health = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_health.pack(fill="x", pady=15)
        
        # Section 3: Compliance Analysis
        self.section_compliance = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_compliance.pack(fill="x", pady=15)
        
        # Section 4: Trend Analysis
        self.section_trends = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_trends.pack(fill="x", pady=15)
        
        # Section 5: Correlation Mapping
        self.section_correlations = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_correlations.pack(fill="x", pady=15)
        
        # Section 6: Parameter Explorer
        self.section_explorer = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_explorer.pack(fill="x", pady=15)
        
        # Section 7: Detailed Statistics
        self.section_stats = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_stats.pack(fill="x", pady=15)
        
        # Section 8: Executive Summary
        self.section_exec_summary = ctk.CTkFrame(self.main_scrollable, fg_color="transparent")
        self.section_exec_summary.pack(fill="x", pady=(15, 30))
        
        self.sections = {
            "Overview": self.section_overview,
            "Assessment": self.section_assessment,
            "Health Score": self.section_health,
            "Compliance": self.section_compliance,
            "Trends": self.section_trends,
            "Correlations": self.section_correlations,
            "Explorer": self.section_explorer,
            "Statistics": self.section_stats,
            "Summary": self.section_exec_summary
        }

    def run_analytics_pipeline(self):
        self.controller.append_live_log("[ANALYTICS] Manual trigger running pipeline...")
        self.controller.indicator_color.configure(text_color=COLOR_WARNING)
        self.controller.indicator_text.configure(text="PROCESSING...")
        self.run_pipeline_btn.configure(state="disabled", text="⚡ Running...")
        
        def worker():
            from src.analytics.analytics_engine import run_analytics
            master_report_path = self.config_manager.get_val("paths", "excel_report_path", "reports/master_reports/MasterWaterQualityReport.xlsx")
            success = run_analytics(excel_path=master_report_path)
            
            self.controller.indicator_color.configure(text_color=COLOR_SUCCESS)
            self.controller.indicator_text.configure(text="SYSTEM READY")
            
            if success:
                self.controller.append_live_log("[ANALYTICS] Pipeline complete. Reloading dashboard...")
                self.after(0, lambda: messagebox.showinfo("Success", "Water quality analytics pipeline run completed successfully."))
                self.after(0, self.load_analytics_data)
            else:
                self.controller.append_live_log("[ERROR] Analytics pipeline failed. Check console/logs.")
                self.after(0, lambda: messagebox.showerror("Error", "Analytics pipeline failed. Ensure master Excel exists and is not open."))
                
            self.after(0, lambda: self.run_pipeline_btn.configure(state="normal", text="⚡ Run Analytics Pipeline"))
            
        threading.Thread(target=worker, daemon=True).start()

    def download_and_view_pdf(self):
        import shutil
        src_pdf_path = os.path.join("outputs", "analytics", "water_quality_assessment.pdf")
        if not os.path.exists(src_pdf_path):
            messagebox.showerror(
                "File Not Found", 
                "Water Quality Assessment PDF not found. Click 'Run Analytics Pipeline' first to generate the report."
            )
            return

        # Prompt user for download location
        dest_pdf_path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF Files", "*.pdf")],
            initialfile="Water_Quality_Assessment_Report.pdf",
            title="Download & Save Full PDF Report"
        )

        if not dest_pdf_path:
            # User cancelled the save dialog
            return

        try:
            # Copy the generated PDF to the user's selected location
            shutil.copy2(src_pdf_path, dest_pdf_path)
            
            # Open the downloaded PDF in the default system viewer
            if sys.platform == "win32":
                os.startfile(dest_pdf_path)
            else:
                subprocess.run(["open", dest_pdf_path])
                
            messagebox.showinfo(
                "Download Complete", 
                f"Full PDF Report successfully downloaded and saved to:\n{dest_pdf_path}"
            )
        except Exception as e:
            messagebox.showerror("Error", f"Failed to download and open PDF report: {e}")

    def load_image_helper(self, parent_frame, image_key, image_path, size=(500, 400)):
        if os.path.exists(image_path):
            try:
                img = Image.open(image_path)
                ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=size)
                self.image_references[image_key] = ctk_img
                img_lbl = ctk.CTkLabel(parent_frame, image=ctk_img, text="")
                return img_lbl
            except Exception as e:
                print(f"[UI ERROR] Failed to load image {image_path}: {e}")
                
        placeholder_frame = ctk.CTkFrame(parent_frame, fg_color=COLOR_BG, border_width=1, border_color=COLOR_BORDER, corner_radius=6, width=size[0], height=size[1])
        placeholder_frame.pack_propagate(False)
        ctk.CTkLabel(placeholder_frame, text="📈 Chart Placeholder\n(Re-run pipeline to generate)", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED).pack(expand=True)
        return placeholder_frame

    def load_analytics_data(self):
        self.image_references.clear()
        
        summary_path = os.path.join("outputs", "analytics", "dashboard_summary.json")
        if not os.path.exists(summary_path):
            self.show_no_data_warning()
            return
            
        try:
            with open(summary_path, "r", encoding="utf-8") as f:
                self.dashboard_cache = json.load(f)
        except Exception as e:
            print(f"[UI ERROR] Failed to load dashboard_summary.json: {e}")
            self.show_no_data_warning()
            return
            
        # Update KPI values
        for key, card_elements in self.kpi_cards.items():
            val = self.dashboard_cache.get(key, "N/A")
            if isinstance(val, float):
                val = f"{val:.2f}"
            
            lbl_val = card_elements["val"]
            lbl_trend = card_elements["trend"]
            lbl_badge = card_elements["badge"]
            
            lbl_val.configure(text=str(val), text_color=COLOR_PRIMARY)
            lbl_trend.configure(text="▬", text_color=COLOR_MUTED)
            lbl_badge.configure(text="ACTIVE", text_color="#64748B", fg_color="#F1F5F9")
            
            if val == "N/A":
                continue
                
            if key == "avg_health_score":
                score_val = float(val)
                lbl_val.configure(text=f"{score_val:.2f}/100")
                if score_val >= 95:
                    lbl_badge.configure(text="EXCELLENT", text_color="#065F46", fg_color="#D1FAE5")
                    lbl_trend.configure(text="▲ Optimal", text_color="#059669")
                elif score_val >= 80:
                    lbl_badge.configure(text="GOOD", text_color="#065F46", fg_color="#D1FAE5")
                    lbl_trend.configure(text="▲ Stable", text_color="#059669")
                elif score_val >= 65:
                    lbl_badge.configure(text="MODERATE", text_color="#92400E", fg_color="#FEF3C7")
                    lbl_trend.configure(text="▬ Marginal", text_color="#D97706")
                elif score_val >= 50:
                    lbl_badge.configure(text="POOR", text_color="#9A3412", fg_color="#FFEDD5")
                    lbl_trend.configure(text="▼ Concerns", text_color="#EA580C")
                else:
                    lbl_badge.configure(text="UNSAFE", text_color="#991B1B", fg_color="#FEE2E2")
                    lbl_trend.configure(text="▼ High Alert", text_color=COLOR_FAILURE)
                    
            elif key == "overall_compliance_pct":
                comp_val = float(val)
                lbl_val.configure(text=f"{comp_val:.2f}%")
                if comp_val >= 90:
                    lbl_badge.configure(text="COMPLIANT", text_color="#065F46", fg_color="#D1FAE5")
                    lbl_trend.configure(text="▲ Safety Pass", text_color="#059669")
                elif comp_val >= 75:
                    lbl_badge.configure(text="WARNING", text_color="#92400E", fg_color="#FEF3C7")
                    lbl_trend.configure(text="▬ Watch List", text_color="#D97706")
                else:
                    lbl_badge.configure(text="CRITICAL", text_color="#991B1B", fg_color="#FEE2E2")
                    lbl_trend.configure(text="▼ Below Limit", text_color=COLOR_FAILURE)
                    
            elif key == "total_violations":
                viol_val = int(val)
                if viol_val > 0:
                    lbl_val.configure(text_color=COLOR_FAILURE)
                    lbl_badge.configure(text="ACTION REQ", text_color="#991B1B", fg_color="#FEE2E2")
                    lbl_trend.configure(text="▲ High Count", text_color=COLOR_FAILURE)
                else:
                    lbl_badge.configure(text="OPTIMAL", text_color="#065F46", fg_color="#D1FAE5")
                    lbl_trend.configure(text="▬ Zero Violations", text_color="#059669")
                    
            elif key == "total_reports":
                lbl_badge.configure(text="DATASET STATUS", text_color="#1E3A8A", fg_color="#DBEAFE")
                lbl_trend.configure(text="▬ Processed", text_color="#2563EB")
                
            elif key == "most_violated_param":
                common_issue = self.dashboard_cache.get("most_common_issue", "N/A")
                common_count = self.dashboard_cache.get("most_common_issue_samples", 0)
                if common_issue != "N/A" and common_issue != "None":
                    lbl_val.configure(text=f"{common_issue} ({common_count})")
                lbl_badge.configure(text="HIGH RISK", text_color="#991B1B", fg_color="#FEE2E2")
                lbl_trend.configure(text="▼ Critical Parameter", text_color=COLOR_FAILURE)
                
            elif key == "highest_tds":
                tds_val = float(val)
                lbl_val.configure(text=f"{tds_val:.1f} mg/L")
                if tds_val > 2000:
                    lbl_badge.configure(text="UNSAFE", text_color="#991B1B", fg_color="#FEE2E2")
                    lbl_trend.configure(text="▲ Exceeds Permissible", text_color=COLOR_FAILURE)
                elif tds_val > 500:
                    lbl_badge.configure(text="PERMISSIBLE", text_color="#92400E", fg_color="#FEF3C7")
                    lbl_trend.configure(text="▲ Exceeds Acceptable", text_color="#D97706")
                else:
                    lbl_badge.configure(text="ACCEPTABLE", text_color="#065F46", fg_color="#D1FAE5")
                    lbl_trend.configure(text="▬ Target Range", text_color="#059669")
                    
            elif key == "highest_hardness":
                hard_val = float(val)
                lbl_val.configure(text=f"{hard_val:.1f} mg/L")
                if hard_val > 600:
                    lbl_badge.configure(text="UNSAFE", text_color="#991B1B", fg_color="#FEE2E2")
                    lbl_trend.configure(text="▲ Exceeds Permissible", text_color=COLOR_FAILURE)
                elif hard_val > 200:
                    lbl_badge.configure(text="MODERATE HARD", text_color="#92400E", fg_color="#FEF3C7")
                    lbl_trend.configure(text="▲ Exceeds Acceptable", text_color="#D97706")
                else:
                    lbl_badge.configure(text="ACCEPTABLE", text_color="#065F46", fg_color="#D1FAE5")
                    lbl_trend.configure(text="▬ Target Range", text_color="#059669")
                    
            elif key == "primary_assessment_type":
                lbl_val.configure(text=str(val))
                lbl_badge.configure(text="TEST SCOPE", text_color="#1E3A8A", fg_color="#DBEAFE")
                lbl_trend.configure(text="▬ Dynamic Context", text_color="#2563EB")

        # Clear and reconstruct sections inside scrollable viewport
        for child in self.main_scrollable.winfo_children():
            if child != self.header_frame and child != self.kpi_container and child != self.tab_nav:
                child.destroy()
            
        self.recreate_sections()
        
        # Build each stacked section
        self.build_overview_section()
        self.build_assessment_section()
        self.build_health_section()
        self.build_compliance_section()
        self.build_trends_section()
        self.build_correlations_section()
        self.build_explorer_section()
        self.build_statistics_section()
        self.build_executive_summary_section()

    def show_no_data_warning(self):
        for widget in self.kpi_cards.values():
            widget["val"].configure(text="N/A", text_color=COLOR_PRIMARY)
            widget["trend"].configure(text="▬", text_color=COLOR_MUTED)
            widget["badge"].configure(text="ACTIVE", text_color="#64748B", fg_color="#F1F5F9")
            
        for child in self.main_scrollable.winfo_children():
            if child != self.header_frame:
                child.destroy()
            
        frame = ctk.CTkFrame(self.main_scrollable, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        frame.pack(fill="both", expand=True, padx=20, pady=40)
        
        lbl = ctk.CTkLabel(
            frame,
            text="⚠️ No Analytical Reports Found\n\nEnsure that reports have been processed and Consolidated Excel sheet is generated.\nClick 'Run Analytics Pipeline' in the header to run calculations.",
            font=FONT_SUBTITLE,
            text_color=COLOR_MUTED,
            justify="center"
        )
        lbl.pack(padx=20, pady=60)

    # =================================================================
    # NEW SECTION: WATER QUALITY ASSESSMENT & DIAGNOSTICS DRAWER
    # =================================================================
    def build_assessment_section(self):
        self.create_section_header(self.section_assessment, "🔬 Sample-Level Water Quality Assessment")
        
        # Load water_quality_assessment.json
        assessment_path = os.path.join("outputs", "analytics", "water_quality_assessment.json")
        assessment_data = {}
        if os.path.exists(assessment_path):
            try:
                with open(assessment_path, "r", encoding="utf-8") as f:
                    assessment_data = json.load(f)
            except Exception as e:
                print(f"[UI ERROR] Failed to load water_quality_assessment.json: {e}")
                
        if not assessment_data:
            ctk.CTkLabel(self.section_assessment, text="No assessment data available. Run the analytics pipeline to generate.", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED).pack(pady=20)
            return

        kpis = assessment_data.get("kpis", {})
        story = assessment_data.get("water_quality_story", "")
        safest = assessment_data.get("safest_samples", [])
        highest_risk = assessment_data.get("highest_risk_samples", [])
        critical_alerts = assessment_data.get("critical_alerts", [])
        detailed = assessment_data.get("detailed_assessments", [])
        
        # 1. 3-Card Grid for Safety Classifications & callouts
        grid_frame = ctk.CTkFrame(self.section_assessment, fg_color="transparent")
        grid_frame.pack(fill="x", padx=5, pady=(0, 10))
        for col in range(3):
            grid_frame.grid_columnconfigure(col, weight=1)
            
        # Card A: Safety Counts
        card_a = ctk.CTkFrame(grid_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card_a.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        ctk.CTkLabel(card_a, text="SAFETY STATUS COUNTS", font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED, anchor="w").pack(anchor="w", padx=15, pady=(10, 5))
        
        safe_cnt = kpis.get("safe_count", 0)
        mon_cnt = kpis.get("monitoring_count", 0)
        unsafe_cnt = kpis.get("unsafe_count", 0)
        
        lbl_safe = ctk.CTkLabel(card_a, text=f"• Safe: {safe_cnt}", font=FONT_LABEL_BOLD, text_color=COLOR_SUCCESS, anchor="w")
        lbl_safe.pack(anchor="w", padx=15, pady=2)
        lbl_mon = ctk.CTkLabel(card_a, text=f"• Monitoring: {mon_cnt}", font=FONT_LABEL_BOLD, text_color=COLOR_WARNING, anchor="w")
        lbl_mon.pack(anchor="w", padx=15, pady=2)
        lbl_unsafe = ctk.CTkLabel(card_a, text=f"• Unsafe: {unsafe_cnt}", font=FONT_LABEL_BOLD, text_color=COLOR_FAILURE, anchor="w")
        lbl_unsafe.pack(anchor="w", padx=15, pady=(2, 10))
        
        # Card B: Safest Samples
        card_b = ctk.CTkFrame(grid_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card_b.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")
        ctk.CTkLabel(card_b, text="🏆 TOP SAFEST SAMPLES", font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED, anchor="w").pack(anchor="w", padx=15, pady=(10, 5))
        
        if safest:
            for idx, s in enumerate(safest[:3]):
                lbl_s = ctk.CTkLabel(card_b, text=f"{idx+1}. {s['sample_id']} (Score: {s['score']:.1f})", font=FONT_LABEL, text_color=COLOR_TEXT, anchor="w")
                lbl_s.pack(anchor="w", padx=15, pady=2)
        else:
            ctk.CTkLabel(card_b, text="No samples listed", font=FONT_LABEL, text_color=COLOR_MUTED).pack(anchor="w", padx=15, pady=10)
            
        # Card C: Highest Risk Samples
        card_c = ctk.CTkFrame(grid_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card_c.grid(row=0, column=2, padx=5, pady=5, sticky="nsew")
        ctk.CTkLabel(card_c, text="⚠️ HIGHEST RISK SAMPLES", font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED, anchor="w").pack(anchor="w", padx=15, pady=(10, 5))
        
        if highest_risk:
            for idx, s in enumerate(highest_risk[:3]):
                lbl_r = ctk.CTkLabel(card_c, text=f"{idx+1}. {s['sample_id']} (Score: {s['score']:.1f})", font=FONT_LABEL, text_color=COLOR_TEXT, anchor="w")
                lbl_r.pack(anchor="w", padx=15, pady=2)
        else:
            ctk.CTkLabel(card_c, text="No samples listed", font=FONT_LABEL, text_color=COLOR_MUTED).pack(anchor="w", padx=15, pady=10)

        # 2. Dataset Narrative / Story Box
        story_card = ctk.CTkFrame(self.section_assessment, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        story_card.pack(fill="x", padx=5, pady=10)
        ctk.CTkLabel(story_card, text="📖 WATER QUALITY DATASET STORY", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY, anchor="w").pack(anchor="w", padx=20, pady=(15, 5))
        
        story_lbl = ctk.CTkLabel(story_card, text=story, font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", wraplength=750, anchor="w")
        story_lbl.pack(fill="x", padx=20, pady=(5, 15))
        
        # 3. Warning Alert Panel for Critical Unsafe Samples
        if critical_alerts:
            alert_card = ctk.CTkFrame(self.section_assessment, fg_color="#FEE2E2", border_width=1, border_color="#FCA5A5", corner_radius=8)
            alert_card.pack(fill="x", padx=5, pady=10)
            
            alert_title = ctk.CTkLabel(alert_card, text="⚠️ CRITICAL HEALTH ALERTS - IMMEDIATE ATTENTION REQUIRED", font=FONT_LABEL_BOLD, text_color="#991B1B", anchor="w")
            alert_title.pack(anchor="w", padx=20, pady=(10, 5))
            
            for alert in critical_alerts[:3]:
                alert_text = f"• Sample {alert['sample_id']} (Score: {alert['health_score']:.1f}, Grade: {alert['grade']}): Violates {', '.join(alert['violations'])}. Cause: {alert['root_cause']}"
                alert_lbl = ctk.CTkLabel(alert_card, text=alert_text, font=FONT_LABEL, text_color="#7F1D1D", justify="left", wraplength=740, anchor="w")
                alert_lbl.pack(fill="x", padx=25, pady=2)
                
            padding_bottom = ctk.CTkFrame(alert_card, fg_color="transparent", height=5)
            padding_bottom.pack(pady=(0, 5))

        # 4. 3-Chart canvas displaying the suitability donut, grade distribution, and parameter impact charts
        charts_card = ctk.CTkFrame(self.section_assessment, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        charts_card.pack(fill="x", padx=5, pady=10)
        
        ctk.CTkLabel(charts_card, text="📊 Assessment Visualizations", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY, anchor="w").pack(anchor="w", padx=20, pady=(15, 10))
        
        charts_grid = ctk.CTkFrame(charts_card, fg_color="transparent")
        charts_grid.pack(fill="x", padx=15, pady=(0, 15))
        for c in range(3):
            charts_grid.grid_columnconfigure(c, weight=1)
            
        chart_dir = os.path.join("outputs", "analytics", "charts")
        suit_path = os.path.join(chart_dir, "suitability_donut_chart.png")
        grade_path = os.path.join(chart_dir, "grade_distribution_chart.png")
        impact_path = os.path.join(chart_dir, "parameter_impact_chart.png")
        
        widget_suit = self.load_image_helper(charts_grid, "suitability_donut", suit_path, size=(240, 200))
        widget_suit.grid(row=0, column=0, padx=5, pady=5)
        
        widget_grade = self.load_image_helper(charts_grid, "grade_distribution", grade_path, size=(240, 200))
        widget_grade.grid(row=0, column=1, padx=5, pady=5)
        
        widget_impact = self.load_image_helper(charts_grid, "parameter_impact", impact_path, size=(240, 200))
        widget_impact.grid(row=0, column=2, padx=5, pady=5)

        # 5. Scrollable Table Ranking All Samples
        table_card = ctk.CTkFrame(self.section_assessment, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        table_card.pack(fill="x", padx=5, pady=10)
        
        ctk.CTkLabel(table_card, text="📋 Sample Assessment Registry (Click row for full Diagnostics & Recommendations)", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY, anchor="w").pack(anchor="w", padx=20, pady=(15, 10))
        
        table_container = ctk.CTkScrollableFrame(table_card, fg_color="transparent", height=300)
        table_container.pack(fill="x", padx=15, pady=(0, 15))
        
        table_header = ctk.CTkFrame(table_container, fg_color="#E2E8F0", corner_radius=4)
        table_header.pack(fill="x", pady=2)
        
        headers = ["Sample ID", "Score", "Grade", "Safety Status", "Confidence", "Suitability"]
        for col_idx, h in enumerate(headers):
            table_header.grid_columnconfigure(col_idx, weight=1)
            lbl = ctk.CTkLabel(table_header, text=h, font=FONT_LABEL_BOLD, text_color=COLOR_MUTED, anchor="center")
            lbl.grid(row=0, column=col_idx, padx=5, pady=5, sticky="ew")
            
        sorted_assessments = sorted(detailed, key=lambda x: x["health_score"], reverse=True)
        
        for idx, a in enumerate(sorted_assessments):
            risk_l = a.get("risk_level", "UNSAFE")
            if risk_l == "SAFE":
                bg_col = "#D1FAE5"
                hover_col = "#A7F3D0"
                text_col = "#065F46"
            elif risk_l == "NEEDS MONITORING":
                bg_col = "#FEF3C7"
                hover_col = "#FDE68A"
                text_col = "#92400E"
            else:
                bg_col = "#FEE2E2"
                hover_col = "#FCA5A5"
                text_col = "#991B1B"
                
            row_frm = ctk.CTkFrame(table_container, fg_color=bg_col, corner_radius=4, cursor="hand2")
            row_frm.pack(fill="x", pady=2)
            for col in range(6):
                row_frm.grid_columnconfigure(col, weight=1)
                
            cell_vals = [
                a["sample_id"],
                f"{a['health_score']:.1f}/100",
                a["grade"],
                a["safety_status"],
                a["confidence"],
                a["suitability"]
            ]
            
            for col_idx, val in enumerate(cell_vals):
                lbl = ctk.CTkLabel(
                    row_frm, 
                    text=val, 
                    font=FONT_LABEL_BOLD if col_idx == 0 or col_idx == 3 else FONT_LABEL, 
                    text_color=text_col if col_idx == 3 else COLOR_TEXT, 
                    anchor="center"
                )
                lbl.grid(row=0, column=col_idx, padx=5, pady=6, sticky="ew")
                lbl.bind("<Button-1>", lambda event, assess=a: self.open_diagnostics_drawer(assess))
                
            row_frm.bind("<Enter>", lambda event, f=row_frm, h=hover_col: f.configure(fg_color=h))
            row_frm.bind("<Leave>", lambda event, f=row_frm, b=bg_col: f.configure(fg_color=b))
            row_frm.bind("<Button-1>", lambda event, assess=a: self.open_diagnostics_drawer(assess))

    def open_diagnostics_drawer(self, assessment_dict):
        drawer = ctk.CTkToplevel(self)
        drawer.title(f"Diagnostics: Sample {assessment_dict.get('sample_id', 'N/A')}")
        drawer.geometry("560x700")
        drawer.resizable(False, False)
        drawer.transient(self)
        drawer.grab_set()
        drawer.focus_set()
        
        drawer.attributes("-topmost", True)
        
        main_frame = ctk.CTkFrame(drawer, fg_color=COLOR_BG)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        scroll_frame = ctk.CTkScrollableFrame(main_frame, fg_color="transparent")
        scroll_frame.pack(fill="both", expand=True, padx=5, pady=5)
        
        # 1. Header Frame
        header_frm = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        header_frm.pack(fill="x", pady=(5, 10))
        
        sample_id = assessment_dict.get("sample_id", "N/A")
        lbl_title = ctk.CTkLabel(header_frm, text=f"Sample {sample_id}", font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"), text_color=COLOR_PRIMARY)
        lbl_title.pack(side="left", padx=5)
        
        badges_frm = ctk.CTkFrame(header_frm, fg_color="transparent")
        badges_frm.pack(side="right", padx=5)
        
        grade = assessment_dict.get("grade", "N/A")
        grade_desc = assessment_dict.get("grade_desc", "")
        if "Grade A" in grade:
            grade_bg = "#D1FAE5"; grade_fg = "#065F46"
        elif "Grade B" in grade:
            grade_bg = "#DBEAFE"; grade_fg = "#1E3A8A"
        elif "Grade C" in grade:
            grade_bg = "#FEF3C7"; grade_fg = "#92400E"
        elif "Grade D" in grade:
            grade_bg = "#FFEDD5"; grade_fg = "#9A3412"
        else:
            grade_bg = "#FEE2E2"; grade_fg = "#991B1B"
            
        lbl_grade = ctk.CTkLabel(
            badges_frm, 
            text=f" {grade} ({grade_desc}) ", 
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            text_color=grade_fg, 
            fg_color=grade_bg, 
            corner_radius=4,
            height=20
        )
        lbl_grade.pack(side="left", padx=3)
        
        confidence = assessment_dict.get("confidence", "Medium")
        if confidence == "High":
            conf_bg = "#D1FAE5"; conf_fg = "#065F46"
        elif confidence == "Medium":
            conf_bg = "#FEF3C7"; conf_fg = "#92400E"
        else:
            conf_bg = "#FEE2E2"; conf_fg = "#991B1B"
            
        lbl_conf = ctk.CTkLabel(
            badges_frm, 
            text=f" {confidence} Confidence ", 
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            text_color=conf_fg, 
            fg_color=conf_bg, 
            corner_radius=4,
            height=20
        )
        lbl_conf.pack(side="left", padx=3)

        # 2. Safety and Suitability Banner
        status = assessment_dict.get("safety_status", "SAFE")
        suitability = assessment_dict.get("suitability", "Suitable for Drinking")
        risk_l = assessment_dict.get("risk_level", "SAFE")
        if risk_l == "SAFE":
            banner_bg = "#D1FAE5"; banner_fg = "#065F46"; status_icon = "✅"
        elif risk_l == "NEEDS MONITORING":
            banner_bg = "#FEF3C7"; banner_fg = "#92400E"; status_icon = "⚠️"
        else:
            banner_bg = "#FEE2E2"; banner_fg = "#991B1B"; status_icon = "🚨"
            
        banner_frm = ctk.CTkFrame(scroll_frame, fg_color=banner_bg, corner_radius=6, border_width=1, border_color=banner_fg)
        banner_frm.pack(fill="x", pady=10)
        
        lbl_status = ctk.CTkLabel(
            banner_frm, 
            text=f"{status_icon} SAFETY STATUS: {status}\n👉 {suitability}", 
            font=FONT_LABEL_BOLD, 
            text_color=banner_fg,
            justify="center"
        )
        lbl_status.pack(fill="x", padx=15, pady=10)

        lbl_conf_reason = ctk.CTkLabel(scroll_frame, text=assessment_dict.get("confidence_reason", ""), font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED)
        lbl_conf_reason.pack(anchor="w", padx=5, pady=(0, 10))

        # 2b. Assessment Scope Card
        scope_card = ctk.CTkFrame(scroll_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        scope_card.pack(fill="x", pady=10)
        
        ctk.CTkLabel(scope_card, text="🔬 Assessment Scope", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY, anchor="w").pack(anchor="w", padx=15, pady=(12, 5))
        
        scope_inner = ctk.CTkFrame(scope_card, fg_color="transparent")
        scope_inner.pack(fill="x", padx=15, pady=(5, 12))
        
        pkg_type = assessment_dict.get("detected_package_type", "N/A")
        tested_cnt = assessment_dict.get("tested_count", 0)
        passed_params = assessment_dict.get("passed_parameters", [])
        failed_params_list = [f.get("parameter", "") for f in assessment_dict.get("failed_parameters", [])]
        tested_names = [name.title() for name in (passed_params + failed_params_list) if name]
        tested_names_str = ", ".join(tested_names) if tested_names else "None"
        scope_stmt = assessment_dict.get("scope_statement", "No scope statement available.")
        
        scope_info = f"• Test Profile: {pkg_type}\n• Parameters Tested ({tested_cnt}): {tested_names_str}"
        lbl_scope_info = ctk.CTkLabel(scope_inner, text=scope_info, font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", anchor="w", wraplength=440)
        lbl_scope_info.pack(fill="x", pady=2)
        
        lim_bg = "#F1F5F9"
        lim_fg = "#475569"
        if "only" in scope_stmt.lower() or "cannot" in scope_stmt.lower() or "not verified" in scope_stmt.lower():
            lim_bg = "#EFF6FF"
            lim_fg = "#1E40AF"
            
        lim_frm = ctk.CTkFrame(scope_inner, fg_color=lim_bg, corner_radius=6)
        lim_frm.pack(fill="x", pady=(8, 2))
        
        ctk.CTkLabel(lim_frm, text="SCIENTIFIC SCOPE & LIMITATIONS", font=FONT_CAPTION_BOLD, text_color=lim_fg).pack(anchor="w", padx=12, pady=(6, 2))
        lbl_lim_val = ctk.CTkLabel(lim_frm, text=scope_stmt, font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", anchor="w", wraplength=420)
        lbl_lim_val.pack(fill="x", padx=12, pady=(2, 8))

        # 3. Health Score Breakdown
        score_card = ctk.CTkFrame(scroll_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        score_card.pack(fill="x", pady=10)
        
        ctk.CTkLabel(score_card, text="🎯 Health Score Breakdown", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY, anchor="w").pack(anchor="w", padx=15, pady=(12, 5))
        
        score_table = ctk.CTkFrame(score_card, fg_color="transparent")
        score_table.pack(fill="x", padx=15, pady=(5, 12))
        score_table.grid_columnconfigure(0, weight=3)
        score_table.grid_columnconfigure(1, weight=1)
        score_table.grid_columnconfigure(2, weight=1)
        
        lbl_h1 = ctk.CTkLabel(score_table, text="Component", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED, anchor="w")
        lbl_h1.grid(row=0, column=0, sticky="w", pady=2)
        lbl_h2 = ctk.CTkLabel(score_table, text="Sub-score", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED, anchor="center")
        lbl_h2.grid(row=0, column=1, sticky="ew", pady=2)
        lbl_h3 = ctk.CTkLabel(score_table, text="Penalty Impact", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED, anchor="e")
        lbl_h3.grid(row=0, column=2, sticky="e", pady=2)
        
        lbl_b1 = ctk.CTkLabel(score_table, text="Base Score", font=FONT_LABEL, text_color=COLOR_TEXT, anchor="w")
        lbl_b1.grid(row=1, column=0, sticky="w", pady=2)
        lbl_b2 = ctk.CTkLabel(score_table, text="100.0", font=FONT_LABEL, text_color=COLOR_TEXT, anchor="center")
        lbl_b2.grid(row=1, column=1, sticky="ew", pady=2)
        lbl_b3 = ctk.CTkLabel(score_table, text="0.00", font=FONT_LABEL, text_color=COLOR_TEXT, anchor="e")
        lbl_b3.grid(row=1, column=2, sticky="e", pady=2)
        
        penalties = assessment_dict.get("penalties", [])
        row_idx = 2
        for p in penalties:
            p_name = p["parameter"]
            subscore = p["subscore"]
            penalty = p["penalty"]
            
            lbl_p1 = ctk.CTkLabel(score_table, text=p_name, font=FONT_LABEL, text_color=COLOR_TEXT, anchor="w")
            lbl_p1.grid(row=row_idx, column=0, sticky="w", pady=2)
            
            lbl_p2 = ctk.CTkLabel(score_table, text=f"{subscore:.1f}/100", font=FONT_LABEL, text_color=COLOR_TEXT, anchor="center")
            lbl_p2.grid(row=row_idx, column=1, sticky="ew", pady=2)
            
            lbl_p3 = ctk.CTkLabel(score_table, text=f"{penalty:.2f}", font=FONT_LABEL_BOLD, text_color=COLOR_FAILURE, anchor="e")
            lbl_p3.grid(row=row_idx, column=2, sticky="e", pady=2)
            row_idx += 1
            
        div = ctk.CTkFrame(score_table, fg_color=COLOR_BORDER, height=1)
        div.grid(row=row_idx, column=0, columnspan=3, sticky="ew", pady=6)
        row_idx += 1
        
        final_score = assessment_dict.get("health_score", 100.0)
        lbl_f1 = ctk.CTkLabel(score_table, text="Final Health Score", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY, anchor="w")
        lbl_f1.grid(row=row_idx, column=0, sticky="w", pady=2)
        lbl_f2 = ctk.CTkLabel(score_table, text="", font=FONT_LABEL, text_color=COLOR_TEXT, anchor="center")
        lbl_f2.grid(row=row_idx, column=1, sticky="ew", pady=2)
        lbl_f3 = ctk.CTkLabel(score_table, text=f"{final_score:.1f}/100", font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLOR_PRIMARY, anchor="e")
        lbl_f3.grid(row=row_idx, column=2, sticky="e", pady=2)

        # 4. Compliance Check
        why_card = ctk.CTkFrame(scroll_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        why_card.pack(fill="x", pady=10)
        
        why_title_text = "Why is it Safe?" if status == "SAFE" else "Standard Deviations & Violations"
        ctk.CTkLabel(why_card, text=f"🔍 {why_title_text}", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY, anchor="w").pack(anchor="w", padx=15, pady=(12, 5))
        
        why_explanations = assessment_dict.get("why_explanations", [])
        why_inner = ctk.CTkFrame(why_card, fg_color="transparent")
        why_inner.pack(fill="x", padx=15, pady=(5, 12))
        
        if not why_explanations:
            ctk.CTkLabel(why_inner, text="No parameter assessments logged.", font=FONT_LABEL, text_color=COLOR_MUTED).pack(anchor="w", pady=2)
        else:
            for exp in why_explanations:
                bullet_frm = ctk.CTkFrame(why_inner, fg_color="transparent")
                bullet_frm.pack(fill="x", pady=3)
                
                is_safe_bullet = exp.startswith("✓")
                emoji_char = "✓" if is_safe_bullet else "•"
                emoji_color = COLOR_SUCCESS if is_safe_bullet else COLOR_FAILURE
                
                cleaned_exp = exp[1:].strip() if exp.startswith("✓") or exp.startswith("•") else exp
                
                lbl_emoji = ctk.CTkLabel(bullet_frm, text=emoji_char, font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=emoji_color)
                lbl_emoji.pack(side="left", padx=(0, 8))
                
                lbl_exp = ctk.CTkLabel(bullet_frm, text=cleaned_exp, font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", wraplength=440, anchor="w")
                lbl_exp.pack(side="left", fill="x", expand=True)

        # 5. Recommendations
        recs_card = ctk.CTkFrame(scroll_frame, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        recs_card.pack(fill="x", pady=10)
        
        ctk.CTkLabel(recs_card, text="💡 Decision Support & Recommendations", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY, anchor="w").pack(anchor="w", padx=15, pady=(12, 5))
        
        recs_inner = ctk.CTkFrame(recs_card, fg_color="transparent")
        recs_inner.pack(fill="x", padx=15, pady=(5, 15))
        
        # Suitable Uses Frame (Green border/background)
        suitable_list = assessment_dict.get("suitable_uses", [])
        if suitable_list:
            suit_frm = ctk.CTkFrame(recs_inner, fg_color="#F0FDF4", border_width=1, border_color="#DCFCE7", corner_radius=6)
            suit_frm.pack(fill="x", pady=5)
            ctk.CTkLabel(suit_frm, text="✅ SUITABLE USES", font=FONT_CAPTION_BOLD, text_color="#15803D").pack(anchor="w", padx=12, pady=(6, 2))
            for use in suitable_list:
                lbl_use = ctk.CTkLabel(suit_frm, text=f"  ✓ {use}", font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", anchor="w")
                lbl_use.pack(fill="x", padx=12, pady=1)
            # Add some spacing
            ctk.CTkFrame(suit_frm, fg_color="transparent", height=4).pack()
            
        # Not Recommended / Restricted Uses Frame (Red/Orange border/background)
        restricted_list = assessment_dict.get("not_recommended_uses", [])
        if restricted_list:
            restr_frm = ctk.CTkFrame(recs_inner, fg_color="#FDF2F2", border_width=1, border_color="#FDE8E8", corner_radius=6)
            restr_frm.pack(fill="x", pady=5)
            ctk.CTkLabel(restr_frm, text="❌ NOT RECOMMENDED / RESTRICTED USES", font=FONT_CAPTION_BOLD, text_color="#9B1C1C").pack(anchor="w", padx=12, pady=(6, 2))
            for use in restricted_list:
                lbl_use = ctk.CTkLabel(restr_frm, text=f"  {use}", font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", anchor="w", wraplength=400)
                lbl_use.pack(fill="x", padx=12, pady=1)
            # Add some spacing
            ctk.CTkFrame(restr_frm, fg_color="transparent", height=4).pack()
            
        sources = assessment_dict.get("possible_sources", "Unknown")
        causes = assessment_dict.get("possible_causes", "Unknown")
        
        source_frm = ctk.CTkFrame(recs_inner, fg_color="#F8FAFC", border_width=1, border_color="#E2E8F0", corner_radius=6)
        source_frm.pack(fill="x", pady=5)
        
        ctk.CTkLabel(source_frm, text="🔍 GEOLOGICAL SOURCE & CONTAMINATION CAUSE", font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED).pack(anchor="w", padx=12, pady=(6, 2))
        
        source_details = f"• Probable Source: {sources}\n• Geological/Environmental Cause: {causes}"
        lbl_source_val = ctk.CTkLabel(source_frm, text=source_details, font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", anchor="w", wraplength=420)
        lbl_source_val.pack(fill="x", padx=12, pady=(2, 8))
        
        recs_list = assessment_dict.get("recommendations", [])
        if recs_list:
            for idx, r in enumerate(recs_list):
                rec_item_frm = ctk.CTkFrame(recs_inner, fg_color="#F0FDF4" if risk_l == "SAFE" else "#FFFBEB", border_width=1, border_color="#DCFCE7" if risk_l == "SAFE" else "#FEF3C7", corner_radius=6)
                rec_item_frm.pack(fill="x", pady=4)
                
                lbl_r_title = ctk.CTkLabel(rec_item_frm, text=f"ACTION REQUIRED ({r.get('concern', 'General').upper()})" if r.get('concern') != "None" else "ACTION REQUIRED", font=FONT_CAPTION_BOLD, text_color="#15803D" if risk_l == "SAFE" else "#B45309")
                lbl_r_title.pack(anchor="w", padx=12, pady=(6, 2))
                
                lbl_r_val = ctk.CTkLabel(rec_item_frm, text=r.get("action", ""), font=FONT_LABEL_BOLD if idx == 0 else FONT_LABEL, text_color=COLOR_TEXT, justify="left", anchor="w", wraplength=420)
                lbl_r_val.pack(fill="x", padx=12, pady=(2, 8))

        btn_close = ctk.CTkButton(
            main_frame,
            text="Close Diagnostics",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_SECONDARY,
            height=36,
            corner_radius=6,
            command=drawer.destroy
        )
        btn_close.pack(fill="x", padx=5, pady=(5, 5))

    # =================================================================
    # SECTION 1: EXECUTIVE INSIGHTS
    # =================================================================
    def build_overview_section(self):
        self.create_section_header(self.section_overview, "📑 Executive Insights & Observations")
        
        insights_frame = ctk.CTkFrame(self.section_overview, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        insights_frame.pack(fill="x", padx=5)
        
        txt_path = os.path.join("outputs", "analytics", "insights_report.json")
        insights_list = []
        if os.path.exists(txt_path):
            try:
                with open(txt_path, "r", encoding="utf-8") as f:
                    insights_list = json.load(f).get("observations", [])
            except Exception:
                pass
                
        if not insights_list:
            txt_fallback = os.path.join("outputs", "analytics", "insights_report.txt")
            if os.path.exists(txt_fallback):
                try:
                    with open(txt_fallback, "r", encoding="utf-8") as f:
                        lines = [l.strip() for l in f.readlines() if l.strip() and not l.startswith("==") and not l.startswith("AQUA")]
                    for l in lines:
                        if l.startswith("•"):
                            l = l[1:].strip()
                        insights_list.append({"parameter": "General", "insight": l, "type": "info"})
                except Exception:
                    pass
                    
        if not insights_list:
            ctk.CTkLabel(insights_frame, text="No executive observations generated.", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED).pack(pady=20)
        else:
            list_container = ctk.CTkFrame(insights_frame, fg_color="transparent")
            list_container.pack(fill="x", padx=15, pady=15)
            
            for idx, item in enumerate(insights_list):
                param = item.get("parameter", "").upper()
                text = item.get("insight", "")
                sev_type = item.get("type", "info")
                
                if sev_type == "danger" or sev_type == "warning":
                    bg = "#FEE2E2" if sev_type == "danger" else "#FEF3C7"
                    fg = "#991B1B" if sev_type == "danger" else "#92400E"
                    emoji = "⚠️"
                elif sev_type == "success":
                    bg = "#D1FAE5"
                    fg = "#065F46"
                    emoji = "✅"
                else:
                    bg = "#E0F2FE"
                    fg = "#0369A1"
                    emoji = "ℹ️"
                    
                item_frm = ctk.CTkFrame(list_container, fg_color="#FFFFFF", border_width=1, border_color=COLOR_BORDER, corner_radius=6)
                item_frm.pack(fill="x", pady=4)
                
                badge = ctk.CTkLabel(item_frm, text=f" {emoji} {param} ", font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"), text_color=fg, fg_color=bg, corner_radius=4)
                badge.pack(anchor="w", padx=12, pady=(8, 4))
                
                txt_lbl = ctk.CTkLabel(item_frm, text=text, font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", wraplength=700, anchor="w")
                txt_lbl.pack(fill="x", padx=12, pady=(0, 8))

    # =================================================================
    # SECTION 2: HEALTH SCORE ANALYSIS
    # =================================================================
    def build_health_section(self):
        self.create_section_header(self.section_health, "🎯 Water Quality Health Score Analysis")
        
        card = ctk.CTkFrame(self.section_health, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card.pack(fill="x", padx=5)
        
        card.grid_columnconfigure(0, weight=1) # WQI Gauge
        card.grid_columnconfigure(1, weight=2) # Info panel
        
        health_score = self.dashboard_cache.get("avg_health_score", 0.0)
        
        # 1. Gauge Frame
        gauge_inner = ctk.CTkFrame(card, fg_color="transparent")
        gauge_inner.grid(row=0, column=0, padx=20, pady=15, sticky="nsew")
        gauge_inner.grid_columnconfigure(0, weight=1)
        
        self.wqi_gauge = CircularGauge(gauge_inner, size=180, bg_color=COLOR_CARD)
        self.wqi_gauge.grid(row=0, column=0, padx=10, pady=10)
        self.wqi_gauge.set_value(health_score, label="Health Index")
        
        # 2. Info panel
        info_panel = ctk.CTkFrame(card, fg_color="transparent")
        info_panel.grid(row=0, column=1, padx=20, pady=15, sticky="nsew")
        
        rating = "Excellent"
        rating_color = "#10B981"
        rating_desc = "Water sample parameter measurements indicate pristine chemical and physical attributes fully compliant with BIS limits."
        
        if health_score < 50:
            rating = "Unsafe"
            rating_color = COLOR_FAILURE
            rating_desc = "Significant parameter deviations detected. High concentrations of critical pollutants may pose immediate health hazards."
        elif health_score < 65:
            rating = "Poor"
            rating_color = "#EA580C"
            rating_desc = "Elevated parameter limits detected across multiple columns. Remediation or filtration is strongly recommended."
        elif health_score < 80:
            rating = "Moderate"
            rating_color = "#D97706"
            rating_desc = "A few parameters exceed the acceptable standards. Minor levels of impurities are present but generally tolerable."
        elif health_score < 95:
            rating = "Good"
            rating_color = "#3B82F6"
            rating_desc = "Water quality characteristics represent acceptable levels with minimal standard violations. Safe for distribution."
            
        ctk.CTkLabel(info_panel, text="CLASSIFICATION", font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED, anchor="w").pack(anchor="w", pady=(15, 2))
        ctk.CTkLabel(info_panel, text=rating.upper(), font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"), text_color=rating_color, anchor="w").pack(anchor="w", pady=(0, 10))
        
        desc_box = ctk.CTkLabel(info_panel, text=rating_desc, font=FONT_LABEL, text_color=COLOR_TEXT, wraplength=480, justify="left", anchor="w")
        desc_box.pack(anchor="w", fill="x", expand=True)

    # =================================================================
    # SECTION 3: COMPLIANCE ANALYSIS
    # =================================================================
    def build_compliance_section(self):
        self.create_section_header(self.section_compliance, "🛡️ Standards Compliance Dashboard")
        
        # Load from compliance_report.json
        comp_path = os.path.join("outputs", "analytics", "compliance_report.json")
        total_samples = 0
        compliant_samples = 0
        non_compliant_samples = 0
        comp_val = 0.0
        param_compliance = []
        
        if os.path.exists(comp_path):
            try:
                with open(comp_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    total_samples = data.get("total_samples", 0)
                    compliant_samples = data.get("compliant_samples", 0)
                    non_compliant_samples = data.get("non_compliant_samples", 0)
                    comp_val = data.get("overall_compliance_rate_pct", 0.0)
                    param_compliance = data.get("parameter_compliance", [])
            except Exception as e:
                print(f"[UI ERROR] Failed to parse compliance_report.json: {e}")
                
        # 1. Main Compliance Summary Card (donut chart left, rate metrics right)
        summary_card = ctk.CTkFrame(self.section_compliance, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        summary_card.pack(fill="x", padx=5, pady=(0, 10))
        summary_card.grid_columnconfigure(0, weight=1) # Donut chart
        summary_card.grid_columnconfigure(1, weight=1) # Summary statistics
        
        # Donut Chart (Left Column)
        pie_path = os.path.join("outputs", "analytics", "charts", "compliance_pie_chart.png")
        chart_widget = self.load_image_helper(summary_card, "compliance_pie_matrix", pie_path, size=(280, 180))
        chart_widget.grid(row=0, column=0, padx=20, pady=15, sticky="nsew")
        
        # Summary statistics panel (Right Column)
        stats_panel = ctk.CTkFrame(summary_card, fg_color="transparent")
        stats_panel.grid(row=0, column=1, padx=20, pady=15, sticky="nsew")
        
        ctk.CTkLabel(stats_panel, text="COMPLIANCE OVERVIEW", font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED, anchor="w").pack(anchor="w", pady=(10, 2))
        
        comp_rate_lbl = ctk.CTkLabel(stats_panel, text=f"Compliance Rate: {comp_val:.1f}%", font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"), text_color=COLOR_PRIMARY, anchor="w")
        comp_rate_lbl.pack(anchor="w", pady=(0, 10))
        
        compliant_lbl = ctk.CTkLabel(stats_panel, text=f"• Compliant Samples: {compliant_samples}", font=FONT_LABEL_BOLD, text_color=COLOR_SUCCESS, anchor="w")
        compliant_lbl.pack(anchor="w", pady=2)
        
        non_compliant_lbl = ctk.CTkLabel(stats_panel, text=f"• Non-Compliant Samples: {non_compliant_samples}", font=FONT_LABEL_BOLD, text_color=COLOR_FAILURE, anchor="w")
        non_compliant_lbl.pack(anchor="w", pady=2)
        
        tot_samples_lbl = ctk.CTkLabel(stats_panel, text=f"• Total Dataset Samples: {total_samples}", font=FONT_LABEL, text_color=COLOR_TEXT, anchor="w")
        tot_samples_lbl.pack(anchor="w", pady=2)

        # Extract parameters with violations > 0 and calculate percentages
        violated_params = []
        total_violations = 0
        for item in param_compliance:
            violations = item.get("Acceptable Violations", 0)
            if violations > 0:
                violated_params.append({
                    "name": item.get("Parameter", "N/A"),
                    "count": violations
                })
                total_violations += violations
        
        # Sort descending by violation count
        violated_params = sorted(violated_params, key=lambda x: x["count"], reverse=True)

        # 2. Parameter Violation Breakdown Chart Card
        breakdown_card = ctk.CTkFrame(self.section_compliance, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        breakdown_card.pack(fill="x", padx=5, pady=10)
        breakdown_card.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(breakdown_card, text="📊 Parameter Violation Analysis", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=20, pady=(15, 5))
        
        chart_inner = ctk.CTkFrame(breakdown_card, fg_color="transparent")
        chart_inner.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 15))
        chart_inner.grid_columnconfigure(0, weight=3) # Parameter name
        chart_inner.grid_columnconfigure(1, weight=5) # Progress bar
        chart_inner.grid_columnconfigure(2, weight=2) # Stats label

        if not violated_params:
            lbl_empty = ctk.CTkLabel(chart_inner, text="No parameter violations detected. All sample measurements are compliant with standards.", font=FONT_LABEL_BOLD, text_color=COLOR_SUCCESS)
            lbl_empty.grid(row=0, column=0, columnspan=3, pady=20, sticky="ew")
        else:
            for idx, p in enumerate(violated_params):
                p_name = p["name"]
                count = p["count"]
                pct = (count / total_violations) * 100 if total_violations > 0 else 0.0
                
                # Label
                lbl_name = ctk.CTkLabel(chart_inner, text=p_name, font=FONT_LABEL_BOLD, text_color=COLOR_TEXT, anchor="w")
                lbl_name.grid(row=idx, column=0, padx=(5, 10), pady=6, sticky="w")
                
                # Progress bar
                bar = ctk.CTkProgressBar(chart_inner, height=12, fg_color="#F1F5F9", progress_color=COLOR_FAILURE, corner_radius=6)
                bar.grid(row=idx, column=1, padx=10, pady=6, sticky="ew")
                bar.set(count / total_violations if total_violations > 0 else 0.0)
                
                # Value label
                lbl_val = ctk.CTkLabel(chart_inner, text=f"{count} ({pct:.1f}%)", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY, anchor="w")
                lbl_val.grid(row=idx, column=2, padx=(10, 5), pady=6, sticky="w")

        # 3. Compliance Insights Panel Card
        insights_card = ctk.CTkFrame(self.section_compliance, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        insights_card.pack(fill="x", padx=5, pady=10)
        
        ctk.CTkLabel(insights_card, text="💡 Compliance Insights", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).pack(anchor="w", padx=20, pady=(15, 5))
        
        insights_inner = ctk.CTkFrame(insights_card, fg_color="transparent")
        insights_inner.pack(fill="x", padx=20, pady=(0, 15))
        
        # Generate dynamic observations
        observations = []
        if total_violations == 0:
            observations.append("All parameter measurements conform perfectly to BIS standards.")
            observations.append("Compliance rate is at 100%, indicating optimal water quality safety.")
        else:
            top_p = violated_params[0]["name"]
            top_count = violated_params[0]["count"]
            top_pct = (top_count / total_violations) * 100
            observations.append(f"{top_p} is the most violated parameter.")
            observations.append(f"{top_pct:.1f}% of all violations are related to {top_p.lower()} levels.")
            
            if len(violated_params) > 1:
                sec_p = violated_params[1]["name"]
                sec_count = violated_params[1]["count"]
                sec_pct = (sec_count / total_violations) * 100
                observations.append(f"{sec_p} contributes to {sec_pct:.1f}% of non-compliance cases.")
            
            rare_viols = [p["name"] for p in violated_params if p["count"] == 1 or (p["count"] / total_violations) <= 0.15]
            rare_viols = [x for x in rare_viols if x not in [top_p] + ([sec_p] if len(violated_params) > 1 else [])]
            if rare_viols:
                rare_str = ", ".join(rare_viols)
                observations.append(f"{rare_str} violations are rare.")
            
            focus_targets = [p["name"] for p in violated_params[:2]]
            focus_str = " and ".join(focus_targets)
            observations.append(f"Compliance improvement efforts should focus on {focus_str}.")
            
        for obs in observations:
            bullet_frm = ctk.CTkFrame(insights_inner, fg_color="transparent")
            bullet_frm.pack(fill="x", pady=3)
            
            bullet_lbl = ctk.CTkLabel(bullet_frm, text="•", font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLOR_SECONDARY)
            bullet_lbl.pack(side="left", padx=(5, 10))
            
            text_lbl = ctk.CTkLabel(bullet_frm, text=obs, font=FONT_LABEL, text_color=COLOR_TEXT, wraplength=750, justify="left", anchor="w")
            text_lbl.pack(side="left", fill="x", expand=True)

        # 4. Top Violated Parameters Table Card
        table_card = ctk.CTkFrame(self.section_compliance, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        table_card.pack(fill="x", padx=5, pady=10)
        table_card.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(table_card, text="📋 Top Violated Parameters Summary", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=20, pady=(15, 10))
        
        table_inner = ctk.CTkFrame(table_card, fg_color="transparent")
        table_inner.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        
        headers = ["Parameter Name", "Acceptable Limit", "Tested Samples", "Violations Count", "Violation Rate"]
        for col_idx, h in enumerate(headers):
            table_inner.grid_columnconfigure(col_idx, weight=2 if col_idx == 0 else 1)
            lbl = ctk.CTkLabel(table_inner, text=h, font=FONT_LABEL_BOLD, text_color=COLOR_MUTED, anchor="w" if col_idx == 0 else "center")
            lbl.grid(row=0, column=col_idx, padx=5, pady=5, sticky="ew")
            
        row_idx = 1
        for item in param_compliance:
            viols = item.get("Acceptable Violations", 0)
            if viols > 0:
                p_name = item.get("Parameter", "N/A")
                limit = item.get("Acceptable Limit", "N/A")
                tested = item.get("Tested Samples", 0)
                rate = item.get("Acceptable Violation %", 0.0)
                
                bg_col = "#F8FAFC" if row_idx % 2 == 0 else "#FFFFFF"
                row_frm = ctk.CTkFrame(table_inner, fg_color=bg_col, corner_radius=4)
                row_frm.grid(row=row_idx, column=0, columnspan=5, sticky="ew", pady=2)
                for col in range(5):
                    row_frm.grid_columnconfigure(col, weight=2 if col == 0 else 1)
                    
                cell_vals = [p_name, str(limit), str(tested), str(viols), f"{rate:.1f}%"]
                for col_idx, cell_val in enumerate(cell_vals):
                    lbl = ctk.CTkLabel(row_frm, text=cell_val, font=FONT_LABEL_BOLD if col_idx == 0 else FONT_LABEL, text_color=COLOR_TEXT, anchor="w" if col_idx == 0 else "center")
                    lbl.grid(row=0, column=col_idx, padx=5, pady=6, sticky="ew")
                
                row_idx += 1
                
        if row_idx == 1:
            ctk.CTkLabel(table_inner, text="No standard violations detected in any parameter.", font=FONT_LABEL).grid(row=1, column=0, columnspan=5, pady=20)

    # =================================================================
    # SECTION 4: TREND ANALYSIS
    # =================================================================
    def build_trends_section(self):
        self.create_section_header(self.section_trends, "📈 Water Quality Trend Analysis")
        
        card = ctk.CTkFrame(self.section_trends, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card.pack(fill="x", padx=5)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(0, weight=0) # Controls Header
        card.grid_rowconfigure(1, weight=0) # Trend Plot Card
        
        ctrl_frame = ctk.CTkFrame(card, fg_color="transparent")
        ctrl_frame.grid(row=0, column=0, sticky="ew", padx=5, pady=(5, 10))
        
        lbl_sel = ctk.CTkLabel(ctrl_frame, text="📈 SELECT PARAMETER FOR MONTHLY TREND LINE:", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY)
        lbl_sel.pack(side="left", padx=20, pady=15)
        
        selected_param = "pH"
        if hasattr(self, "trend_param_menu") and self.trend_param_menu:
            selected_param = self.trend_param_menu.get()
            
        self.trend_param_menu = ctk.CTkOptionMenu(
            ctrl_frame,
            values=["pH", "Total Dissolved Solids", "Total Hardness", "Chloride"],
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_PRIMARY,
            button_hover_color=COLOR_SECONDARY,
            dropdown_font=FONT_LABEL,
            command=self.update_trend_plot
        )
        self.trend_param_menu.set(selected_param)
        self.trend_param_menu.pack(side="right", padx=20, pady=15)
        
        self.trend_plot_container = ctk.CTkFrame(card, fg_color="transparent")
        self.trend_plot_container.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 20))
        self.trend_plot_container.grid_columnconfigure(0, weight=1)
        self.trend_plot_container.grid_rowconfigure(0, weight=0)
        self.trend_plot_container.grid_rowconfigure(1, weight=0)
        
        self.trend_desc_lbl = ctk.CTkLabel(self.trend_plot_container, text="", font=FONT_LABEL_BOLD, wraplength=750, justify="left", anchor="w")
        self.trend_desc_lbl.grid(row=0, column=0, sticky="ew", padx=20, pady=(5, 10))
        
        self.update_trend_plot(selected_param)

    def update_trend_plot(self, param_name):
        for child in self.trend_plot_container.winfo_children():
            if child != self.trend_desc_lbl:
                child.destroy()
            
        param_file_slug = param_name.replace(" ", "_").lower()
        trend_path = os.path.join("outputs", "analytics", "charts", "trends", f"{param_file_slug}_trend.png")
        
        desc_text = ""
        desc_color = COLOR_TEXT
        json_path = os.path.join("outputs", "analytics", "trend_analysis.json")
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    trend_data = json.load(f)
                p_data = trend_data.get("parameters", {}).get(param_name, {})
                if p_data:
                    direction = p_data.get("direction", "Stable")
                    slope = p_data.get("slope", 0.0)
                    desc_text = f"Trend Direction: {direction.upper()}  |  Slope Rate: {slope:.4f}/month"
                    if direction == "Increasing":
                        desc_color = COLOR_FAILURE
                    elif direction == "Decreasing":
                        desc_color = COLOR_SUCCESS
                    else:
                        desc_color = COLOR_MUTED
            except Exception as e:
                print(f"Error reading trend json: {e}")
                
        self.trend_desc_lbl.configure(text=desc_text, text_color=desc_color)
        
        plot_widget = self.load_image_helper(self.trend_plot_container, f"{param_file_slug}_trend_plot", trend_path, size=(800, 320))
        plot_widget.grid(row=1, column=0, padx=20, pady=5)

    # =================================================================
    # SECTION 5: CORRELATION MAPPING
    # =================================================================
    def build_correlations_section(self):
        self.create_section_header(self.section_correlations, "🔗 Parameter Correlation Mapping")
        
        card = ctk.CTkFrame(self.section_correlations, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card.pack(fill="x", padx=5)
        card.grid_columnconfigure(0, weight=5)  # Left Heatmap
        card.grid_columnconfigure(1, weight=4)  # Right summary list
        card.grid_rowconfigure(0, weight=1)
        
        left_frame = ctk.CTkFrame(card, fg_color="transparent")
        left_frame.grid(row=0, column=0, sticky="nsew", padx=20, pady=15)
        left_frame.grid_columnconfigure(0, weight=1)
        left_frame.grid_rowconfigure(1, weight=1)
        
        ctk.CTkLabel(left_frame, text="📊 Pearson Correlation Matrix Heatmap", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=20, pady=10)
        
        heatmap_path = os.path.join("outputs", "analytics", "charts", "correlation_heatmap.png")
        chart_widget = self.load_image_helper(left_frame, "correlation_heatmap", heatmap_path, size=(480, 420))
        chart_widget.grid(row=1, column=0, padx=20, pady=(0, 20))
        
        right_frame = ctk.CTkFrame(card, fg_color="transparent")
        right_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=15)
        right_frame.grid_columnconfigure(0, weight=1)
        right_frame.grid_rowconfigure(1, weight=1)
        
        ctk.CTkLabel(right_frame, text="🔗 Key Significant Relationships", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=20, pady=10)
        
        rels_list = []
        exec_path = os.path.join("outputs", "analytics", "executive_summary.json")
        if os.path.exists(exec_path):
            try:
                with open(exec_path, "r", encoding="utf-8") as f:
                    rels_list = json.load(f).get("correlations", [])
            except Exception:
                pass
                
        # Sort relationships by absolute correlation strength (highest first)
        rels_list = sorted(rels_list, key=lambda x: abs(x.get("Correlation (r)", 0.0)), reverse=True)
                
        # Dedicated CTkScrollableFrame with fixed maximum height matching heatmap height (420px)
        rels_scroll = ctk.CTkScrollableFrame(right_frame, fg_color="transparent", height=420)
        rels_scroll.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        
        if not rels_list:
            ctk.CTkLabel(rels_scroll, text="No strong or moderate correlation\nrelationships identified in dataset.", font=FONT_LABEL_BOLD, text_color=COLOR_MUTED).pack(pady=40)
        else:
            for idx, r in enumerate(rels_list, start=1):
                p1 = r.get("Parameter 1")
                p2 = r.get("Parameter 2")
                r_val = r.get("Correlation (r)", 0.0)
                
                # Determine absolute value and color-code entries
                r_abs = abs(r_val)
                if r_val > 0:
                    if r_abs >= 0.7:
                        badge_text = "Strong Positive"
                        badge_color = "#D1FAE5"  # Light green
                        text_color = "#065F46"   # Dark green
                    else:
                        badge_text = "Moderate Positive"
                        badge_color = "#DBEAFE"  # Light blue
                        text_color = "#1E3A8A"   # Dark blue
                else:
                    if r_abs >= 0.7:
                        badge_text = "Strong Negative"
                        badge_color = "#FEE2E2"  # Light red
                        text_color = "#991B1B"   # Dark red
                    else:
                        badge_text = "Moderate Negative"
                        badge_color = "#FFEDD5"  # Light orange
                        text_color = "#9A3412"   # Dark orange
                
                bg_col = "#F8FAFC" if idx % 2 == 0 else "#FFFFFF"
                
                rel_card = ctk.CTkFrame(rels_scroll, fg_color=bg_col, border_width=1, border_color=COLOR_BORDER, corner_radius=6)
                rel_card.pack(fill="x", pady=4)
                
                ctk.CTkLabel(rel_card, text=f"🔗 {p1}  ↔  {p2}", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT).pack(anchor="w", padx=15, pady=(8, 2))
                
                info_box = ctk.CTkFrame(rel_card, fg_color="transparent")
                info_box.pack(fill="x", padx=15, pady=(0, 8))
                
                ctk.CTkLabel(info_box, text=f"r = {r_val:.2f}", font=FONT_LABEL_BOLD, text_color=text_color).pack(side="left")
                
                badge_lbl = ctk.CTkLabel(info_box, text=f" {badge_text.upper()} ", font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"),
                                         text_color=text_color, fg_color=badge_color, corner_radius=4, height=16)
                badge_lbl.pack(side="right", padx=5)


    # =================================================================
    # SECTION 6: PARAMETER EXPLORER
    # =================================================================
    def build_explorer_section(self):
        self.create_section_header(self.section_explorer, "🔍 Parameter Distribution Explorer")
        
        card = ctk.CTkFrame(self.section_explorer, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        card.pack(fill="x", padx=5)
        card.grid_columnconfigure(0, weight=4)  # Left Info panel
        card.grid_columnconfigure(1, weight=5)  # Right Charts
        card.grid_rowconfigure(0, weight=1)
        
        left_frm = ctk.CTkFrame(card, fg_color="transparent")
        left_frm.grid(row=0, column=0, sticky="nsew", padx=(5, 10), pady=10)
        left_frm.grid_columnconfigure(0, weight=1)
        left_frm.grid_rowconfigure(0, weight=0) # Dropdown
        left_frm.grid_rowconfigure(1, weight=1) # Details Scrollable
        
        sel_card = ctk.CTkFrame(left_frm, fg_color="transparent")
        sel_card.grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 10))
        
        ctk.CTkLabel(sel_card, text="🔍 SELECT WATER PARAMETER:", font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY).pack(side="left", padx=15, pady=12)
        
        selected_param = "pH"
        if hasattr(self, "exp_param_menu") and self.exp_param_menu:
            selected_param = self.exp_param_menu.get()
            
        self.exp_param_menu = ctk.CTkOptionMenu(
            sel_card,
            values=["pH", "Total Dissolved Solids", "Turbidity", "Total Hardness", "Chloride", "Fluoride", "Sulphate"],
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            button_color=COLOR_PRIMARY,
            button_hover_color=COLOR_SECONDARY,
            dropdown_font=FONT_LABEL,
            command=self.update_explorer_data
        )
        self.exp_param_menu.set(selected_param)
        self.exp_param_menu.pack(side="right", padx=15, pady=12)
        
        detail_card = ctk.CTkFrame(left_frm, fg_color="transparent")
        detail_card.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        
        self.exp_details_widgets = {}
        
        def add_info_section(parent, title, text_key):
            frm = ctk.CTkFrame(parent, fg_color="#F8FAFC", border_width=1, border_color="#E2E8F0", corner_radius=6)
            frm.pack(fill="x", padx=15, pady=6)
            ctk.CTkLabel(frm, text=title.upper(), font=FONT_CAPTION_BOLD, text_color=COLOR_MUTED).pack(anchor="w", padx=12, pady=(8, 2))
            val_lbl = ctk.CTkLabel(frm, text="", font=FONT_LABEL, text_color=COLOR_TEXT, justify="left", anchor="w", wraplength=280)
            val_lbl.pack(fill="x", padx=12, pady=(0, 8))
            self.exp_details_widgets[text_key] = val_lbl

        add_info_section(detail_card, "📈 Distribution Shape & Skewness", "dist")
        add_info_section(detail_card, "⚠️ Outlier & Anomaly Information", "outliers")
        add_info_section(detail_card, "🛡️ BIS Compliance Standard Information", "compliance")
        
        right_frm = ctk.CTkFrame(card, fg_color="transparent")
        right_frm.grid(row=0, column=1, sticky="nsew", padx=(10, 5), pady=10)
        right_frm.grid_columnconfigure(0, weight=1)
        right_frm.grid_rowconfigure(0, weight=0) # Title
        right_frm.grid_rowconfigure(1, weight=1) # Charts
        
        self.exp_charts_title = ctk.CTkLabel(right_frm, text="📈 PARAMETER VISUALIZATIONS", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY)
        self.exp_charts_title.grid(row=0, column=0, sticky="w", padx=20, pady=15)
        
        self.exp_charts_container = ctk.CTkFrame(right_frm, fg_color="transparent")
        self.exp_charts_container.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        self.exp_charts_container.grid_columnconfigure((0, 1), weight=1)
        self.exp_charts_container.grid_rowconfigure(0, weight=1)
        
        self.update_explorer_data(selected_param)

    def update_explorer_data(self, param_name):
        for child in self.exp_charts_container.winfo_children():
            child.destroy()
            
        param_file_slug = param_name.replace(" ", "_").lower()
        hist_path = os.path.join("outputs", "analytics", "charts", "distributions", f"{param_file_slug}_histogram.png")
        box_path = os.path.join("outputs", "analytics", "charts", "distributions", f"{param_file_slug}_boxplot.png")
        
        self.exp_charts_title.configure(text=f"📈 Visual Frequency Distributions: {param_name}")
        
        # 1. Update Skewness
        dist_text = "No skewness information calculated."
        summary_path = os.path.join("outputs", "analytics", "distribution_summary.json")
        if os.path.exists(summary_path):
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    recs = json.load(f)
                match = next((item for item in recs if item["parameter"].lower() == param_name.lower()), None)
                if match:
                    shape = match.get("skewness_classification", "Normal")
                    skew_val = match.get("skewness", 0.0)
                    dist_text = f"• Skewness index: {skew_val:.4f}\n• Shape classification: {shape.upper()}\n• Interpretation: The measurements show a {shape.lower()} frequency distribution."
            except Exception:
                pass
        self.exp_details_widgets["dist"].configure(text=dist_text)
        
        # 2. Update Outliers
        outliers_text = "No outliers evaluated."
        if os.path.exists(summary_path):
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    recs = json.load(f)
                match = next((item for item in recs if item["parameter"].lower() == param_name.lower()), None)
                if match:
                    iqr_out = match.get("iqr_outliers_count", 0)
                    z_out = match.get("z_outliers_count", 0)
                    outliers_text = f"• IQR Outliers (outside 1.5x IQR): {iqr_out} sample(s)\n• Z-Score Outliers (|Z| > 3): {z_out} sample(s)\n• Outliers represent unusual laboratory measurements deviating from standard levels."
            except Exception:
                pass
        self.exp_details_widgets["outliers"].configure(text=outliers_text)
        
        # 3. Update Compliance
        comp_text = "No standards compliance mapping found."
        comp_path = os.path.join("outputs", "analytics", "compliance_report.json")
        if os.path.exists(comp_path):
            try:
                with open(comp_path, "r", encoding="utf-8") as f:
                    recs = json.load(f).get("parameter_compliance", [])
                match = next((item for item in recs if item["Parameter"].lower() == param_name.lower()), None)
                if match:
                    lim = match.get("Acceptable Limit", "N/A")
                    tested = match.get("Tested Samples", 0)
                    viols = match.get("Acceptable Violations", 0)
                    rate = 100.0 - match.get("Acceptable Violation %", 0.0)
                    comp_text = f"• BIS Acceptable Limit: {lim}\n• Samples Tested: {tested}\n• Standards Violations: {viols} sample(s)\n• Parameter Compliance Rate: {rate:.1f}%"
            except Exception:
                pass
        self.exp_details_widgets["compliance"].configure(text=comp_text)
        
        # 4. Load charts side-by-side
        hist_widget = self.load_image_helper(self.exp_charts_container, f"{param_file_slug}_hist_exp", hist_path, size=(280, 280))
        hist_widget.grid(row=0, column=0, padx=(0, 5), sticky="nsew")
        
        box_widget = self.load_image_helper(self.exp_charts_container, f"{param_file_slug}_box_exp", box_path, size=(200, 280))
        box_widget.grid(row=0, column=1, padx=(5, 0), sticky="nsew")

    # =================================================================
    # SECTION 7: PARAMETER STATISTICS
    # =================================================================
    def build_statistics_section(self):
        self.create_section_header(self.section_stats, "📋 Parameter Descriptive Statistics")
        
        table_frame = ctk.CTkFrame(self.section_stats, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        table_frame.pack(fill="x", padx=5)
        table_frame.grid_columnconfigure(0, weight=1)
        table_frame.grid_rowconfigure(1, weight=1)
        
        ctk.CTkLabel(table_frame, text="📋 PARAMETER DESCRIPTIVE STATISTICS", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=20, pady=15)
        
        stats_path = os.path.join("outputs", "analytics", "statistical_summary.json")
        stats_records = []
        if os.path.exists(stats_path):
            try:
                with open(stats_path, "r", encoding="utf-8") as f:
                    stats_records = json.load(f)
            except Exception as e:
                print(f"Failed to load stats json: {e}")
                
        # Removed nested CTkScrollableFrame. Using normal CTkFrame to let table expand fully within page scrollbar.
        table_scroll = ctk.CTkFrame(table_frame, fg_color="transparent")
        table_scroll.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        
        headers = ["Parameter", "Count", "Mean", "Median", "Min", "Max", "% Miss", "Std Dev", "Variance"]
        for col_idx, h in enumerate(headers):
            table_scroll.grid_columnconfigure(col_idx, weight=1 if col_idx > 0 else 2)
            lbl = ctk.CTkLabel(table_scroll, text=h, font=FONT_LABEL_BOLD, text_color=COLOR_MUTED, anchor="w" if col_idx == 0 else "center")
            lbl.grid(row=0, column=col_idx, padx=5, pady=5, sticky="ew")
            
        if not stats_records:
            ctk.CTkLabel(table_scroll, text="No statistical summary found.", font=FONT_LABEL).grid(row=1, column=0, columnspan=9, pady=20)
        else:
            for r_idx, r in enumerate(stats_records, start=1):
                bg_col = "#F8FAFC" if r_idx % 2 == 0 else "#FFFFFF"
                row_frm = ctk.CTkFrame(table_scroll, fg_color=bg_col, corner_radius=4)
                row_frm.grid(row=r_idx, column=0, columnspan=9, sticky="ew", pady=2)
                for col in range(9):
                    row_frm.grid_columnconfigure(col, weight=1 if col > 0 else 2)
                    
                p_name = r.get("Parameter", "N/A")
                cnt = str(r.get("Count", "0"))
                
                def fmt(val):
                    if isinstance(val, (float, int)):
                        return f"{val:.2f}"
                    return str(val)
                    
                mean = fmt(r.get("Mean", "N/A"))
                median = fmt(r.get("Median", "N/A"))
                minimum = fmt(r.get("Minimum", "N/A"))
                maximum = fmt(r.get("Maximum", "N/A"))
                pct_miss = f"{r.get('Percent Missing', 0.0):.1f}%"
                std_dev = fmt(r.get("Standard Deviation", "N/A"))
                variance = fmt(r.get("Variance", "N/A"))
                
                cell_vals = [p_name, cnt, mean, median, minimum, maximum, pct_miss, std_dev, variance]
                for col_idx, cell_val in enumerate(cell_vals):
                    lbl = ctk.CTkLabel(row_frm, text=cell_val, font=FONT_LABEL_BOLD if col_idx == 0 else FONT_LABEL, text_color=COLOR_TEXT, anchor="w" if col_idx == 0 else "center")
                    lbl.grid(row=0, column=col_idx, padx=5, pady=6, sticky="ew")

    # =================================================================
    # SECTION 8: EXECUTIVE SUMMARY
    # =================================================================
    def build_executive_summary_section(self):
        self.create_section_header(self.section_exec_summary, "📊 Executive Summary & Report Metadata")
        
        summary_frame = ctk.CTkFrame(self.section_exec_summary, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER, corner_radius=8)
        summary_frame.pack(fill="x", padx=5)
        summary_frame.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(summary_frame, text="📊 Dashboard Summary Report", font=FONT_SUBTITLE, text_color=COLOR_PRIMARY).grid(row=0, column=0, sticky="w", padx=20, pady=(15, 6))
        
        summary_tbl = ctk.CTkFrame(summary_frame, fg_color="transparent")
        summary_tbl.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 20))
        summary_tbl.grid_columnconfigure(0, weight=1)
        summary_tbl.grid_columnconfigure(1, weight=1)
        
        tot_rep = self.dashboard_cache.get("total_reports", 0)
        run_ts = self.dashboard_cache.get("generated_at", "N/A")
        comp_score = self.dashboard_cache.get("overall_compliance_pct", 0.0)
        health_score = self.dashboard_cache.get("avg_health_score", 0.0)
        crit_param = self.dashboard_cache.get("most_violated_param", "N/A")
        
        summary_items = [
            ("Total Reports Processed:", f"{tot_rep} reports"),
            ("Analytics Run Timestamp:", str(run_ts)),
            ("BIS Compliance Score:", f"{comp_score:.2f}%" if isinstance(comp_score, float) else str(comp_score)),
            ("Water Quality Health Score:", f"{health_score:.2f}/100" if isinstance(health_score, float) else str(health_score)),
            ("Most Critical Parameter:", str(crit_param))
        ]
        
        for r_idx, (label, val_text) in enumerate(summary_items):
            lbl_l = ctk.CTkLabel(summary_tbl, text=label, font=FONT_LABEL, text_color=COLOR_MUTED, anchor="w")
            lbl_l.grid(row=r_idx, column=0, sticky="w", pady=4)
            
            lbl_r = ctk.CTkLabel(summary_tbl, text=val_text, font=FONT_LABEL_BOLD, text_color=COLOR_PRIMARY, anchor="w")
            lbl_r.grid(row=r_idx, column=1, sticky="w", pady=4)
            
            if "Critical" in label:
                lbl_r.configure(text_color=COLOR_FAILURE if crit_param != "None" and crit_param != "N/A" else COLOR_SUCCESS)
            elif "Compliance" in label:
                lbl_r.configure(text_color=COLOR_SUCCESS if comp_score >= 90 else (COLOR_WARNING if comp_score >= 75 else COLOR_FAILURE))
