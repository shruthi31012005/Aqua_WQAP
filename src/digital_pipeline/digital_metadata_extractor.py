# digital_metadata_extractor.py
import re
import os
import fitz
from datetime import datetime

# =========================================================
# CLEAN TEXT
# =========================================================

def clean_text(text):

    if text is None:

        return ""

    text = str(text)

    text = text.replace("\n", " ")

    text = " ".join(text.split())

    return text.strip()


# =========================================================
# NORMALIZE DATE
# =========================================================

def normalize_date(date_text):

    if not date_text:

        return ""

    date_text = clean_text(date_text)

    formats = [

        "%d-%m-%Y",

        "%d/%m/%Y",

        "%Y-%m-%d",

        "%d.%m.%Y",

        "%d %m %Y"
    ]

    for fmt in formats:

        try:

            parsed = datetime.strptime(
                date_text,
                fmt
            )

            return parsed.strftime(
                "%d-%m-%Y"
            )

        except Exception:

            continue

    return date_text


# =========================================================
# NORMALIZE TIME
# =========================================================

def normalize_time(time_text):

    if not time_text:

        return ""

    time_text = clean_text(time_text)

    # Strip trailing/leading punctuation and whitespace
    time_text = time_text.strip(".,:; ")

    # -----------------------------------------------------
    # OCR FIXES
    # -----------------------------------------------------

    time_text = time_text.replace(".", ":")

    time_text = time_text.upper()

    # -----------------------------------------------------
    # FORMATS
    # -----------------------------------------------------

    formats = [

        "%H:%M",

        "%I:%M %p",

        "%I:%M%p",

        "%H:%M:%S"
    ]

    for fmt in formats:

        try:

            parsed = datetime.strptime(
                time_text,
                fmt
            )

            converted = parsed.strftime("%I:%M %p")
            print(f"DEBUG: Time Conversion: {time_text} -> {converted}")
            return converted

        except Exception:

            continue

    print(f"DEBUG: Unable to parse received time: {time_text}")
    return time_text


# =========================================================
# SEARCH PATTERNS
# =========================================================

def search_patterns(text, patterns):

    for pattern in patterns:

        match = re.search(

            pattern,

            text,

            re.IGNORECASE
        )

        if match:

            return clean_text(

                match.group(1)
            )

    return ""


# =========================================================
# PARSE BOTTLE TEMPERATURES TO DICTIONARY
# =========================================================

def parse_bottle_temperatures_to_dict(temp_string):
    """
    Parse bottle temperature string into a dictionary format.
    Input: "B1:32.9, B2:32.9, B3:33.0" or "B1 32.9°C, B2 32.9°C"
    Output: {"B1": "32.9", "B2": "32.9", "B3": "33.0"}
    """
    if not temp_string:
        return {}
    
    result = {}
    temp_string = str(temp_string).strip()
    
    # Split by comma or semicolon
    parts = re.split(r'[,;]', temp_string)
    
    for part in parts:
        part = part.strip()
        if not part:
            continue
            
        # Match B<digit> label with temperature value
        # Pattern: B1:32.9 or B1 32.9°C or B1: 32.9
        match = re.match(r'^(B\d+)[:\-]?\s*([0-9.]+)(?:°C|°|C)?', part, re.IGNORECASE)
        if match:
            bottle_label = match.group(1).upper()
            temp_value = match.group(2).strip()
            result[bottle_label] = temp_value
            print(f"DEBUG: Bottle Temperature Extracted: {bottle_label}={temp_value}")
    
    return result


# =========================================================
# EXTRACT TIME CONTEXT
# =========================================================

