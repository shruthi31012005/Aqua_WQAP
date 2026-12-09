# TRminer.py
import os
import gc
import json
import traceback

from src.validation.processing_router import (
    route_pdf,
    get_config_val
)

from src.export.excel_report_generator import (
    generate_excel_from_jsons
)

from src.report_generation.process_array_excel_generator import (
    generate_process_array_excel
)

# =========================================================
# PATH CONFIGURATION & OUTPUT FOLDERS
# =========================================================
PDF_FOLDER = get_config_val("paths", "uploads_dir", "data/input_pdfs")
OUTPUTS_JSON = get_config_val("paths", "outputs_json_dir", "output/json")
OUTPUTS_EXCEL = get_config_val("paths", "outputs_excel_dir", "reports/master_reports")
TRUE_PDF_DIR = get_config_val("paths", "true_pdf_dir", "data/valid_pdfs")
FALSE_PDF_DIR = get_config_val("paths", "false_pdf_dir", "data/false_pdfs")

os.makedirs(PDF_FOLDER, exist_ok=True)
os.makedirs(OUTPUTS_JSON, exist_ok=True)
os.makedirs(OUTPUTS_EXCEL, exist_ok=True)
os.makedirs(TRUE_PDF_DIR, exist_ok=True)
os.makedirs(FALSE_PDF_DIR, exist_ok=True)

# =========================================================
# LOAD PDF pdfS
# =========================================================

pdf_pdfs = sorted(

    [

        f

        for f in os.listdir(PDF_FOLDER)

        if f.lower().endswith(".pdf")
    ]
)

print("\n" + "=" * 50)

print("STARTING WATER REPORT ANALYSIS")

print("=" * 50)

print(f"\nTOTAL PDF pdfS FOUND: {len(pdf_pdfs)}")


# =========================================================
# COUNTERS
# =========================================================

success_count = 0

failed_count = 0

digital_count = 0

scanned_count = 0

failed_pdfs = []


# =========================================================
# PROCESS ARRAY
# =========================================================

process_array = []


# =========================================================
# PROCESS ALL PDFs
# =========================================================

for index, pdf in enumerate(pdf_pdfs):

    pdf_path = os.path.join(

        PDF_FOLDER,

        pdf
    )

    try:

        # =================================================
        # ROUTE PDF
        # =================================================

        result = route_pdf(

            pdf_path,

            current_index=index + 1,

            total_files=len(pdf_pdfs)
        )

        # =================================================
        # STORE VALIDATION RESULT
        # =================================================

        if "validation_result" in result:

            validation = result.get(
                "validation_result",
                {}
            )

            # =============================================
            # SAFE FLAT RECORD
            # =============================================

            process_record = {

                # -----------------------------------------
                # pdf INFO
                # -----------------------------------------

                "pdf_name":
                    validation.get("pdf_name"),

                "pdf_path":
                    validation.get("pdf_path"),

                "pdf_size_mb":
                    validation.get("pdf_size_mb"),

                "sha256":
                    validation.get("sha256"),

                # -----------------------------------------
                # VALIDATION STATUS
                # -----------------------------------------

                "is_valid_pdf":
                    validation.get("is_valid_pdf"),

                "allowed_for_pipeline":
                    validation.get("allowed_for_pipeline"),

                "error":
                    validation.get("error"),

                # -----------------------------------------
                # PDF CLASSIFICATION
                # -----------------------------------------

                "document_category":
                    validation.get("document_category"),

                "pdf_type":
                    validation.get("pdf_type"),

                "pdf_origin":
                    validation.get("pdf_origin"),

                # -----------------------------------------
                # PIPELINE INFO
                # -----------------------------------------

                "processing_pipeline":
                    validation.get("processing_pipeline"),

                "extraction_mode":
                    validation.get("extraction_mode"),

                "requires_ocr":
                    validation.get("requires_ocr"),

                "supports_direct_extraction":
                    validation.get("supports_direct_extraction"),

                # -----------------------------------------
                # PDF ANALYSIS
                # -----------------------------------------

                "digital_score":
                    validation.get("digital_score"),

                "scanned_score":
                    validation.get("scanned_score"),

                "total_images":
                    validation.get("total_images"),

                "total_fonts":
                    validation.get("total_fonts"),

                "contains_vector_text":
                    validation.get("contains_vector_text"),

                # -----------------------------------------
                # VALIDATION SUMMARY
                # -----------------------------------------

                "text_length":
                    validation.get(
                        "validation_summary",
                        {}
                    ).get(
                        "text_length"
                    ),

                "image_count":
                    validation.get(
                        "validation_summary",
                        {}
                    ).get(
                        "image_count"
                    ),

                "font_count":
                    validation.get(
                        "validation_summary",
                        {}
                    ).get(
                        "font_count"
                    ),

                "vector_text_detected":
                    validation.get(
                        "validation_summary",
                        {}
                    ).get(
                        "vector_text_detected"
                    ),

                # -----------------------------------------
                # METADATA EXTRACTION
                # -----------------------------------------
                "complete_metadata":
                    validation.get("complete_metadata", {})
            }

            # =============================================
            # APPEND SAFE RECORD
            # =============================================

            process_array.append(
                process_record
            )

            print("\n[OK] PROCESS ARRAY RECORD ADDED")

            print(
                f"TOTAL RECORDS: "
                f"{len(process_array)}"
            )

        # =================================================
        # SUCCESS
        # =================================================

        if result["status"] == "success":

            success_count += 1

            # =============================================
            # DIGITAL PDF
            # =============================================

            if (

                result["pipeline"]

                == "digital_pipeline"
            ):

                digital_count += 1

            # =============================================
            # SCANNED PDF
            # =============================================

            elif (

                result["pipeline"]

                == "scanned_pipeline"
            ):

                scanned_count += 1

        # =================================================
        # FAILED
        # =================================================

        else:

            failed_count += 1

            failed_pdfs.append(pdf)

        # =================================================
        # MEMORY CLEANUP
        # =================================================

        gc.collect()

    except Exception as e:

        failed_count += 1

        failed_pdfs.append(pdf)

        print("\n" + "=" * 50)

        print("PDF PROCESSING FAILED")

        print("=" * 50)

        print(f"\npdf: {pdf}")

        print(f"\nERROR: {str(e)}")

        traceback.print_exc()

        gc.collect()


