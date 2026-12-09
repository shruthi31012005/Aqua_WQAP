# combine_ocr_jsons.py
import os
import json
import gc


# =========================================================
# EXTRACT PAGE NUMBER
# =========================================================

def extract_page_number(file_name):

    try:

        name = file_name.lower()

        if "page_" not in name:

            return None

        part = name.split("page_")[1]

        number = part.split("_")[0]

        return int(number)

    except Exception:

        return None


# =========================================================
# EXTRACT TABLE NUMBER
# =========================================================

def extract_table_number(file_name):

    try:

        name = file_name.lower()

        if "table_" not in name:

            return None

        part = name.split("table_")[1]

        number = part.split("_")[0]

        return int(number)

    except Exception:

        return None


# =========================================================
# VALIDATE OCR DATA
# =========================================================

def is_valid_ocr_data(ocr_data):

    if not isinstance(ocr_data, list):

        return False

    if len(ocr_data) == 0:

        return False

    valid_texts = 0

    for item in ocr_data:

        text = str(

            item.get("text", "")
        ).strip()

        if text:

            valid_texts += 1

    return valid_texts > 0


# =========================================================
# CLEAN OCR DATA
# =========================================================

def clean_ocr_data(ocr_data):

    cleaned = []

    for item in ocr_data:

        cleaned.append({

            "text":

                item.get("text", ""),

            "bbox":

                item.get("bbox", [])
        })

    return cleaned


# =========================================================
# COMBINE OCR JSONS
# =========================================================

def combine_ocr_jsons(

    tables_folder,

    output_path
):

    combined = []

    total_tables = 0

    failed_tables = 0

    # =====================================================
    # SAFELY HANDLE MISSING FOLDER
    # =====================================================

    if not os.path.exists(tables_folder):

        final_output = {

            "total_tables": 0,

            "failed_tables": 0,

            "tables": []
        }

        os.makedirs(
            os.path.dirname(output_path),
            exist_ok=True
        )

        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                final_output,
                f,
                indent=4,
                ensure_ascii=False
            )

        return final_output

    # =====================================================
    # GET OCR FILES
    # =====================================================

    files = sorted([

        file for file in os.listdir(
            tables_folder
        )

        if file.endswith("_ocr.json")
    ])

    # =====================================================
    # PROCESS OCR FILES
    # =====================================================

    for file in files:

        path = os.path.join(

            tables_folder,

            file
        )

        try:

            with open(

                path,

                "r",

                encoding="utf-8"
            ) as f:

                data = json.load(f)

            # ------------------------------------------------
            # VALIDATE OCR DATA
            # ------------------------------------------------

            if not is_valid_ocr_data(data):

                failed_tables += 1

                continue

            total_tables += 1

            # ------------------------------------------------
            # PAGE/TABLE INFO
            # ------------------------------------------------

            page_number = extract_page_number(
                file
            )

            table_number = extract_table_number(
                file
            )

            # ------------------------------------------------
            # CLEAN OCR DATA
            # ------------------------------------------------

            cleaned_data = clean_ocr_data(
                data
            )

            # ------------------------------------------------
            # COMBINED STRUCTURE
            # ------------------------------------------------

            combined.append({

                "table_file":
                    file,

                "page_number":
                    page_number,

                "table_number":
                    table_number,

                "ocr_data":
                    cleaned_data
            })

        except Exception:

            failed_tables += 1

            continue

    # =====================================================
    # FINAL STRUCTURE
    # =====================================================

    final_output = {

        "total_tables":
            total_tables,

        "failed_tables":
            failed_tables,

        "tables":
            combined
    }

    # =====================================================
    # CREATE OUTPUT DIRECTORY
    # =====================================================

    os.makedirs(

        os.path.dirname(output_path),

        exist_ok=True
    )

    # =====================================================
    # SAVE JSON
    # =====================================================

    with open(

        output_path,

        "w",

        encoding="utf-8"
    ) as f:

        json.dump(

            final_output,

            f,

            indent=4,

            ensure_ascii=False
        )

    gc.collect()

    return final_output