def _extract_time_context_impl(raw_text, mode="received"):
    """
    Extract time value independently for received or collection mode.
    mode="received": Extract only from "Received date" section
    mode="collection": Extract only from "Sample collection date" section
    """
    if not raw_text:
        return ""
    
    lines = raw_text.split('\n')
    extracted_time = ""
    
    # Step 1: Find the relevant section header
    section_patterns = {
        "received": [
            r"received\s*date",
            r"receipt",
            r"rcvd\s*date",
            r"rcv\s*dt",
            r"rcvd\s*dt",
            r"date\s*of\s*receipt",
            r"\breceived\b"
        ],
        "collection": [
            r"sample\s*collection\s*date",
            r"collection\s*date",
            r"collected\s*date",
            r"coll\s*date",
            r"date\s*of\s*collection",
            r"collected"
        ]
    }
    
    target_patterns = section_patterns.get(mode, [])
    
    for i, line in enumerate(lines):
        line_lower = line.lower()
        
        # Check if this line matches the section header and capture the match span
        section_match = None
        for pattern in target_patterns:
            match = re.search(pattern, line_lower)
            if match:
                section_match = match
                break
        
        if section_match:
            search_source = line[section_match.end():]
            # Extract time from the section-specific segment first
            time_match = re.search(r"\b(?:time|tm)\s*[:\-]?\s*([0-9:.\s]+(?:AM|PM|am|pm)?|[0-9]{2}:[0-9]{2}(?::[0-9]{2})?)", search_source, re.IGNORECASE)
            if time_match:
                extracted_time = time_match.group(1).strip()
                if re.search(r"\d", extracted_time):
                    print(f"DEBUG: {mode.title()} Time Raw: {extracted_time}")
                    return extracted_time
            
            # Try simple time pattern in same line
            time_pat = re.search(r"\b(\d{1,2}[:.]\d{2}(?:[:.]\d{2})?\s*(?:AM|PM|am|pm)?)\b", line, re.IGNORECASE)
            if time_pat:
                extracted_time = time_pat.group(1)
                print(f"DEBUG: {mode.title()} Time Raw: {extracted_time}")
                return extracted_time
            
            # Check next line if time not found in current line
            if i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                next_line_lower = next_line.lower()
                
                # Ensure next line is not a different section
                opposite_mode = "collection" if mode == "received" else "received"
                opposite_patterns = section_patterns.get(opposite_mode, [])
                opposite_section = any(re.search(pattern, next_line_lower) for pattern in opposite_patterns)
                
                if not opposite_section:
                    time_match = re.search(r"\b(?:time|tm)\s*[:\-]?\s*([0-9:.\s]+(?:AM|PM|am|pm)?|[0-9]{2}:[0-9]{2})", next_line, re.IGNORECASE)
                    if time_match:
                        extracted_time = time_match.group(1).strip()
                        if re.search(r"\d", extracted_time):
                            print(f"DEBUG: {mode.title()} Time Raw: {extracted_time}")
                            return extracted_time
                    
                    time_pat = re.search(r"\b(\d{1,2}[:.]\d{2}(?:[:.]\d{2})?\s*(?:AM|PM|am|pm)?)\b", next_line, re.IGNORECASE)
                    if time_pat:
                        extracted_time = time_pat.group(1)
                        print(f"DEBUG: {mode.title()} Time Raw: {extracted_time}")
                        return extracted_time
    
    # If not found with specific section matching, log the failure
    if not extracted_time:
        print(f"DEBUG: Unable to parse {mode} time")
    
    return extracted_time


# =========================================================
# TEMPERATURE NORMALIZATION HELPERS
# =========================================================

def normalize_single_temp(val):
    if not val:
        return ""
    val = str(val).strip().rstrip(".,; ")
    val = " ".join(val.split())
    val = val.replace("\uf0b0", "°").replace("", "°")
    
    replacements = {
        "'C": "°C",
        " C": "°C",
        "° C": "°C",
        "°c": "°C",
        "oc": "°C",
        "oC": "°C",
        "deg C": "°C",
        "Deg C": "°C"
    }
    for old, new in replacements.items():
        val = val.replace(old, new)
        
    if val.endswith("c") and "°C" not in val and "°c" not in val:
        val = val[:-1] + "°C"
    if val.endswith("C") and "°C" not in val:
        val = val[:-1] + "°C"
    if val.endswith("°") and not val.endswith("°C"):
        val = val + "C"
        
    val = val.replace(" °C", "°C")
    
    val_num = val.replace("°C", "").replace("°", "").replace("C", "").replace("c", "").strip()
    try:
        float(val_num)
        return val_num + "°C"
    except ValueError:
        pass
    return val

