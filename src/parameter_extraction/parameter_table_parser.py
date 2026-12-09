# parameter_table_parser.py
import re
import gc


# =========================================================
# CLEAN TEXT
# =========================================================

def clean_text(text):

    if text is None:

        return ""

    text = str(text).strip()

    # Replace colon/semicolon between digits with dot to correct OCR misrecognitions like "49:4" to "49.4"
    text = re.sub(r'(\d+)\s*[:;]\s*(\d+)', r'\1.\2', text)

    text = re.sub(

        r"\s+",

        " ",

        text
    )

    return text


# =========================================================
# GET CENTER Y
# =========================================================

def get_center_y(bbox):

    y_values = [

        point[1]

        for point in bbox
    ]

    return sum(y_values) / len(y_values)


# =========================================================
# GET LEFT X
# =========================================================

def get_left_x(bbox):

    x_values = [

        point[0]

        for point in bbox
    ]

    return min(x_values)


# =========================================================
# IS NUMERIC VALUE
# =========================================================

def is_numeric_value(text):

    if not text:

        return False

    text = str(text).strip()

    text = text.replace(",", "")

    # Strip trailing dot if present
    if text.endswith("."):
        text = text[:-1].strip()

    try:

        float(text)

        return True

    except Exception:

        return False


# =========================================================
# IS UNIT
# =========================================================

def is_unit(text):

    if not text:

        return False

    text = text.lower().strip()

    known_units = {

        "mg/l",

        "ppm",

        "ntu",

        "ph",

        "ms/cm",

        "µs/cm",

        "us/cm",

        "hazen",

        "mg",

        "cfu/ml"
    }

    if text in known_units:

        return True

    # -----------------------------------------------------
    # UNIT PATTERN
    # -----------------------------------------------------

    if "/" in text:

        return True

    return False


# =========================================================
# GROUP OCR ROWS
# =========================================================