# =========================================================
# SAVE PROCESS ARRAY JSON
# =========================================================

process_array_json = os.path.join(OUTPUTS_JSON, "process_array.json")

try:

    with open(

        process_array_json,

        "w",

        encoding="utf-8"
    ) as f:

        json.dump(

            process_array,

            f,

            indent=4,

            ensure_ascii=False
        )

    print("\n[OK] PROCESS ARRAY JSON SAVED")

except Exception as e:

    print("\nFAILED TO SAVE PROCESS ARRAY")

    print(str(e))


# =========================================================
# GENERATE MASTER EXCEL
# =========================================================

try:

    print("\n" + "=" * 50)

    print("GENERATING MASTER REPORT EXCEL")

    print("=" * 50)

    generate_excel_from_jsons(

        json_folder=OUTPUTS_JSON,

        output_excel=os.path.join(OUTPUTS_EXCEL, "MasterWaterQualityReport.xlsx")
    )

    print("\n[OK] MASTER REPORT EXCEL GENERATED")

except Exception as e:

    print("\nMASTER REPORT EXCEL FAILED")

    print(str(e))


# =========================================================
# GENERATE PROCESS ARRAY EXCEL
# =========================================================

try:

    print("\n" + "=" * 50)

    print("GENERATING PROCESS ARRAY EXCEL")

    print("=" * 50)

    from src.database.performance_monitor import get_report_config
    process_array_path = get_report_config("process_array_path", "reports/pdf_metadata/ProcessedpdfMetadata.xlsx")
    os.makedirs(os.path.dirname(process_array_path), exist_ok=True)
    generate_process_array_excel(

        process_array_json=
        process_array_json,

        output_excel_path=process_array_path
    )

    print("\n[OK] PROCESS ARRAY EXCEL GENERATED")

except Exception as e:

    print("\nPROCESS ARRAY EXCEL FAILED")

    print(str(e))


# =========================================================
# FINAL SUMMARY
# =========================================================

print("\n" + "=" * 50)

print("BATCH PROCESSING SUMMARY")

print("=" * 50)

print(f"\nTOTAL pdfS           : {len(pdf_pdfs)}")

print(f"TRUE PDFs             : {success_count}")

print(f"FALSE PDFs            : {failed_count}")

print(f"\nSCANNED PDFs          : {scanned_count}")

print(f"DIGITAL PDFs          : {digital_count}")

print(f"\nSUCCESSFULLY PROCESSED: {success_count}")

print(f"FAILED PROCESSING     : {failed_count}")

print(f"\nPROCESS ARRAY RECORDS : {len(process_array)}")

print("\nOUTPUT FOLDERS:")

print(f"TRUE PDFs  -> {TRUE_PDF_DIR}/")

print(f"FALSE PDFs -> {FALSE_PDF_DIR}/")

print(f"REPORTS    -> {OUTPUTS_JSON}/")

print(f"EXCELS     -> {OUTPUTS_EXCEL}/")

if failed_pdfs:

    print("\nFAILED pdfS:")

    for pdf in failed_pdfs:

        print(f"- {pdf}")

print("\n" + "=" * 50)

print("BATCH PROCESSING COMPLETE")

print("=" * 50)
