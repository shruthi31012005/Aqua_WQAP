# src/ui/parameters_page.py
import os
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from src.ui.theme import *
from src.database.database_manager import get_all_logged_parameters, log_application_message
from src.export.custom_report_generator import generate_custom_excel
from src.export.excel_report_generator import determine_category, get_pretty_header, BASE_COLUMNS

class CollapsibleSection(ctk.CTkFrame):
    def __init__(self, parent, title, icon, keys, page_instance, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.is_expanded = True
        self.keys = keys
        self.page_instance = page_instance
        self.title_text = title
        self.icon = icon
        
        self.grid_columnconfigure(0, weight=1)
        
        # Header frame
        self.header_frame = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, height=36, corner_radius=6)
        self.header_frame.grid(row=0, column=0, sticky="ew", pady=(4, 2))
        self.header_frame.grid_columnconfigure(1, weight=1)
        
        # Arrow label
        self.arrow_label = ctk.CTkLabel(
            self.header_frame, 
            text="▼", 
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLOR_PRIMARY
        )
        self.arrow_label.grid(row=0, column=0, padx=(12, 8), sticky="w")
        self.arrow_label.bind("<Button-1>", lambda e: self.toggle())
        
        # Title & count label
        count = len(keys)
        self.title_lbl = ctk.CTkLabel(
            self.header_frame, 
            text=f"{icon} {title} ({count})", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        self.title_lbl.grid(row=0, column=1, sticky="w", pady=8)
        self.title_lbl.bind("<Button-1>", lambda e: self.toggle())
        
        # Bind header frame background click
        self.header_frame.bind("<Button-1>", lambda e: self.toggle())
        
        # Control Buttons Frame
        self.ctrl_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        self.ctrl_frame.grid(row=0, column=2, padx=12, sticky="e")
        
        # Select All Button
        self.btn_select_all = ctk.CTkButton(
            self.ctrl_frame,
            text="☑ Select All",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            width=90, height=24,
            fg_color=COLOR_CARD, hover_color="#D1D9E6",
            text_color=COLOR_TEXT,
            corner_radius=4,
            command=self.select_all
        )
        self.btn_select_all.pack(side="left", padx=4)
        
        # Clear All Button
        self.btn_clear_all = ctk.CTkButton(
            self.ctrl_frame,
            text="☐ Clear All",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            width=90, height=24,
            fg_color=COLOR_CARD, hover_color="#D1D9E6",
            text_color=COLOR_TEXT,
            corner_radius=4,
            command=self.clear_all
        )
        self.btn_clear_all.pack(side="left", padx=4)
        
        # Content frame
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
        self.content_frame.grid_columnconfigure((0, 1, 2), weight=1)
        
        # Populate checkboxes
        self.checkboxes = []
        self.populate_checkboxes()
        
        # Grid checkboxes initially to ensure they are visible
        self.regrid_checkboxes(cols=3)
        
        # Bind mousewheel to section frame and header
        self.page_instance.bind_mousewheel_to_widget(self, self.page_instance.scroll_body)
        self.page_instance.bind_mousewheel_to_widget(self.header_frame, self.page_instance.scroll_body)
        
    def populate_checkboxes(self):
        for idx, key in enumerate(self.keys):
            var = tk.BooleanVar(value=True)
            self.page_instance.parameter_checkbox_vars[key] = var
            
            display_name = get_pretty_header(key)
            
            chk = ctk.CTkCheckBox(
                self.content_frame,
                text=display_name,
                variable=var,
                font=FONT_LABEL,
                text_color=COLOR_TEXT,
                fg_color=COLOR_PRIMARY,
                checkmark_color="#FFFFFF",
                border_color=COLOR_BORDER,
                hover_color="#D1D9E6"
            )
            
            self.checkboxes.append((key, chk))
            self.page_instance.checkbox_widgets[key] = chk
            self.page_instance.bind_mousewheel_to_widget(chk, self.page_instance.scroll_body)
            
    def toggle(self):
        if self.is_expanded:
            self.content_frame.grid_forget()
            self.arrow_label.configure(text="▶")
            self.is_expanded = False
        else:
            self.content_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
            self.arrow_label.configure(text="▼")
            self.is_expanded = True
        self.page_instance.update_scroll_region()
            
    def select_all(self):
        for key, chk in self.checkboxes:
            if chk.winfo_manager() == "grid":
                self.page_instance.parameter_checkbox_vars[key].set(True)
                
    def clear_all(self):
        for key, chk in self.checkboxes:
            if chk.winfo_manager() == "grid":
                self.page_instance.parameter_checkbox_vars[key].set(False)

    def update_count_label(self, visible_count):
        self.title_lbl.configure(text=f"{self.icon} {self.title_text} ({visible_count})")

    def regrid_checkboxes(self, cols=None):
        if cols is not None:
            self.page_instance._current_cols = cols
        self.page_instance.refresh_parameters_visibility()


class ParametersPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        # Grid layout for main panel
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # 0. Title Area
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 15))
        
        lbl = ctk.CTkLabel(
            header_frame, 
            text="🧪 Parameter Filtering & Custom Excel Compiler", 
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY
        )
        lbl.pack(anchor="w")
        
        subtitle_lbl = ctk.CTkLabel(
            header_frame,
            text="Select report types and parameters to compile custom reports.",
            font=FONT_LABEL,
            text_color=COLOR_MUTED
        )
        subtitle_lbl.pack(anchor="w", pady=(2, 0))
        
        # =================================================================
        # PRIMARY SCROLLABLE BODY
        # =================================================================
        self.scroll_body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_body.grid(row=1, column=0, sticky="nsew", padx=10, pady=0)
        self.scroll_body.grid_columnconfigure(0, weight=1)
        
        # 1. Report Type Filter Card (Collapsible, inside Scrollable Body)
        self.report_type_card = ctk.CTkFrame(
            self.scroll_body, 
            fg_color=COLOR_CARD, 
            border_width=1, 
            border_color=COLOR_BORDER, 
            corner_radius=6
        )
        self.report_type_card.pack(fill="x", pady=(0, 15), padx=2)
        
        # Header frame
        self.rt_header = ctk.CTkFrame(self.report_type_card, fg_color=COLOR_SIDEBAR, height=36, corner_radius=6)
        self.rt_header.pack(fill="x", padx=10, pady=8)
        
        # Arrow label
        self.rt_arrow_label = ctk.CTkLabel(
            self.rt_header, 
            text="▼", 
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLOR_PRIMARY
        )
        self.rt_arrow_label.pack(side="left", padx=(12, 8))
        
        # Title & count label
        self.rt_title_lbl = ctk.CTkLabel(
            self.rt_header, 
            text="📋 Report Types (0)", 
            font=FONT_SUBTITLE,
            text_color=COLOR_PRIMARY
        )
        self.rt_title_lbl.pack(side="left", pady=8)
        
        # Bind toggles to collapse/expand
        self.rt_header.bind("<Button-1>", lambda e: self.toggle_report_types())
        self.rt_arrow_label.bind("<Button-1>", lambda e: self.toggle_report_types())
        self.rt_title_lbl.bind("<Button-1>", lambda e: self.toggle_report_types())
        
        # Content frame
        self.report_type_content = ctk.CTkFrame(self.report_type_card, fg_color="transparent")
        self.report_type_content.pack(fill="x", padx=15, pady=(0, 8))
        self.report_types_expanded = True
        
        # Inside content frame: Search & Select All
        ctrl_frame = ctk.CTkFrame(self.report_type_content, fg_color="transparent")
        ctrl_frame.pack(fill="x", pady=(0, 8))
        
        lbl_search = ctk.CTkLabel(
            ctrl_frame, 
            text="Search Report Type: ", 
            font=FONT_LABEL_BOLD, 
            text_color=COLOR_TEXT
        )
        lbl_search.pack(side="left", padx=(0, 5))
        
        self.search_entry = ctk.CTkEntry(
            ctrl_frame, 
            width=250, 
            font=FONT_LABEL, 
            fg_color="#FFFFFF", 
            border_color=COLOR_BORDER, 
            text_color=COLOR_TEXT,
            placeholder_text="Enter report type code..."
        )
        self.search_entry.pack(side="left", padx=5)
        self.search_entry.bind("<KeyRelease>", self.filter_report_types_list)
        
        self.var_select_all_report_types = tk.BooleanVar(value=False)
        self.chk_select_all_report_types = ctk.CTkCheckBox(
            ctrl_frame, 
            text="Select All Report Types", 
            variable=self.var_select_all_report_types,
            font=FONT_LABEL_BOLD,
            text_color=COLOR_TEXT,
            fg_color=COLOR_PRIMARY,
            checkmark_color="#FFFFFF",
            border_color=COLOR_BORDER,
            hover_color="#D1D9E6",
            command=self.toggle_all_report_types
        )
        self.chk_select_all_report_types.pack(side="left", padx=25)
        
        # Dedicated Scroll Area for checkboxes list (height=220 as specified)
        self.report_list_frame = ctk.CTkScrollableFrame(
            self.report_type_content, 
            height=220, 
            fg_color="transparent"
        )
        self.report_list_frame.pack(fill="x", pady=(0, 8))
        self.report_list_frame.grid_columnconfigure(0, weight=1)
        
        self.report_type_checkboxes = {}
        self.report_type_vars = {}
        self.report_type_display_names = {}
        self.report_types_list = []
        self.report_type_filtering_enabled = True
        
        self.no_types_label = ctk.CTkLabel(
            self.report_list_frame, 
            text="No Report Types Available", 
            font=FONT_LABEL, 
            text_color=COLOR_MUTED
        )
        
        self.load_report_types()
        
        # 2. Search Parameters Bar (inside Scrollable Body)
        search_bar_card = ctk.CTkFrame(
            self.scroll_body, 
            fg_color=COLOR_CARD, 
            border_width=1, 
            border_color=COLOR_BORDER, 
            corner_radius=6
        )
        search_bar_card.pack(fill="x", pady=(0, 15), padx=2)
        
        lbl_p_search = ctk.CTkLabel(
            search_bar_card, 
            text="🔍 Search Parameters: ", 
            font=FONT_LABEL_BOLD, 
            text_color=COLOR_PRIMARY
        )
        lbl_p_search.pack(side="left", padx=15, pady=12)
        
        self.p_search_entry = ctk.CTkEntry(
            search_bar_card, 
            font=FONT_LABEL, 
            fg_color="#FFFFFF", 
            border_color=COLOR_BORDER, 
            text_color=COLOR_TEXT,
            placeholder_text="Type parameter name to filter..."
        )
        self.p_search_entry.pack(side="left", padx=5, pady=12, fill="x", expand=True)
        self.p_search_entry.bind("<KeyRelease>", self.filter_parameters_list)
        
        # =================================================================
        # PARAMETERS AND SECTIONS INITS
        # =================================================================
        self.parameter_checkbox_vars = {}
        self.checkbox_widgets = {}
        self.collapsible_sections = {}
        self._current_cols = None
        
        self.load_dynamic_parameters()
        
        # =================================================================
        # COMPILE BUTTON (at bottom of Scrollable Body)
        # =================================================================
        self.btn_gen = ctk.CTkButton(
            self.scroll_body,
            text="📊 Compile Styled Custom Excel Report",
            font=FONT_LABEL_BOLD,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_SECONDARY,
            height=36,
            corner_radius=6,
            command=self.trigger_custom_excel
        )
        self.btn_gen.pack(pady=20, padx=10)
        
        # Bind configure event to handle responsive resizing dynamically
        self.bind("<Configure>", self.on_window_resize)
        self.bind("<Map>", self.on_page_show)
        
        # Recursively bind mousewheel to the primary page scrollbar for non-list elements
        self.bind_mousewheel_to_widget(self.rt_header, self.scroll_body)
        self.bind_mousewheel_to_widget(self.search_entry, self.scroll_body)
        self.bind_mousewheel_to_widget(self.chk_select_all_report_types, self.scroll_body)
        self.bind_mousewheel_to_widget(search_bar_card, self.scroll_body)
        self.bind_mousewheel_to_widget(self.btn_gen, self.scroll_body)

    def toggle_report_types(self):
        count = len(self.report_types_list)
        if self.report_types_expanded:
            self.report_type_content.pack_forget()
            self.rt_arrow_label.configure(text="▶")
            self.rt_title_lbl.configure(text=f"Report Types ({count})")
            self.report_types_expanded = False
        else:
            self.report_type_content.pack(fill="x", padx=15, pady=(0, 8))
            self.rt_arrow_label.configure(text="▼")
            self.rt_title_lbl.configure(text=f"Report Types ({count})")
            self.report_types_expanded = True
        self.update_scroll_region()

    def load_fallback_parameters(self):
        try:
            import json
            with open("configs/parameters.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def load_dynamic_parameters(self):
        # 1. Fetch from database
        try:
            params_dict = get_all_logged_parameters()
            all_db_params = sorted(list(set(params_dict["physical"] + params_dict["chemical"])))
        except Exception as e:
            print(f"Error fetching parameters from DB: {e}")
            all_db_params = []
            
        # 2. Fallback parameters if database is currently empty
        if not all_db_params:
            fallback = self.load_fallback_parameters()
            all_db_params = sorted(list(set(
                fallback.get("physical_parameters", []) + 
                fallback.get("chemical_parameters", [])
            )))
            
        # Fixed Report Details keys (Metadata & Laboratory Information)
        REPORT_DETAILS_FIELDS = [
            "file_name", "file_size", "num_pages", "extraction_mode",
            "sample_id", "report_no", "received_date", "received_time",
            "collection_date", "collection_time", "chem_lab_temp", "bio_lab_temp",
            "test_package_code"
        ]
        
        # Categorize everything dynamically using determine_category
        groups = {
            "Report Details": [],
            "Physical Parameters": [],
            "Chemical Parameters": [],
            "Microbiological Parameters": []
        }
        
        for key in REPORT_DETAILS_FIELDS:
            groups["Report Details"].append(key)
            
        for key in all_db_params:
            if key in REPORT_DETAILS_FIELDS:
                continue
            cat = determine_category(key)
            if cat in groups:
                groups[cat].append(key)
            else:
                groups["Chemical Parameters"].append(key)
                
        # Initialize sections in UI
        categories_info = [
            ("Report Details", "📋"),
            ("Physical Parameters", "💧"),
            ("Chemical Parameters", "🧪"),
            ("Microbiological Parameters", "🧫")
        ]
        
        for idx, (title, icon) in enumerate(categories_info):
            keys = groups.get(title, [])
            section = CollapsibleSection(self.scroll_body, title, icon, keys, self)
            section.pack(fill="x", pady=6, padx=2)
            self.collapsible_sections[title] = section
            
        # Force initial layout grid
        self.update_scroll_region()

    def on_window_resize(self, event):
        if event.widget != self:
            return
        width = event.width
        if width < 100:
            return
            
        # Determine number of columns responsive grid adapts to
        if width < 700:
            cols = 2
        elif width < 1100:
            cols = 3
        else:
            cols = 4
            
        # Update column count of all collapsible sections if changed
        if getattr(self, "_current_cols", None) != cols:
            self._current_cols = cols
            for section in self.collapsible_sections.values():
                section.regrid_checkboxes(cols)
        
        # Always update scroll region on resize to prevent rendering/clipping bugs
        self.update_scroll_region()

    def on_page_show(self, event=None):
        if event and event.widget != self:
            return
        # Reset current columns to force a full regrid on next display
        self._current_cols = None
        # Schedule a forced regrid and scroll region update after a short delay
        # to ensure the page has been fully mapped and sized.
        self.after(100, self.force_layout_refresh)
        
    def force_layout_refresh(self):
        width = self.winfo_width()
        if width < 100:
            width = 1100  # Fallback to a sensible width if not yet fully mapped
            
        if width < 700:
            cols = 2
        elif width < 1100:
            cols = 3
        else:
            cols = 4
            
        self._current_cols = cols
        for section in self.collapsible_sections.values():
            section.regrid_checkboxes(cols)
        
        self.filter_report_types_list()
        self.update_scroll_region()

    def get_active_parameters(self):
        selected_types = [code for code, var in self.report_type_vars.items() if var.get()]
        if not selected_types:
            return None # All parameters are active
            
        try:
            from src.database.database_manager import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor()
            
            placeholders = ",".join("?" for _ in selected_types)
            query = f"""
                SELECT DISTINCT ep.parameter_name
                FROM extracted_parameters ep
                JOIN report_metadata rm ON ep.processing_id = rm.processing_id
                WHERE UPPER(rm.test_package_code) IN ({placeholders})
                  AND ep.value IS NOT NULL
                  AND ep.value != ''
                  AND LOWER(ep.value) != 'n/a'
                  AND LOWER(ep.value) != 'nil'
            """
            cursor.execute(query, tuple(t.upper() for t in selected_types))
            rows = cursor.fetchall()
            
            active = {row[0].strip().lower() for row in rows}
            
            # If database has data but not for this specific type, check if database is empty of parameters at all
            if len(active) == 0:
                cursor.execute("SELECT COUNT(*) FROM extracted_parameters")
                total_params = cursor.fetchone()[0]
                if total_params == 0:
                    conn.close()
                    return None
                    
            conn.close()
            
            # Special metadata fields under "Report Details" that should always be visible
            if "Report Details" in self.collapsible_sections:
                for field in self.collapsible_sections["Report Details"].keys:
                    active.add(field.strip().lower())
                    
            return active
        except Exception as e:
            print(f"Error querying active parameters: {e}")
            return None

    def refresh_parameters_visibility(self):
        query = self.p_search_entry.get().strip().lower()
        active_params = self.get_active_parameters()
        
        for title, section_obj in self.collapsible_sections.items():
            # Hide all checkboxes first
            for key, chk in section_obj.checkboxes:
                chk.grid_forget()
                
            visible_count = 0
            cols = getattr(self, "_current_cols", None) or 3
            
            # Grid visible/matching checkboxes
            for key, chk in section_obj.checkboxes:
                display_name = get_pretty_header(key).lower()
                
                # Check active status under selected report types
                is_active = (active_params is None) or (key.strip().lower() in active_params)
                
                if not is_active:
                    # Uncheck hidden parameters
                    if key in self.parameter_checkbox_vars:
                        self.parameter_checkbox_vars[key].set(False)
                        
                # Check search query match
                matches_query = not query or query in key.lower() or query in display_name
                
                if is_active and matches_query:
                    r = visible_count // cols
                    c = visible_count % cols
                    chk.grid(row=r, column=c, sticky="w", padx=12, pady=6)
                    visible_count += 1
            
            # Configure grid columns
            for i in range(4):
                if i < cols:
                    section_obj.content_frame.grid_columnconfigure(i, weight=1)
                else:
                    section_obj.content_frame.grid_columnconfigure(i, weight=0)
                    
            # Update title count label
            section_obj.update_count_label(visible_count)
            
            # Auto-hide empty categories
            if visible_count == 0:
                section_obj.pack_forget()
            else:
                section_obj.pack(fill="x", pady=6, padx=2)
                
        self.update_scroll_region()

    def filter_parameters_list(self, event=None):
        self.refresh_parameters_visibility()

    def update_scroll_region(self):
        self.update_idletasks()
        try:
            self.scroll_body._parent_canvas.configure(
                scrollregion=self.scroll_body._parent_canvas.bbox("all")
            )
        except Exception:
            pass

    def load_report_types(self):
        from src.export.report_type_manager import (
            get_available_report_types, 
            get_report_type_display_name,
            get_report_type_count
        )
        
        try:
            self.report_types_list = get_available_report_types()
            
            if not self.report_types_list:
                self.no_types_label.grid(row=0, column=0, sticky="w", padx=15, pady=5)
                self.search_entry.configure(state="disabled")
                self.chk_select_all_report_types.configure(state="disabled")
                return
                
            self.report_list_frame.grid_columnconfigure(0, weight=1)
            
            for code in self.report_types_list:
                var = tk.BooleanVar(value=False)
                self.report_type_vars[code] = var
                
                display_name = get_report_type_display_name(code)
                count = get_report_type_count(code)
                
                max_len = 70
                display_text = display_name
                if len(display_name) > max_len:
                    display_text = display_name[:max_len-3].strip() + "..."
                full_text = f"{display_text} ({count})" if count > 0 else display_text
                
                self.report_type_display_names[code] = display_name
                
                chk = ctk.CTkCheckBox(
                    self.report_list_frame,
                    text=full_text,
                    variable=var,
                    font=FONT_LABEL_BOLD,
                    text_color=COLOR_TEXT,
                    fg_color=COLOR_PRIMARY,
                    checkmark_color="#FFFFFF",
                    border_color=COLOR_BORDER,
                    hover_color="#D1D9E6",
                    command=self.update_select_all_report_types_state
                )
                
                self.report_type_checkboxes[code] = chk
                self.bind_mousewheel_to_widget(chk, self.report_list_frame)
                
            self.filter_report_types_list()
            
        except ValueError as ve:
            self.report_type_filtering_enabled = False
            self.search_entry.configure(state="disabled")
            self.chk_select_all_report_types.configure(state="disabled")
            
            self.no_types_label.configure(
                text=f"⚠️ Notice: {ve}",
                text_color=COLOR_WARNING
            )
            self.no_types_label.grid(row=0, column=0, sticky="w", padx=15, pady=5)
            
            log_application_message(f"Report type filtering warning: {ve}", level="WARNING")
            if hasattr(self.controller, 'append_live_log'):
                self.controller.append_live_log(f"Warning: {ve}")
                
        except Exception as e:
            self.report_type_filtering_enabled = False
            self.search_entry.configure(state="disabled")
            self.chk_select_all_report_types.configure(state="disabled")
            
            self.no_types_label.configure(
                text=f"❌ Error: {e}",
                text_color=COLOR_FAILURE
            )
            self.no_types_label.grid(row=0, column=0, sticky="w", padx=15, pady=5)
            
            log_application_message(f"Error loading report types in UI: {e}", level="ERROR")

    def filter_report_types_list(self, event=None):
        if not self.report_type_filtering_enabled:
            return
            
        query = self.search_entry.get().strip().lower()
        
        for chk in self.report_type_checkboxes.values():
            chk.grid_forget()
            
        visible_count = 0
        
        for code in self.report_types_list:
            chk = self.report_type_checkboxes.get(code)
            if not chk:
                continue
            display_name = self.report_type_display_names.get(code, code).lower()
            if not query or query in code.lower() or query in display_name:
                chk.grid(row=visible_count, column=0, sticky="w", padx=15, pady=6)
                visible_count += 1
                
        if visible_count == 0:
            self.no_types_label.grid(row=0, column=0, sticky="w", padx=15, pady=5)
        else:
            self.no_types_label.grid_forget()
            
        self.update_idletasks()
        try:
            self.report_list_frame._parent_canvas.configure(
                scrollregion=self.report_list_frame._parent_canvas.bbox("all")
            )
        except Exception:
            pass

    def toggle_all_report_types(self):
        val = self.var_select_all_report_types.get()
        query = self.search_entry.get().strip().lower()
        
        for code, chk in self.report_type_checkboxes.items():
            display_name = self.report_type_display_names.get(code, code).lower()
            if not query or query in code.lower() or query in display_name:
                self.report_type_vars[code].set(val)
                
        self.refresh_parameters_visibility()

    def update_select_all_report_types_state(self):
        if not self.report_type_vars:
            self.var_select_all_report_types.set(False)
            return
            
        query = self.search_entry.get().strip().lower()
        visible_vars = []
        for code, chk in self.report_type_checkboxes.items():
            display_name = self.report_type_display_names.get(code, code).lower()
            if not query or query in code.lower() or query in display_name:
                visible_vars.append(self.report_type_vars[code])
                
        if not visible_vars:
            self.var_select_all_report_types.set(False)
            self.refresh_parameters_visibility()
            return
            
        all_checked = all(var.get() for var in visible_vars)
        self.var_select_all_report_types.set(all_checked)
        self.refresh_parameters_visibility()

    def trigger_custom_excel(self):
        selected = [param for param, var in self.parameter_checkbox_vars.items() if var.get()]
        if not selected:
            messagebox.showwarning("Warning", "Please select at least one parameter column to include in the report!")
            return
            
        selected_report_types = []
        if self.report_type_filtering_enabled:
            selected_report_types = [
                code for code, var in self.report_type_vars.items() if var.get()
            ]
            
        custom_reports_dir = "reports/custom_reports"
        try:
            from src.config.config_manager import ConfigManager
            config_manager = ConfigManager()
            custom_reports_dir = config_manager.get_val("paths", "custom_reports_dir", "reports/custom_reports")
        except Exception:
            pass
        custom_reports_dir = os.path.abspath(custom_reports_dir)
        os.makedirs(custom_reports_dir, exist_ok=True)
        
        output_file = filedialog.asksaveasfilename(
            initialdir=custom_reports_dir,
            initialfile="custom_water_report.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel Workbooks", "*.xlsx")]
        )
        
        if not output_file:
            return
            
        success = generate_custom_excel(
            selected, 
            output_file, 
            selected_report_types=selected_report_types
        )
        if success:
            messagebox.showinfo("Report Generated", f"Successfully generated styled custom Excel report at:\n{output_file}")
            rt_desc = f" [{len(selected_report_types)} report types selected]" if selected_report_types else " [All report types included]"
            log_application_message(f"Custom report generated with {len(selected)} columns{rt_desc} -> {output_file}")
            self.controller.append_live_log(f"Custom report generated with {len(selected)} columns{rt_desc} -> {os.path.basename(output_file)}")
        else:
            messagebox.showerror("Error", "Failed to generate report. Make sure processed_data/json/ consolidated report files exist.")

    def bind_mousewheel_to_widget(self, widget, scroll_frame=None):
        if scroll_frame is None:
            scroll_frame = self.report_list_frame
        try:
            canvas = scroll_frame._parent_canvas
            widget.bind("<MouseWheel>", lambda event: canvas.yview_scroll(-1 * (event.delta // 120), "units"), add="+")
        except Exception:
            pass
        for child in widget.winfo_children():
            self.bind_mousewheel_to_widget(child, scroll_frame)
