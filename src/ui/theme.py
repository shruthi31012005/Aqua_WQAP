import json
import os

def _load_ui_config():
    # Search in default location or relative path
    paths = [
        os.path.join("configs", "ui_config.json"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs", "ui_config.json")
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
    return {}

_config = _load_ui_config()
_colors = _config.get("colors", {})
_typo = _config.get("typography", {})

# =================================================================
# LABORATORY DESIGN SYSTEM CONSTANTS (DYNAMICALLY SOFTCODED)
# =================================================================
COLOR_BG = _colors.get("bg", "#F8FAFC")         # Window Background
COLOR_HEADER = _colors.get("header", "#FFFFFF")     # Header Background
COLOR_SIDEBAR = _colors.get("sidebar", "#F1F5F9")    # Sidebar Background
COLOR_CARD = _colors.get("card", "#FFFFFF")       # Cards/Containers
COLOR_BORDER = _colors.get("border", "#E2E8F0")     # Fine Borders
COLOR_TEXT = _colors.get("text", "#0F172A")       # Main Text
COLOR_MUTED = _colors.get("muted", "#64748B")      # Muted Text/Sub-headers
COLOR_PRIMARY = _colors.get("primary", "#0F172A")    # Primary Deep Navy
COLOR_SECONDARY = _colors.get("secondary", "#2563EB")  # Azure Blue Accent
COLOR_SUCCESS = _colors.get("success", "#10B981")    # Emerald Success Status
COLOR_WARNING = _colors.get("warning", "#F59E0B")    # Amber Warning Status
COLOR_FAILURE = _colors.get("failure", "#EF4444")    # Red Failure Status

# Typography Scale
_font_family = _typo.get("font_family", "Segoe UI")
FONT_TITLE = (_font_family, _typo.get("title_size", 16), "bold")
FONT_SUBTITLE = (_font_family, _typo.get("subtitle_size", 13), "bold")
FONT_LABEL_BOLD = (_font_family, _typo.get("label_size", 11), "bold")
FONT_LABEL = (_font_family, _typo.get("label_size", 11))
FONT_CAPTION = (_font_family, _typo.get("caption_size", 10))
FONT_CAPTION_BOLD = (_font_family, _typo.get("caption_size", 10), "bold")
FONT_MONO = (_typo.get("mono_family", "Consolas"), _typo.get("mono_size", 11))