def group_rows(

    ocr_data,

    tolerance=20
):

    if not ocr_data:
        return []

    # Helper to calculate center coordinates
    def get_center(bbox):
        x_vals = [pt[0] for pt in bbox]
        y_vals = [pt[1] for pt in bbox]
        return sum(x_vals)/len(x_vals), sum(y_vals)/len(y_vals)

    # 1. Dynamically estimate the table skew/slope (generic heuristic)
    centers = []
    for item in ocr_data:
        cx, cy = get_center(item["bbox"])
        centers.append((cx, cy))
        
    slopes = []
    max_y_dist = 15
    min_x_dist = 150
    
    for i in range(len(centers)):
        x1, y1 = centers[i]
        for j in range(i + 1, len(centers)):
            x2, y2 = centers[j]
            dy = abs(y2 - y1)
            dx = abs(x2 - x1)
            # If they are vertically aligned within tolerance but horizontally separated
            if dy < max_y_dist and dx > min_x_dist:
                if x1 < x2:
                    slope = (y2 - y1) / (x2 - x1)
                else:
                    slope = (y1 - y2) / (x1 - x2)
                slopes.append(slope)
                
    slope = 0.0
    if slopes:
        slopes.sort()
        slope = slopes[len(slopes)//2]

    # 2. Correct Y-centers by the estimated slope
    items_with_y = []
    for item in ocr_data:
        cx, cy = get_center(item["bbox"])
        cy_corr = cy - slope * cx
        items_with_y.append((item, cy_corr))

    # 3. Sort items by corrected Y
    items_with_y.sort(key=lambda x: x[1])

    rows = []

    current_row = []

    current_y = None

    for item, cy_corr in items_with_y:

        if current_y is None:

            current_row.append(item)

            current_y = cy_corr

            continue

        if abs(cy_corr - current_y) <= tolerance:

            current_row.append(item)

        else:

            rows.append(sort_row(current_row))

            current_row = [item]

            current_y = cy_corr

    if current_row:

        rows.append(sort_row(current_row))

    return rows


# =========================================================
# SORT ROW
# =========================================================

def sort_row(row):

    return sorted(

        row,

        key=lambda x:
            get_left_x(
                x["bbox"]
            )
    )


# =========================================================
# MERGE BROKEN PARAMETER TOKENS
# =========================================================

def merge_parameter_tokens(tokens):

    if len(tokens) <= 1:

        return tokens

    # Intercept qualitative parameters
    joined = " ".join(tokens)
    joined_lower = joined.lower().strip()
    
    prefixes = [
        "apparent colour", "apparent color", "apparent colur", "apparent colr",
        "apparent oolour", "appearance", "appearnce", "odour", "odor",
        "odur", "lodour", "ldour"
    ]
    
    matched_pref = None
    for pref in prefixes:
        if joined_lower.startswith(pref + " ") or joined_lower == pref:
            matched_pref = pref
            break
            
    if matched_pref:

        param_name = joined[:len(matched_pref)].strip()

        remaining = joined[len(matched_pref):].strip()

        remaining_tokens = [
            t.strip()
            for t in remaining.split()
            if t.strip()
        ]

        # -----------------------------------------
        # QUALITATIVE PARAMETERS
        # -----------------------------------------

        if matched_pref in [
            "apparent colour",
            "apparent color",
            "odour",
            "odor",
            "odur",
            "lodour",
            "ldour"
        ]:

            # DIGITAL PDF FORMAT
            # Example:
            # Light yellow Rating
            # Stale smell Rating

            if (
                len(remaining_tokens) == 3
                and remaining_tokens[-1].lower() == "rating"
            ):

                qualitative_value = (
                    remaining_tokens[0]
                    + " "
                    + remaining_tokens[1]
                )

                return [
                    param_name,
                    qualitative_value,
                    "Rating"
                ]

            # SCANNED PDF FORMAT
            # Example:
            # Colourless Rating Colourless --
            # Odourless Rating Agreeable Agreeable

            return [param_name] + remaining_tokens

        if (
            len(remaining_tokens) == 1
            and remaining_tokens[0].lower() == "rating"
        ):
            return [param_name, "", "Rating"]

        return [param_name] + remaining_tokens

    # Find the first token that matches a valid value, a unit, or a possible unit
    value_or_unit_idx = -1
    for i, tok in enumerate(tokens):
        if i == 0:
            continue
        if is_valid_value(tok) or is_unit(tok) or is_possible_unit(tok):
            value_or_unit_idx = i
            break

    if value_or_unit_idx > 0:
        # Merge all tokens before the value/unit into a single parameter name
        param_name = " ".join(tokens[:value_or_unit_idx])
        remaining = tokens[value_or_unit_idx:]
        return [param_name] + remaining

    # Fallback to the original contiguous non-numeric merge logic
    merged = []

    skip_next = False

    for i in range(len(tokens)):

        if skip_next:

            skip_next = False

            continue

        current = tokens[i]

        # -------------------------------------------------
        # LAST TOKEN
        # -------------------------------------------------

        if i == len(tokens) - 1:

            merged.append(current)

            continue

        next_token = tokens[i + 1]

        # -------------------------------------------------
        # MERGE NON NUMERIC TOKENS
        # -------------------------------------------------

        if (

            not is_numeric_value(current)

            and not is_numeric_value(next_token)

            and not is_unit(next_token)
        ):

            merged.append(

                current + " " + next_token
            )

            skip_next = True

        else:

            merged.append(current)

    return merged


# =========================================================
# IS VALID VALUE
# =========================================================

def is_valid_value(text):

    if not text:

        return False

    text = str(text).strip().lower()

    if text.endswith("."):
        text = text[:-1].strip()

    special_values = {
        "bdl",
        "nil",
        "nd",
        "absent",
        "present",
        "colourless",
        "odourless",
        "agreeable",
        "unobjectionable",
        "clear",
        "turbid",
        "pleasant",
        "neutral",
        "no growth",
        "no_growth",
        "growth",
        "not detected",
        "not_detected",
        "detected",
        "undetected",
        "negative",
        "positive",
        "compliant",
        "compliant (endotoxin negative)",
        "endotoxin negative",
        "satisfactory",
        "none",
        "in",
        "i!n",
        "1n",
        "ln",
        "ni",
        "ni1",
        "nl1",
        "n1l",
        "1!n",
        "nil."
    }

    if text in special_values:

        return True

    if text.startswith("<") or text.startswith(">"):

        return True

    # Check for confidence interval format like 70(23,168) or 70 (23,168)
    if re.match(r'^\d+\s*\([\d\s,;\-\+]+\)$', text):
        return True

    return is_numeric_value(text)


# =========================================================
# IS POSSIBLE UNIT
# =========================================================

def is_possible_unit(text):

    if not text:

        return False

    text_lower = text.lower().strip()

    if len(text_lower) > 12:

        return False

    unit_keywords = [

        "mg/l",

        "ppm",

        "ntu",

        "ph",

        "µs",

        "us/cm",

        "siemens",

        "hazen",

        "rating",

        "cfu",

        "ml"
    ]

    for keyword in unit_keywords:

        if keyword in text_lower:

            return True

    return False


# =========================================================
# EXTRACT TABLE ROW
# =========================================================
def extract_table_row(row):

    if not row:
        return None

    # ============================================
    # EXTRACT TEXTS
    # ============================================

    texts = []

    for item in row:

        text = item.get("text", "")

        if text:
            text = str(text).strip()

            # ------------------------------------
            # REMOVE OCR GARBAGE
            # ------------------------------------

            text = text.replace("|", "")
            text = text.replace("[", "")
            text = text.replace("]", "")

            # Replace colon/semicolon between digits with dot to correct OCR misrecognitions like "49:4" to "49.4"
            text = re.sub(r'(\d+)\s*[:;]\s*(\d+)', r'\1.\2', text)

            # Strip leading/trailing colons, semicolons, equals signs, hyphens, and whitespace
            text = re.sub(r'^[:;=\-\s]+', '', text)
            text = re.sub(r'[:;=\-\s]+$', '', text)

            text = " ".join(text.split())

            if text:
                texts.append(text)

    # ============================================
    # REMOVE SERIAL NUMBER
    # ============================================
    if texts:
        first_token = texts[0].strip()
        is_serial = False
        if first_token.isdigit():
            is_serial = True
        elif re.match(r'^\d+[\.\)\-]?$', first_token):
            is_serial = True
        elif first_token.lower() in ["sl no", "s.no", "sl.no", "s no", "sl. no.", "sl. no"]:
            is_serial = True
            
        if is_serial:
            texts = texts[1:]

    # ============================================
    # TOKEN MERGING
    # ============================================

    texts = merge_parameter_tokens(texts)
    if "colour" in " ".join(texts).lower() or "odour" in " ".join(texts).lower():
        print("\nDEBUG COLOUR/ODOUR ROW")
        print(texts)

    # ============================================
    # MINIMUM COLUMNS
    # ============================================

    if len(texts) < 2:
        return None

    # ============================================
    # BUILD STRUCTURED OBJECT
    # ============================================

    parameter = texts[0]

    value = texts[1] if len(texts) > 1 else ""
    if value.endswith("."):
        value = value[:-1].strip()

    # Normalize common OCR typos for Nil
    val_lower = value.lower().strip()
    if val_lower in ["nil", "nil.", "in", "i!n", "1n", "ln", "ni", "ni1", "nl1", "n1l", "1!n"]:
        value = "Nil"

    unit = texts[2] if len(texts) > 2 else ""

    acceptable = texts[3] if len(texts) > 3 else ""

    permissible = texts[4] if len(texts) > 4 else ""

    return {

        "parameter": parameter,

        "value": value,

        "unit": unit,

        "acceptable_limit": acceptable,

        "permissible_limit": permissible,

        "confidence": 1.0
    }
