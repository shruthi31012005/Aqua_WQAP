# parameter_normalizer.py
import re
import difflib
import os
import json

# =========================================================
# CONFIG LOADER SYSTEM
# =========================================================

class ConfigLoader:
    @staticmethod
    def get_parameters():
        default_physical = {
            "apparent colour",
            "colour hazen units",
            "odour",
            "turbidity",
            "ph",
            "electrical conductivity",
            "total dissolved solids",
            "total suspended solids"
        }
        default_chemical = {
            "total alkalinity",
            "total hardness",
            "calcium",
            "magnesium",
            "ammonical nitrogen",
            "total chlorine",
            "nitrate",
            "nitrite",
            "chloride",
            "fluoride",
            "sulphate",
            "iron",
            "manganese",
            "sodium",
            "sodium adsorption ratio",
            "potassium",
            "phosphates",
            "total oil and grease",
            "silica"
        }
        paths = [
            os.path.join("configs", "parameters.json"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs", "parameters.json")
        ]
        for p in paths:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        return set(data.get("physical_parameters", [])), set(data.get("chemical_parameters", []))
                except Exception as e:
                    print(f"Error loading parameters config: {e}")
        return default_physical, default_chemical

    @staticmethod
    def get_labels():
        default_replacements = {
            "electncal": "electrical",
            "conductivlty": "conductivity",
            "conductivty": "conductivity",
            "turbidlty": "turbidity",
            "fluonde": "fluoride",
            "mangane5e": "manganese",
            "sodlum": "sodium",
            "lodour": "odour",
            "ph at 25c": "ph",
            "ph at 25 c": "ph",
            "ph at 25*c": "ph",
            "sulphates": "sulphate",
            "tds": "total dissolved solids",
            "tss": "total suspended solids",
            "colour": "colour hazen units",
            "true colour": "colour hazen units",
            "electrical conductivity ec": "electrical conductivity",
            "total hardness (th)": "total hardness",
            "total iron": "iron"
        }
        default_skip = [
            "parameter", "result", "units", "acceptable", "permissible", "water", 
            "health", "electrolytes", "chemical contaminants", "bacteriological analysis", 
            "sl no", "s no", "sample", "test", "characteristics"
        ]
        paths = [
            os.path.join("configs", "labels.json"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs", "labels.json")
        ]
        for p in paths:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        return data.get("ocr_error_replacements", default_replacements), data.get("skip_parameters", default_skip)
                except Exception as e:
                    print(f"Error loading labels config: {e}")
        return default_replacements, default_skip

PHYSICAL_PARAMETERS, CHEMICAL_PARAMETERS = ConfigLoader.get_parameters()
ALL_PARAMETERS = PHYSICAL_PARAMETERS | CHEMICAL_PARAMETERS


# =========================================================
# CHEMICAL FORMULA RESOLUTION SYSTEM
# =========================================================

FORMULA_MAPPINGS = {
    "caco3": {
        "total hardness": ["hard", "th"],
        "p-alkalinity": ["p-alk", "p alk", "phenolphthalein", "p-", "palkalinity"],
        "total alkalinity": ["alk", "ta"]
    },
    "ca": "calcium",
    "mg": "magnesium",
    "cl": {
        "total chlorine": ["chlorine"],
        "chloride": []
    },
    "no3": "nitrate",
    "no2": "nitrite",
    "f": "fluoride",
    "so4": "sulphate",
    "fe": "iron",
    "mn": "manganese",
    "b": "boron",
    "nh3": "ammonical nitrogen",
    "sio2": "silica",
    "na": "sodium",
    "k": "potassium",
    "po4": "phosphates"
}

def extract_formula(text):
    if not text:
        return None
    
    # 1. Clean the text by removing unit metrics
    cleaned = str(text).lower()
    cleaned = re.sub(r'\b(mg\s*/\s*l|ug\s*/\s*l|ppm|ppb|ntu|hazen|pcu|us\s*/\s*cm|s\s*/\s*cm|cfu\s*/\s*ml)\b', '', cleaned)
    cleaned = re.sub(r'\b(as|value|limit)\b', '', cleaned)
    
    # Remove all spaces and punctuation
    cleaned = re.sub(r'[\s\(\)\[\]_,\-\+]', '', cleaned)
    
    # 2. Look for specific chemical formulas
    # CaCO3
    if "caco3" in cleaned or "cac03" in cleaned:
        return "caco3"
    
    # NH3-N or NH3
    if "nh3n" in cleaned or "nh3" in cleaned or "nh4" in cleaned:
        return "nh3"
    
    # SiO2
    if "sio2" in cleaned:
        return "sio2"
    
    # SO4
    if "so4" in cleaned:
        return "so4"
    
    # NO3
    if "no3" in cleaned:
        return "no3"
    
    # NO2
    if "no2" in cleaned:
        return "no2"
    
    # PO4
    if "po4" in cleaned:
        return "po4"
    
    # Ca++ or Ca
    if "ca" in cleaned:
        if cleaned == "ca" or "ca++" in str(text).lower() or "ca2+" in str(text).lower() or re.search(r'\bca\b', str(text).lower()):
            return "ca"
        
    # Mg++ or Mg
    if "mg" in cleaned:
        if cleaned == "mg" or "mg++" in str(text).lower() or "mg2+" in str(text).lower() or re.search(r'\bmg\b', str(text).lower()):
            return "mg"
        
    # Cl- or Cl
    if "cl" in cleaned:
        if cleaned == "cl" or "cl-" in str(text).lower() or "cl2" in str(text).lower() or re.search(r'\bcl\b', str(text).lower()):
            return "cl"
        
    # F- or F
    if "f" in cleaned:
        if cleaned == "f" or "f-" in str(text).lower() or re.search(r'\b(as|fluoride)\s+f\b', str(text).lower()):
            return "f"
        
    # Fe or Fe2+ or Fe3+
    if "fe" in cleaned:
        if cleaned == "fe" or "fe2+" in str(text).lower() or "fe3+" in str(text).lower() or re.search(r'\bfe\b', str(text).lower()):
            return "fe"
        
    # Mn or Mn2+
    if "mn" in cleaned:
        if cleaned == "mn" or "mn2+" in str(text).lower() or re.search(r'\bmn\b', str(text).lower()):
            return "mn"
        
    # B or B3+
    if "b" in cleaned:
        if cleaned == "b" or "b3+" in str(text).lower() or re.search(r'\bb\b', str(text).lower()):
            return "b"
        
    # Na or Na+
    if "na" in cleaned:
        if cleaned == "na" or "na+" in str(text).lower() or re.search(r'\bna\b', str(text).lower()):
            return "na"
        
    # K or K+
    if "k" in cleaned:
        if cleaned == "k" or "k+" in str(text).lower() or re.search(r'\bk\b', str(text).lower()):
            return "k"
        
    return None

def resolve_parameter_by_formula(name, unit=""):
    name_clean = str(name).lower()
    unit_clean = str(unit).lower()
    
    # Extract formula from name or unit
    formula = extract_formula(name_clean)
    if not formula:
        formula = extract_formula(unit_clean)
        
    if not formula:
        return None
        
    # Map formula to parameter using name for disambiguation
    mapping = FORMULA_MAPPINGS.get(formula)
    if not mapping:
        return None
        
    if isinstance(mapping, str):
        return mapping
        
    if isinstance(mapping, dict):
        # We need keyword disambiguation using name_clean
        for param, keywords in mapping.items():
            for kw in keywords:
                if kw in name_clean:
                    return param
                    
        # Defaults / Fallbacks
        if formula == "caco3":
            if "hard" in name_clean or "th" in name_clean:
                return "total hardness"
            elif "alk" in name_clean or "ta" in name_clean:
                if "p-alk" in name_clean or "p alk" in name_clean or "phenolphthalein" in name_clean or "palkalinity" in name_clean or name_clean.startswith("p ") or name_clean.startswith("p-") or name_clean.startswith("p_"):
                    return "p-alkalinity"
                return "total alkalinity"
            elif "p-" in name_clean or "p " in name_clean or "phenolphthalein" in name_clean:
                return "p-alkalinity"
            return "total hardness"
            
        elif formula == "cl":
            if "chlorine" in name_clean:
                return "total chlorine"
            return "chloride"
            
    return None


# =========================================================
# OCR CLEANUP
# =========================================================

def clean_ocr_text(text):

    if not text:

        return ""

    text = str(text).lower().strip()

    # -----------------------------------------------------
    # REMOVE SPECIAL SYMBOLS
    # -----------------------------------------------------

    text = re.sub(

        r"[^a-z0-9\s]",

        " ",

        text
    )

    # -----------------------------------------------------
    # MULTIPLE SPACES
    # -----------------------------------------------------

    text = re.sub(

        r"\s+",

        " ",

        text
    )

    return text.strip()


# =========================================================
# OCR TYPO CORRECTION
# =========================================================

def correct_common_ocr_errors(text):

    replacements, _ = ConfigLoader.get_labels()

    return replacements.get(
        text,
        text
    )


# =========================================================
# FUZZY MATCH
# =========================================================

def fuzzy_match_parameter(

    text,

    threshold=0.80
):

    if not text:

        return None

    paths = [
        os.path.join("configs", "thresholds.json"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs", "thresholds.json")
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    threshold = json.load(f).get("fuzzy_match_cutoff", threshold)
            except:
                pass

    phys, chem = ConfigLoader.get_parameters()
    all_params = phys | chem

    matches = difflib.get_close_matches(

        text,

        list(all_params),

        n=1,

        cutoff=threshold
    )

    if matches:

        return matches[0]

    return None


# =========================================================
# NORMALIZE PARAMETER NAME
# =========================================================

def normalize_parameter_name(name, unit=""):

    if not name:

        return ""

    name_lower = str(name).lower()
    if any(k in name_lower for k in ["apparent", "apparant", "aparent", "appearance", "appearnce", "appearanc"]):
        return "apparent colour"

    # Try resolving via chemical formulas in either the parameter name or unit column
    formula_resolved = resolve_parameter_by_formula(name, unit)
    if formula_resolved:
        return formula_resolved

    cleaned = clean_ocr_text(name)

    # Core suffix cleaning to improve alignment of both standard and new parameters
    cleaned = re.sub(r'\s+as\s+[a-z0-9\s]+$', '', cleaned)
    cleaned = re.sub(r'\s+(absent|present|not\s+detected|detected|value|pcu|ntu|mg\s*/\s*l|ug\s*/\s*l|ppm|ppb|usiemens\s*/\s*cm|us\s*/\s*cm|s\s*/\s*cm|us\s+cm|s\s+cm)$', '', cleaned)
    cleaned = cleaned.strip()

    # OCR typo correction (individual words replacement)
    replacements, _ = ConfigLoader.get_labels()
    words = cleaned.split()
    corrected_words = []
    for w in words:
        corrected_words.append(replacements.get(w, w))
    corrected = " ".join(corrected_words)
    corrected = clean_ocr_text(corrected)

    # 1. Direct Match against all parameters
    if corrected in ALL_PARAMETERS:

        return corrected

    # 2. Hardcoded mapping dictionary for common OCR garbles
    garble_mappings = {
        "nopo": "odour",
        "nopop": "odour",
        "unopo": "odour",
        "nopo p": "odour",
        "lodour": "odour",
        "true colour": "colour hazen units",
        "colour": "colour hazen units",
        "elec conductivity ec": "electrical conductivity",
        "ec s cm": "electrical conductivity",
        "elec conductivity": "electrical conductivity",
        "ec": "electrical conductivity",
        "total hardness as caco 3": "total hardness",
        "total hardness as caco 3 i": "total hardness",
        "hardness as caco 3 i": "total hardness",
        "hardness as caco 3": "total hardness",
        "total hardness caco3": "total hardness",
        "total alkalinity as caco 3": "total alkalinity",
        "total alkalinity caco3": "total alkalinity",
        "alkalinity as caco 3": "total alkalinity",
        "alkalinity as caco3": "total alkalinity",
        "sulphates as 2 4": "sulphate",
        "sulphate as 2 4": "sulphate",
        "sulfate as 2 4": "sulphate",
        "sulfate": "sulphate",
        "so4": "sulphate",
        "chloride as cl": "chloride",
        "fluoride as f": "fluoride",
        "nitrate as 3": "nitrate",
        "nitrate as no 3": "nitrate",
        "nitrate no3": "nitrate",
        "nitrite as 2": "nitrite",
        "nitrite no2": "nitrite",
        "calcium as ca": "calcium",
        "magnesium as mg": "magnesium",
        "ammoniacal n": "ammonical nitrogen",
        "ammonical n": "ammonical nitrogen",
        "ammoniacal nitrogen": "ammonical nitrogen",
        "iron as fe2": "iron",
        "total iron": "iron",
        "manganese as mn2": "manganese",
        "sodium as na": "sodium",
        "sodium nat": "sodium",
        "potassium as k": "potassium",
        "silica as sio 2": "silica",
        "silica as sio2": "silica",
        "ph value": "ph",
        "ph at 25 c": "ph",
        "ph at 25c": "ph",
        "ph at 25*c": "ph",
        "2thermotolerant": "thermotolerant coliforms",
        "thermotolerant": "thermotolerant coliforms",
        "thermotolerant coliforms": "thermotolerant coliforms",
        "sar": "sodium adsorption ratio",
        "sodium adsorption ratio": "sodium adsorption ratio",
        "sar sodium adsorption ratio": "sodium adsorption ratio",
    }
    
    if corrected in garble_mappings:

        return garble_mappings[corrected]

    # 3. Sub-phrase matching (longest parameter name first)
    sorted_params = sorted(list(ALL_PARAMETERS), key=len, reverse=True)
    for param in sorted_params:
        pattern = r'\b' + re.escape(param) + r'\b'
        if re.search(pattern, corrected):

            return param

    # 4. Try matching garble mapping keys as subphrases
    for garble_key, mapped_val in garble_mappings.items():
        pattern = r'\b' + re.escape(garble_key) + r'\b'
        if re.search(pattern, corrected):

            return mapped_val

    # 5. Fuzzy Match on the corrected entire string
    fuzzy = fuzzy_match_parameter(corrected)

    if fuzzy:

        return fuzzy

    # 6. Word-level fuzzy match for single-word standard parameters
    words_list = corrected.split()
    single_word_params = {p for p in ALL_PARAMETERS if len(p.split()) == 1}
    for w in words_list:
        cleaned_w = clean_ocr_text(w)
        if len(cleaned_w) >= 4:
            matches = difflib.get_close_matches(cleaned_w, list(single_word_params), n=1, cutoff=0.8)
            if matches:

                return matches[0]

    return corrected


# =========================================================
# CLASSIFY PARAMETER
# =========================================================

def classify_parameter(parameter):

    normalized = normalize_parameter_name(
        parameter
    )

    phys, chem = ConfigLoader.get_parameters()

    if normalized in phys:

        return "physical"

    if normalized in chem:

        return "chemical"

    # Dynamic fallback for new parameters
    physical_keywords = ["colour", "color", "odour", "odor", "turbidity", "conductiv", "solids", "temperature", "temp", "ph", "taste", "appearance"]
    if any(k in normalized for k in physical_keywords):

        return "physical"

    return "chemical"


# =========================================================
# SHOULD SKIP PARAMETER
# =========================================================

def should_skip_parameter(parameter):

    if not parameter:

        return True

    parameter = clean_ocr_text(parameter)

    _, skip_parameters = ConfigLoader.get_labels()
    invalid_rows = set(skip_parameters)

    if parameter in invalid_rows:

        return True

    # Substring / word-level skip for OCR noise
    noise_keywords = [
        "s1 parameter", "sl parameter", "s1parameter", "siparameter", 
        "sl method", "sl parameter result", "sl method", "slparameter",
        "method of test", "test method", "yderabad", "telangana", 
        "secunderabad", "analytical laboratory", "ref values", 
        "drf bottle", "feed water", "drf ro", "testing charges",
        "receipt", "invoice", "page of", "customer name", "sample details",
        "customer reference", "analysis started", "analysis completed",
        "tested by", "authorized signatory", "water analysis",
        "chemical analysis", "bacteriological analysis", "microbiological analysis",
        "parameter units", "parameter in", "bottle id", "bottle ld", "sample no",
        "sample collected", "sample received", "date of collection", "date of receipt",
        "source of water", "test service", "test requisition", "date of report",
        "reporting date"
    ]
    for noise in noise_keywords:
        if noise in parameter:

            return True

    # -----------------------------------------------------
    # VERY SHORT TEXT
    # -----------------------------------------------------

    if len(parameter) < 2:

        return True

    # -----------------------------------------------------
    # NUMERIC ONLY
    # -----------------------------------------------------

    if parameter.replace(".", "").isdigit():

        return True

    return False
