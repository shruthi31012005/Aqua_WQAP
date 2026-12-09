# src/ui/brand_logo.py
import tkinter as tk
import customtkinter as ctk
from src.ui.theme import COLOR_PRIMARY, COLOR_SECONDARY, COLOR_SIDEBAR, COLOR_TEXT, COLOR_MUTED

class AquaWQAPLogo(ctk.CTkCanvas):
    """
    A premium vector canvas-based AquaWQAP logo.
    Renders three layered document sheets and the geometric letter 'A'
    with negative space, matching the enterprise branding specifications.
    """
    def __init__(self, parent, size=50, bg_color=None, fg_color=None, **kwargs):
        self.size = size
        self.fg_color = fg_color or COLOR_PRIMARY
        self.bg_color = bg_color or COLOR_SIDEBAR
        
        # Initialize standard Tkinter Canvas
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=self.bg_color,
            highlightthickness=0,
            **kwargs
        )
        
        self.draw_logo()

    def draw_logo(self):
        self.delete("all")
        s = self.size
        fg = self.fg_color
        
        # Scale factor relative to a base of 60 pixels
        f = s / 60.0
        
        # 1. Layer 1: Back document sheet (top-left offset)
        # Shifted up and left: x-offset=4, y-offset=4
        back_points = [
            (8 * f, 4 * f),    # Top-left
            (32 * f, 4 * f),   # Top-right
            (32 * f, 40 * f),  # Bottom-right
            (8 * f, 40 * f)    # Bottom-left
        ]
        self.create_polygon(
            back_points,
            fill="",
            outline=fg,
            width=2 * f,
            smooth=False
        )
        
        # 2. Layer 2: Middle document sheet (middle-right offset)
        # Shifted mid: x-offset=14, y-offset=10
        mid_points = [
            (16 * f, 10 * f),   # Top-left
            (40 * f, 10 * f),   # Top-right
            (40 * f, 46 * f),   # Bottom-right
            (16 * f, 46 * f)    # Bottom-left
        ]
        self.create_polygon(
            mid_points,
            fill="",
            outline=fg,
            width=2 * f,
            smooth=False
        )
        
        # 3. Layer 3: Front document sheet (foreground vertical)
        # Shifted front: x-offset=24, y-offset=16
        front_points = [
            (24 * f, 16 * f),   # Top-left
            (48 * f, 16 * f),   # Top-right
            (48 * f, 54 * f),   # Bottom-right
            (24 * f, 54 * f)    # Bottom-left
        ]
        # Solid front page background matching sidebar to overlay previous lines
        self.create_polygon(
            front_points,
            fill=self.bg_color,
            outline=fg,
            width=2.5 * f,
            smooth=False
        )
        
        # 4. Geometric Letter 'A' (Drawn inside the front sheet with negative space)
        # Center of front page is around x = 36 * f, y = 35 * f
        # Left leg of A
        left_leg = [
            (28 * f, 48 * f),
            (33 * f, 24 * f),
            (36 * f, 24 * f),
            (32 * f, 48 * f)
        ]
        self.create_polygon(left_leg, fill=fg, outline=fg, width=0.5 * f)
        
        # Right leg of A
        right_leg = [
            (35 * f, 24 * f),
            (38 * f, 24 * f),
            (44 * f, 48 * f),
            (40 * f, 48 * f)
        ]
        self.create_polygon(right_leg, fill=fg, outline=fg, width=0.5 * f)
        
        # Horizontal crossbar of A
        crossbar = [
            (31 * f, 38 * f),
            (40 * f, 38 * f),
            (39 * f, 41 * f),
            (32 * f, 41 * f)
        ]
        self.create_polygon(crossbar, fill=fg, outline=fg, width=0.5 * f)

        # 5. Stylized report details (Horizontal lines representing text parameters)
        self.create_line(42 * f, 22 * f, 45 * f, 22 * f, fill=fg, width=1.5 * f)
        self.create_line(42 * f, 26 * f, 45 * f, 26 * f, fill=fg, width=1.5 * f)
        
        # Tiny compliance indicators (small circles at bottom right of front sheet)
        self.create_oval(41 * f, 46 * f, 44 * f, 49 * f, fill=fg, outline=fg)

class BrandHeader(ctk.CTkFrame):
    """
    A beautiful brand header widget containing the canvas logo,
    the AquaWQAP title, and tagline for top-level corporate presentation.
    """
    def __init__(self, parent, bg_color=None, **kwargs):
        self.bg_color = bg_color or COLOR_SIDEBAR
        super().__init__(parent, fg_color=self.bg_color, **kwargs)
        
        # Logo Image Loading (Loads custom uploaded PNG directly with transparency)
        import os
        from PIL import Image
        
        logo_png_path = os.path.join("configs", "aquawqap_logo.png")
        loaded_image = False
        
        if os.path.exists(logo_png_path):
            try:
                pil_img = Image.open(logo_png_path)
                self.logo_image = ctk.CTkImage(
                    light_image=pil_img,
                    dark_image=pil_img,
                    size=(46, 46)
                )
                self.logo_lbl = ctk.CTkLabel(self, image=self.logo_image, text="")
                self.logo_lbl.pack(side="left", padx=(15, 10), pady=10)
                loaded_image = True
            except Exception as e:
                print(f"[DEBUG LOGO] Failed to load brand PNG image: {e}")
                
        if not loaded_image:
            # Fallback to vector canvas logo if PNG is missing or fails to load
            self.logo = AquaWQAPLogo(self, size=46, bg_color=self.bg_color, fg_color=COLOR_PRIMARY)
            self.logo.pack(side="left", padx=(15, 10), pady=10)
        
        # Text Branding Frame
        text_frame = ctk.CTkFrame(self, fg_color="transparent")
        text_frame.pack(side="left", fill="y", pady=10)
        
        title_lbl = ctk.CTkLabel(
            text_frame,
            text="AquaWQAP",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color=COLOR_PRIMARY,
            anchor="w"
        )
        title_lbl.pack(fill="x", anchor="w")
        
        tagline_lbl = ctk.CTkLabel(
            text_frame,
            text="Smarter Water Analytics",
            font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"),
            text_color=COLOR_SECONDARY,
            anchor="w"
        )
        tagline_lbl.pack(fill="x", anchor="w", pady=(0, 2))