def normalize_temperature(temp):
    print("TEMP STRING =", repr(temp))
    if not temp:
        return ""
    temp = str(temp).strip()
    if not any(char.isdigit() for char in temp):
        return ""
        
    if ";" in temp or "," in temp or (re.search(r"B\d+", temp) and len(re.findall(r"B\d+", temp)) > 1):
        delim = ";" if ";" in temp else ","
        if delim in temp:
            raw_parts = temp.split(delim)
        else:
            raw_parts = re.split(r"(?=B\d+)", temp)
            
        normalized_parts = []
        for part in raw_parts:
            part = part.strip()
            if not part:
                continue
            label_match = re.match(r"^(B\d+[:\-]?)\s*(.*)$", part, re.IGNORECASE)
            if label_match:
                label = label_match.group(1).strip()
                val = label_match.group(2).strip()
                norm_val = normalize_single_temp(val)
                if norm_val:
                    normalized_parts.append(f"{label} {norm_val}")
                else:
                    normalized_parts.append(part)
            else:
                norm_val = normalize_single_temp(part)
                if norm_val:
                    normalized_parts.append(norm_val)
                else:
                    normalized_parts.append(part)
        return ", ".join(normalized_parts)
    else:
        label_match = re.match(r"^(B\d+[:\-]?)\s*(.*)$", temp, re.IGNORECASE)
        if label_match:
            label = label_match.group(1).strip()
            val = label_match.group(2).strip()
            norm_val = normalize_single_temp(val)
            if norm_val:
                return f"{label} {norm_val}"
        return normalize_single_temp(temp)


# =========================================================
# EXTRACT TIME CONTEXT
# =========================================================

