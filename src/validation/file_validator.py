# file_validator.py
import os
import shutil
import mimetypes
import hashlib
import fitz
import gc
import time
import json


# =========================================================
# DYNAMIC CONFIG LOADER
# =========================================================

def get_config_val(config_name, key, default):
    paths = [
        os.path.join("configs", f"{config_name}.json"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs", f"{config_name}.json")
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f).get(key, default)
            except Exception as e:
                print(f"Error loading {config_name}.json: {e}")
    return default

PDF_FOLDER = get_config_val("paths", "uploads_dir", "data/input_pdfs")
FALSE_PDF_DIR = get_config_val("paths", "false_pdf_dir", "data/false_pdfs")
TRUE_PDF_DIR = get_config_val("paths", "true_pdf_dir", "data/valid_pdfs")
BATCH_SIZE = get_config_val("pipelines", "batch_size", 100)

os.makedirs(FALSE_PDF_DIR, exist_ok=True)
os.makedirs(TRUE_PDF_DIR, exist_ok=True)


# =========================================================
# MOVE FILE SAFELY
# =========================================================

def move_file(source_path, destination_folder):

    try:

        if not os.path.exists(source_path):

            print(f"\nFILE NOT FOUND: {source_path}")

            return False

        gc.collect()

        time.sleep(0.5)

        base_name = os.path.basename(source_path)

        # Check if the file is already in the destination folder
        src_abs = os.path.abspath(source_path)
        dest_abs = os.path.abspath(os.path.join(destination_folder, base_name))

        if src_abs == dest_abs:
            print(f"\nFILE IS ALREADY IN DESTINATION: {source_path}")
            return True

        destination = os.path.join(

            destination_folder,

            base_name
        )

        # -------------------------------------------------
        # PREVENT OVERWRITE
        # -------------------------------------------------

        counter = 1

        while os.path.exists(destination):

            name, ext = os.path.splitext(base_name)

            destination = os.path.join(

                destination_folder,

                f"{name}_{counter}{ext}"
            )

            counter += 1

        shutil.move(source_path, destination)

        print(f"\nMOVED -> {destination}")

        return True

    except Exception as e:

        print(f"\nFAILED TO MOVE FILE")

        print(f"ERROR: {e}")

        return False


# =========================================================
# GENERATE SHA256 HASH
# =========================================================

def generate_file_hash(pdf_path):

    sha256 = hashlib.sha256()

    with open(pdf_path, "rb") as f:

        while chunk := f.read(8192):

            sha256.update(chunk)

    return sha256.hexdigest()


# =========================================================
# CLASSIFY DOCUMENT
# =========================================================

def classify_document(

    metadata,

    extracted_text
):

    producer = str(
        metadata.get("producer", "")
    ).lower()

    title = str(
        metadata.get("title", "")
    ).lower()

    text = extracted_text.lower()

    # =====================================================
    # OFFICE PDFs
    # =====================================================

    if "excel" in producer:

        return "excel_pdf"

    if "word" in producer:

        return "word_pdf"

    if "powerpoint" in producer:

        return "powerpoint_pdf"

    if "outlook" in title:

        return "email_pdf"

    if "word pro" in title:

        return "wordpro_pdf"

    # =====================================================
    # WATER REPORT KEYWORDS
    # =====================================================

    water_keywords = get_config_val("thresholds", "water_keywords", [
        "water analysis",
        "sample id",
        "ph",
        "tds",
        "chloride",
        "hardness",
        "turbidity",
        "fluoride",
        "laboratory",
        "chemical analysis",
        "water sample",
        "report no"
    ])

    matches = 0

    for keyword in water_keywords:

        if keyword in text:

            matches += 1

    # =====================================================
    # SCANNED WATER REPORT
    # =====================================================

    min_scanned = get_config_val("thresholds", "min_water_keywords_scanned", 2)
    min_digital = get_config_val("thresholds", "min_water_keywords_digital", 3)

    if (

        "scan" in producer
        or "hp scan" in producer
        or "epson" in producer
        or "canon" in producer

    ):

        if matches >= min_scanned:

            return "water_report"

    # =====================================================
    # DIGITAL WATER REPORT
    # =====================================================

    if matches >= min_digital:

        return "water_report"

    # =====================================================
    # UNKNOWN PDF
    # =====================================================

    return "water_report_pdf"


# =========================================================
# CLASSIFY PDF ORIGIN
# =========================================================

def classify_pdf_origin(metadata):

    producer = str(
        metadata.get("producer", "")
    ).lower()

    # =====================================================
    # PRINT TO PDF
    # =====================================================

    print_keywords = [

        "print to pdf",

        "microsoft print",

        "adobe pdf",

        "skia/pdf",

        "chrome",

        "cups",

        "pdf printer"
    ]

    for keyword in print_keywords:

        if keyword in producer:

            return "print_to_pdf"

    # =====================================================
    # SAVE AS PDF
    # =====================================================

    save_keywords = [

        "word",

        "excel",

        "powerpoint",

        "office",

        "libreoffice",

        "writer",

        "calc"
    ]

    for keyword in save_keywords:

        if keyword in producer:

            return "save_as_pdf"

    return "unknown_pdf_origin"


# =========================================================
# DETECT PDF AUTHENTICITY
# =========================================================

def detect_pdf_authenticity(

    total_text,

    total_images,

    total_fonts,

    vector_text_found,

    metadata
):

    producer = str(
        metadata.get("producer", "")
    ).lower()

    creator = str(
        metadata.get("creator", "")
    ).lower()

    text_length = len(total_text.strip())

    # =====================================================
    # DIGITAL SCORE
    # =====================================================

    save_score = 0

    if text_length > 100:

        save_score += 1

    if vector_text_found:

        save_score += 1

    if total_fonts > 0:

        save_score += 1

    if total_images == 0:

        save_score += 1

    if (

        "word" in producer
        or "excel" in producer
        or "powerpoint" in producer
        or "office" in producer

    ):

        save_score += 1

    # =====================================================
    # SCANNED SCORE
    # =====================================================

    print_score = 0

    if total_images > 0:

        print_score += 1

    if text_length < 50:

        print_score += 1

    if total_fonts == 0:

        print_score += 1

    # Check both producer and creator for scanner/OCR program keywords
    scanner_keywords = [
        "scan", "epson", "canon", "hp", "navigator", "brother", "lexmark", 
        "xerox", "ricoh", "fujitsu", "scansnap", "abbyy", "finereader", 
        "omnipage", "kofax", "paperport", "paper capture", "acrobat capture",
        "capture", "twain", "wia"
    ]

    if any(k in producer for k in scanner_keywords) or any(k in creator for k in scanner_keywords):

        print_score += 3

    # =====================================================
    # FINAL TYPE
    # =====================================================

    if save_score >= print_score:

        pdf_type = "save_as_pdf"

    else:

        pdf_type = "print_to_pdf"

    return {

        "pdf_type": pdf_type,

        "digital_score": save_score,

        "scanned_score": print_score
    }


# =========================================================
# EXTRACT COMPLETE METADATA
# =========================================================

def extract_complete_metadata(doc):

    metadata_output = {}

    try:

        # =================================================
        # STANDARD METADATA
        # =================================================

        standard_metadata = doc.metadata

        metadata_output["standard_metadata"] = {}

        for key, value in standard_metadata.items():

            metadata_output["standard_metadata"][key] = value

        # =================================================
        # PDF INFORMATION
        # =================================================

        metadata_output["pdf_information"] = {

            "page_count": len(doc),

            "is_encrypted": doc.is_encrypted,

            "permissions": doc.permissions,

            "needs_pass": doc.needs_pass,

            "metadata_length": len(standard_metadata)
        }

        # =================================================
        # XMP METADATA
        # =================================================

        try:

            metadata_output["xmp_metadata"] = (

                doc.get_xml_metadata()
            )

        except:

            metadata_output["xmp_metadata"] = None

        # =================================================
        # TABLE OF CONTENTS
        # =================================================

        try:

            metadata_output["table_of_contents"] = (

                doc.get_toc()
            )

        except:

            metadata_output["table_of_contents"] = None

        # =================================================
        # EMBEDDED FILES
        # =================================================

        try:

            metadata_output["embedded_files"] = (

                doc.embfile_count()
            )

        except:

            metadata_output["embedded_files"] = 0

        # =================================================
        # FORM PDF
        # =================================================

        try:

            metadata_output["is_form_pdf"] = (

                doc.is_form_pdf
            )

        except:

            metadata_output["is_form_pdf"] = False

        # =================================================
        # SIGNATURE INFO
        # =================================================

        try:

            metadata_output["is_signed"] = (

                doc.get_sigflags()
            )

        except:

            metadata_output["is_signed"] = False

    except Exception as e:

        metadata_output["metadata_error"] = str(e)

    return metadata_output


# =========================================================
# VALIDATE PDF
# =========================================================

def validate_pdf(pdf_path):

    doc = None

    result = {

        "file_name": os.path.basename(pdf_path),

        "file_path": pdf_path,

        "file_size_mb": 0,

        "sha256": None,

        "is_valid_pdf": False,

        "allowed_for_pipeline": False,

        "document_category": None,

        "pdf_type": None,

        "pdf_origin": None,

        "processing_pipeline": None,

        "extraction_mode": None,

        "requires_ocr": None,

        "supports_direct_extraction": None,

        "digital_score": 0,

        "scanned_score": 0,

        "total_images": 0,

        "total_fonts": 0,

        "contains_vector_text": False,

        "complete_metadata": {},

        "validation_summary": {},

        "error": None
    }

    try:

        # =================================================
        # FILE EXISTS
        # =================================================

        if not os.path.exists(pdf_path):

            result["error"] = "File does not exist"

            return result

        # =================================================
        # FILE SIZE
        # =================================================

        result["file_size_mb"] = round(

            os.path.getsize(pdf_path) / (1024 * 1024),

            2
        )

        # =================================================
        # SHA256
        # =================================================

        result["sha256"] = generate_file_hash(
            pdf_path
        )

        # =================================================
        # MIME CHECK
        # =================================================

        mime_type, _ = mimetypes.guess_type(pdf_path)

        if mime_type != "application/pdf":

            result["error"] = "Invalid MIME Type"

            return result

        # =================================================
        # HEADER CHECK
        # =================================================

        with open(pdf_path, "rb") as f:

            header = f.read(5)

            if header != b"%PDF-":

                result["error"] = "Invalid PDF Header"

                return result

        # =================================================
        # OPEN PDF
        # =================================================

        doc = fitz.open(pdf_path)

        # =================================================
        # METADATA
        # =================================================

        complete_metadata = extract_complete_metadata(
            doc
        )

        result["complete_metadata"] = (
            complete_metadata
        )

        metadata = doc.metadata

        # =================================================
        # TEXT ANALYSIS
        # =================================================

        total_text = ""

        total_images = 0

        fonts = set()

        vector_text_found = False

        for page in doc:

            text = page.get_text()

            total_text += text

            # ---------------------------------------------
            # VECTOR TEXT
            # ---------------------------------------------

            if len(text.strip()) > 20:

                vector_text_found = True

            # ---------------------------------------------
            # IMAGE ANALYSIS
            # ---------------------------------------------

            images = page.get_images(full=True)

            total_images += len(images)

            # ---------------------------------------------
            # FONT ANALYSIS
            # ---------------------------------------------

            font_info = page.get_fonts()

            for font in font_info:

                try:

                    fonts.add(font[3])

                except:
                    pass

        # =================================================
        # STORE ANALYSIS
        # =================================================

        result["total_images"] = total_images

        result["total_fonts"] = len(fonts)

        result["contains_vector_text"] = (
            vector_text_found
        )

        # =================================================
        # AUTHENTICITY DETECTION
        # =================================================

        authenticity = detect_pdf_authenticity(

            total_text,

            total_images,

            len(fonts),

            vector_text_found,

            metadata
        )

        result["pdf_type"] = (
            authenticity["pdf_type"]
        )

        result["digital_score"] = (
            authenticity["digital_score"]
        )

        result["scanned_score"] = (
            authenticity["scanned_score"]
        )

        # =================================================
        # DOCUMENT CATEGORY
        # =================================================

        result["document_category"] = (

            classify_document(

                metadata,

                total_text
            )
        )

        # =================================================
        # PDF ORIGIN
        # =================================================

        result["pdf_origin"] = (

            classify_pdf_origin(
                metadata
            )
        )

        # Force wordpro_pdf to use scanned_pipeline since its digital text stream is scrambled
        if result["document_category"] == "wordpro_pdf":
            result["pdf_type"] = "print_to_pdf"

        # =================================================
        # PIPELINE ROUTING
        # =================================================

        digital_pipeline_name = get_config_val("workflows", "digital_pipeline", "digital_pipeline")
        scanned_pipeline_name = get_config_val("workflows", "scanned_pipeline", "scanned_pipeline")

        if result["pdf_type"] == "save_as_pdf":

            result["processing_pipeline"] = digital_pipeline_name

            result["extraction_mode"] = "digital"

            result["requires_ocr"] = False

            result["supports_direct_extraction"] = True

        else:

            result["processing_pipeline"] = scanned_pipeline_name

            result["extraction_mode"] = "ocr"

            result["requires_ocr"] = True

            result["supports_direct_extraction"] = False

        # =================================================
        # VALID CATEGORIES
        # =================================================

        allowed_categories = get_config_val("workflows", "allowed_categories", [
            "water_report",
            "word_pdf",
            "water_report_pdf"
        ])

        if result["document_category"] in allowed_categories:

            result["allowed_for_pipeline"] = True

            result["is_valid_pdf"] = True

            # =================================================
            # EMPTY RESULTS VALIDATION CHECK (DIGITAL ONLY)
            # =================================================
            if result["pdf_type"] == "save_as_pdf":
                import re
                normalized_text = re.sub(r'\s+', ' ', total_text)
                result_patterns = [
                    r'Turbidity\s+([^\s]+)\s+NTU',
                    r'Hardness,\s+as\s+CaCO3\s+([^\s]+)\s+mg/L',
                    r'Calcium,\s+as\s+Ca\s*\+\+\s+([^\s]+)\s+mg/L',
                    r'Magnesium,\s+as\s+Mg\s*\+\+\s+([^\s]+)\s+mg/L',
                    r'pH\s+at\s+25.*?C\s+([^\s]+)\s+pH\s+Value',
                    r'Total\s+coliforms\s+([^\s]+)\s+Absent/Present',
                    r'E\.\s*coli\s+([^\s]+)\s+Absent/Present',
                    r'Standard\s+Plate\s+Count.*?([^\s]+)\s+CFU/ml',
                    r'Total\s+coliforms\s+([^\s]+(?:\s+[^\s]+)?)\s+MPN/100ml',
                    r'Bacterial\s+Endotoxin.*?([^\s]+(?:\s+[^\s]+)?)\s+Endotoxin\s+Units'
                ]
                has_at_least_one_result = False
                for pattern in result_patterns:
                    for match in re.finditer(pattern, normalized_text, re.IGNORECASE):
                        val = match.group(1).strip()
                        # Skip empty or placeholder-only result strings
                        if not val or re.match(r"^[_\-\*\?\.\s/]+$", val) or val.lower() in ["n.a.", "na", "nil", "n/a", "none"]:
                            continue
                        has_at_least_one_result = True
                        break
                    if has_at_least_one_result:
                        break
                
                if not has_at_least_one_result:
                    result["allowed_for_pipeline"] = False
                    result["is_valid_pdf"] = False
                    result["error"] = "FALSE PDF DETECTED: Report has empty/missing result values"

        else:

            result["allowed_for_pipeline"] = False

            result["is_valid_pdf"] = False

            result["error"] = (

                f"FALSE PDF DETECTED: "

                f"{result['document_category']}"
            )

        # =================================================
        # VALIDATION SUMMARY
        # =================================================

        result["validation_summary"] = {

            "mime_valid": True,

            "header_valid": True,

            "pdf_opened_successfully": True,

            "text_length": len(total_text),

            "image_count": total_images,

            "font_count": len(fonts),

            "vector_text_detected": (
                vector_text_found
            )
        }

        # =================================================
        # CLOSE PDF
        # =================================================

        if doc is not None:

            try:

                doc.close()

                doc = None

            except:
                pass

        gc.collect()

        return result

    except Exception as e:

        result["error"] = str(e)

        return result

    finally:

        try:

            if doc is not None:

                doc.close()

                doc = None

        except:
            pass

        gc.collect()