def extract_time_context(raw_text, mode="received"):
    return _extract_time_context_impl(raw_text, mode)
    lines = raw_text.splitlines()
    
    filtered_lines = []

    for line in lines:
        line_lower = line.lower()
        if mode == "received":
            if "collection" in line_lower or "collected" in line_lower:
                continue
        else:
            if "received" in line_lower or "receipt" in line_lower:
                continue
        filtered_lines.append(line)
        
    filtered_text = "\n".join(filtered_lines)
    
    if mode == "received":
        patterns = [
            r"Received\s*(?:Time|tm)\s*[:\-]?\s*([0-9:\.\sAPMapm]+)",
            r"Received\s*Date\s*.*?(?:Time|tm)\s*[:\-]?\s*([0-9:\.\sAPMapm]+)",
            r"Received\s*on\s*.*?(?:Time|tm)\s*[:\-]?\s*([0-9:\.\sAPMapm]+)",
            r"Received\s*Date/Time\s*.*?\s+([0-9:\.\sAPMapm]{4,8})"
        ]
    else:
        patterns = [
            r"Collection\s*(?:Time|tm)\s*[:\-]?\s*([0-9:\.\sAPMapm]+)",
            r"Collection\s*Date\s*.*?(?:Time|tm)\s*[:\-]?\s*([0-9:\.\sAPMapm]+)",
            r"Collection\s*on\s*.*?(?:Time|tm)\s*[:\-]?\s*([0-9:\.\sAPMapm]+)",
            r"Collection\s*Date/Time\s*.*?\s+([0-9:\.\sAPMapm]{4,8})"
        ]
        
    for pattern in patterns:
        match = re.search(pattern, filtered_text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
            
    return ""


# =========================================================
# CLEAN TEST PACKAGE CODE
# =========================================================

def clean_test_package_code(code):
    if not code:
        return ""
    stop_words = [
        r"\bB\.\s+Bacteriological",
        r"\bA\.\s+Chemical",
        r"\bTest\s+date",
        r"\bSI\b",
        r"\bParameter\b",
        r"\bResult\b",
        r"\bUnits\b",
        r"\bGuide\b",
        r"\bValue\b",
        r"\bReference\b",
        r"\bStandard\s+Plate"
    ]
    for stop_word in stop_words:
        match = re.search(stop_word, code, re.IGNORECASE)
        if match:
            code = code[:match.start()].strip()
            
    open_count = code.count("(")
    close_count = code.count(")")
    if open_count > close_count:
        match = re.search(r"\(\s*([A-Z0-9\-\/\&]+)\s*$", code)
        if match:
            code = code + ")"
            
    return code


# =========================================================
# EXTRACT DIGITAL METADATA
# =========================================================

def extract_digital_metadata(full_text, pdf_path):

    metadata = {}
    raw_text = full_text

    # =====================================================
    # FILE PROPERTIES
    # =====================================================
    metadata["file_name"] = os.path.basename(pdf_path)
    metadata["file_path"] = pdf_path
    metadata["file_size"] = os.path.getsize(pdf_path)
    metadata["file_type"] = os.path.splitext(pdf_path)[1]
    metadata["extraction_mode"] = "direct"

    try:
        doc = fitz.open(pdf_path)
        metadata["num_pages"] = len(doc)
        doc.close()
    except Exception:
        metadata["num_pages"] = 0

    # =====================================================
    # SAMPLE ID
    # =====================================================

    metadata["sample_id"] = search_patterns(

        full_text,

        [

            r"Sample\s*ID\s*[:\-]?\s*([A-Z0-9\-]+)",
            r"Bottle\s*Id\s*[:\-]?\s*([A-Z0-9\-]+)"
        ]
    )

    metadata["report_no"] = search_patterns(

        full_text,

        [

            r"Report\s*No\.?\s*[:\-]?\s*([A-Za-z0-9\-\/]+(?:\s*DT\s*\d{2}[-\/\.]\d{2}[-\/\.]\d{2,4})?)",
            r"([A-Za-z0-9]+\s*DT\s*\d{2}-\d{2}-\d{4})",
            r"([A-Za-z0-9]+\s*DT\s*\d{2}\-\d{2}\-\d{2,4})"
        ]
    )

    # =====================================================
    # RECEIVED DATE
    # =====================================================

    received_date = search_patterns(

        full_text,

        [

            r"Received\s*Date\s*[:\-]?\s*([0-9\/\-.]+)",
            r"Date\s*of\s*Receipt\s*[:\-]?\s*([0-9\/\-.]+)",
            r"Receipt\s*Date\s*[:\-]?\s*([0-9\/\-.]+)",
            r"Rcv\s*Dt\s*[:\-]?\s*([0-9\/\-.]+)"
        ]
    )
    metadata["received_date"] = normalize_date(received_date)

    # =====================================================
    # RECEIVED TIME
    # =====================================================

    received_time = extract_time_context(raw_text, mode="received")
    metadata["received_time"] = normalize_time(received_time)

    # =====================================================
    # COLLECTION DATE
    # =====================================================

    collection_date = search_patterns(

        full_text,

        [

            r"Collection\s*Date\s*[:\-]?\s*([0-9\/\-.]+)",
            r"Date\s*of\s*Collection\s*[:\-]?\s*([0-9\/\-.]+)"
        ]
    )
    metadata["collection_date"] = normalize_date(collection_date)

    # =====================================================
    # COLLECTION TIME
    # =====================================================

    collection_time = extract_time_context(raw_text, mode="collection")
    metadata["collection_time"] = normalize_time(collection_time)

    chem_temp = search_patterns(

        full_text,

        [

            r"Chem(?:ical)?\s*Lab\s*Temp(?:erature)?\s*[:\-]?\s*([0-9\.\s°'Cdeg\uf0b0]+)",
            r"Chem(?:ical)?\s*Lab\s*[:\-]\s*([0-9\.\s°'Cdeg\uf0b0]+)",
            r"Chem\s*Temp\s*[:\-]?\s*([0-9\.\s°'Cdeg\uf0b0]+)",
            r"Chem\s*[:\-]\s*([0-9\.\s°'Cdeg\uf0b0]+)"
        ]
    )

    bio_temp = search_patterns(

        full_text,

        [

            r"Bio(?:logical)?\s*Lab\s*Temp(?:erature)?\s*[:\-]?\s*([0-9\.\s°'Cdeg\uf0b0]+)",
            r"Bio(?:logical)?\s*Lab\s*[:\-]\s*([0-9\.\s°'Cdeg\uf0b0]+)",
            r"Bio\s*Temp\s*[:\-]?\s*([0-9\.\s°'Cdeg\uf0b0]+)",
            r"Bio\s*[:\-]\s*([0-9\.\s°'Cdeg\uf0b0]+)"
        ]
    )

    generic_temp = search_patterns(
        full_text,
        [
            r"(?:External\s*)?Temp(?:erature)?\s*(?:of\s*sample\s*container)?\s*(?:on\s*receipt)?\s*[:\-]?\s*([B0-9\.\:\s°'Cdeg\uf0b0,;\-]+)",
            r"Sample\s*container\s*temp\s*[:\-]?\s*([B0-9\.\:\s°'Cdeg\uf0b0,;\-]+)",
            r"Sample\s*temp\s*[:\-]?\s*([B0-9\.\:\s°'Cdeg\uf0b0,;\-]+)",
            r"Temp\s*on\s*receipt\s*[:\-]?\s*([B0-9\.\:\s°'Cdeg\uf0b0,;\-]+)"
        ]
    )

    norm_chem = normalize_temperature(chem_temp)
    norm_bio = normalize_temperature(bio_temp)
    norm_generic = normalize_temperature(generic_temp)
    print(f"RAW GENERIC TEMP = [{generic_temp}]")
    print(f"NORMALIZED TEMP = [{norm_generic}]")

    # Check if temperatures contain bottle-specific data (B1, B2, etc.)
    def has_bottle_temps(temp_str):
        return bool(re.search(r'B\d+', str(temp_str)))
    
    # If bottle temperatures are found, parse them into dictionary format
    chem_dict = {}
    bio_dict = {}
    
    if has_bottle_temps(norm_chem):
        chem_dict = parse_bottle_temperatures_to_dict(norm_chem)
    if has_bottle_temps(norm_bio):
        bio_dict = parse_bottle_temperatures_to_dict(norm_bio)
    if has_bottle_temps(norm_generic) and not chem_dict and not bio_dict:
        generic_dict = parse_bottle_temperatures_to_dict(norm_generic)
        chem_dict = generic_dict
        bio_dict = generic_dict
    
    # Set metadata with bottle temps as dict, or regular temp as string
    if chem_dict and bio_dict:
        metadata["chem_lab_temp"] = chem_dict
        metadata["bio_lab_temp"] = bio_dict
        print(f"DEBUG: Temperature Values Extracted:\n{chr(10).join(f'{k}={v}' for k, v in chem_dict.items())}")
    elif chem_dict:
        metadata["chem_lab_temp"] = chem_dict
        metadata["bio_lab_temp"] = chem_dict
        print(f"DEBUG: Temperature Values Extracted:\n{chr(10).join(f'{k}={v}' for k, v in chem_dict.items())}")
    elif bio_dict:
        metadata["chem_lab_temp"] = bio_dict
        metadata["bio_lab_temp"] = bio_dict
        print(f"DEBUG: Temperature Values Extracted:\n{chr(10).join(f'{k}={v}' for k, v in bio_dict.items())}")
    elif norm_chem and norm_bio:
        metadata["chem_lab_temp"] = norm_chem
        metadata["bio_lab_temp"] = norm_bio
    elif norm_chem:
        metadata["chem_lab_temp"] = norm_chem
        metadata["bio_lab_temp"] = norm_chem
    elif norm_bio:
        metadata["chem_lab_temp"] = norm_bio
        metadata["bio_lab_temp"] = norm_bio
    elif norm_generic:
        metadata["chem_lab_temp"] = norm_generic
        metadata["bio_lab_temp"] = norm_generic
    else:
        metadata["chem_lab_temp"] = ""
        metadata["bio_lab_temp"] = ""

    # Try to extract test package code from raw full_text
    package_match = re.search(
        r"Test\s*Package\s*(?:&\s*Code)?\s*[:\-]?\s*([^\n\r]+?\))",
        raw_text,
        re.IGNORECASE
    )
    if not package_match:
        package_match = re.search(
            r"Test\s*Package\s*(?:&\s*Code)?\s*[:\-]?\s*([^\n\r]+)",
            raw_text,
            re.IGNORECASE
        )
        
    test_package_code = ""
    if package_match:
        test_package_code = clean_text(package_match.group(1))
    else:
        test_package_code = search_patterns(
            full_text,
            [
                r"Test\s*Package\s*(?:&\s*Code)?\s*[:\-]?\s*([A-Za-z0-9\s\(\)\-\_\.\/\&\+\,]{3,50})",
                r"Test\s*Package\s*Code\s*[:\-]?\s*([A-Za-z0-9\s\(\)\-\_\.\/\&\+\,]{3,50})",
                r"Test\s*Service\s*(?:Ordered)?\s*[:\-]?\s*([A-Za-z0-9\-\/\&]+)",
                r"Testing\s*Ser(?:vice)?\.?\s*[^()]*?\(([A-Za-z0-9\-\/\&]+)\)",
                r"\b([A-Za-z0-9\-\/\&]+)\s+(?:[A-Za-z]\)?\s*)?Test\s*Service\s*(?:Ordered)?"
            ]
        )
    metadata["test_package_code"] = clean_test_package_code(test_package_code)

    return metadata