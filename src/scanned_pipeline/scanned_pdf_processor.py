# scanned_pdf_processor.py
import os
import gc
import json
import traceback

from src.ocr.paddle_ocr_engine import (
    extract_plain_text,
    run_paddle_ocr
)

from src.pdf_conversion.pdf_to_images import (
    convert_pdf_to_images
)

from src.preprocessing.image_preprocessor import (
    preprocess_image
)

from src.layout_analysis.layout_detector import (
    detect_layout,
    extract_table_regions
)

from src.table_extraction.table_cropper import (
    crop_tables
)

from src.table_extraction.table_ocr_processor import (
    process_table_ocr
)

from src.ocr.ocr_result_merger import (
    combine_ocr_jsons
)

from src.metadata_extraction.metadata_parser import (
    extract_metadata
)

from src.report_generation.report_metadata_json_generator import (
    generate_metadata_json
)

from src.report_generation.parameters_json_generator import (
    generate_structured_parameters_json
)

from src.report_generation.report_json_generator import (
    generate_final_report
)


# =========================================================
# PROCESS SCANNED PDF
# =========================================================

def process_scanned_pdf(

    pdf_path,

    validation_result=None
):

    print("\n" + "=" * 60)

    print("STARTING SCANNED PDF PIPELINE")

    print("=" * 60)

    # =====================================================
    # SAFE VALIDATION
    # =====================================================

    if validation_result is None:

        validation_result = {}

    # =====================================================
    # FILE NAME
    # =====================================================

    file_name = os.path.splitext(

        os.path.basename(pdf_path)

    )[0]

    # =====================================================
    # OUTPUT FOLDERS
    # =====================================================

    image_folder = os.path.join(

        "processed_data/images",

        file_name
    )

    preprocessed_folder = os.path.join(

        "processed_data/preprocessed",

        file_name
    )

    table_folder = os.path.join(

        "processed_data/tables",

        file_name
    )

    json_folder = os.path.join(

        "processed_data/json",

        file_name
    )

    # =====================================================
    # JSON PATHS
    # =====================================================

    combined_ocr_path = os.path.join(

        json_folder,

        "ocr_results.json"
    )

    metadata_json_path = os.path.join(

        json_folder,

        "report_metadata.json"
    )

    structured_json_path = os.path.join(

        json_folder,

        "parameter_data.json"
    )

    # =====================================================
    # FAST-PATH CACHING CHECK
    # =====================================================
    if os.path.exists(combined_ocr_path) and os.path.exists(metadata_json_path):
        print("\n[SKIP] REUSING EXISTING OCR AND METADATA RESULTS...")
        
        print("\n[5/6] Generating structured parameters...")
        generate_structured_parameters_json(
            combined_data_path=combined_ocr_path,
            output_path=structured_json_path
        )
        
        print("\n[6/6] Generating final report...")
        final_report = generate_final_report(
            folder_path=json_folder,
            validation_result=validation_result
        )
        
        print("\n" + "=" * 60)
        print("SCANNED PDF PIPELINE COMPLETED (FAST PATH)")
        print("=" * 60)
        return final_report

    # =====================================================
    # STEP 1
    # PDF TO IMAGES
    # =====================================================

    print("\n[1/6] Converting PDF to images...")

    image_paths = convert_pdf_to_images(

        pdf_path=pdf_path,

        output_folder=image_folder,

        pdf_type="print_to_pdfs"
    )

    if not image_paths:

        print("\nNO IMAGES GENERATED")

        return None

    print(f"[OK] {len(image_paths)} pages converted")

    # =====================================================
    # FULL OCR TEXT
    # =====================================================

    full_text = ""

    # =====================================================
    # STEP 2
    # PAGE LOOP
    # =====================================================

    print("\n[2/6] Processing pages...")

    for image_path in image_paths:

        try:

            page_name = os.path.basename(
                image_path
            )

            print(f"\nPROCESSING: {page_name}")

            # -------------------------------------------------
            # PREPROCESS IMAGE
            # -------------------------------------------------

            processed_image = preprocess_image(
                image_path
            )

            if processed_image is None:

                continue

            # -------------------------------------------------
            # SAVE PREPROCESSED IMAGE
            # -------------------------------------------------

            preprocessed_path = os.path.join(

                preprocessed_folder,

                page_name
            )

            os.makedirs(

                preprocessed_folder,

                exist_ok=True
            )

            import cv2

            cv2.imwrite(

                preprocessed_path,

                processed_image
            )

            # -------------------------------------------------
            # EXTRACT PAGE OCR TEXT
            # -------------------------------------------------

            page_text = extract_plain_text(
                preprocessed_path
            )

            full_text += "\n" + page_text

            # -------------------------------------------------
            # LAYOUT DETECTION
            # -------------------------------------------------

            image, layout_boxes = detect_layout(
                preprocessed_path
            )

            if image is None:

                continue

            table_regions = extract_table_regions(
                layout_boxes
            )

            if not table_regions:
                print("No table regions detected. Falling back to entire page as table region.")
                import cv2
                img_temp = cv2.imread(preprocessed_path)
                if img_temp is not None:
                    img_h, img_w = img_temp.shape[:2]
                    table_regions = [(0, 0, img_w, img_h)]
                    del img_temp

            print(
                f"Detected {len(table_regions)} table regions"
            )

            # -------------------------------------------------
            # TABLE CROPPING
            # -------------------------------------------------

            cropped_tables = crop_tables(

                image_path=preprocessed_path,

                tables=table_regions,

                output_dir=table_folder
            )

            print(
                f"Cropped {len(cropped_tables)} tables"
            )

            # -------------------------------------------------
            # OCR TABLES
            # -------------------------------------------------

            for table_path in cropped_tables:

                process_table_ocr(
                    table_path
                )

            # -------------------------------------------------
            # MEMORY CLEANUP
            # -------------------------------------------------

            del processed_image
            del image

            gc.collect()

        except Exception as e:

            print("\nPAGE PROCESSING FAILED")

            print(str(e))

            traceback.print_exc()

            gc.collect()

            continue

    # =====================================================
    # STEP 3
    # COMBINE OCR JSONS
    # =====================================================

    print("\n[3/6] Combining OCR JSONs...")

    combine_ocr_jsons(

        tables_folder=table_folder,

        output_path=combined_ocr_path
    )

    # Save raw OCR text for debugging scanned pipeline
    try:
        debug_path = os.path.join(json_folder, "processing_debug_log.json")
        os.makedirs(json_folder, exist_ok=True)
        with open(debug_path, "w", encoding="utf-8") as f_debug:
            json.dump({"debug_log": full_text}, f_debug, indent=4)
        print(f"[OK] Saved scanned pipeline raw OCR text to {debug_path}")
    except Exception as ex_debug:
        print(f"Failed to write processing_debug_log.json: {ex_debug}")

    # =====================================================
    # STEP 4
    # METADATA EXTRACTION
    # =====================================================

    print("\n[4/6] Extracting metadata...")

    metadata = extract_metadata(

        full_text=full_text,

        pdf_path=pdf_path
    )

    generate_metadata_json(

        metadata=metadata,

        output_path=metadata_json_path
    )

    # =====================================================
    # STEP 5
    # STRUCTURED PARAMETERS
    # =====================================================

    print("\n[5/6] Generating structured parameters...")

    generate_structured_parameters_json(

        combined_data_path=combined_ocr_path,

        output_path=structured_json_path
    )

    # =====================================================
    # STEP 6
    # FINAL REPORT
    # =====================================================

    print("\n[6/6] Generating final report...")

    final_report = generate_final_report(

        folder_path=json_folder,

        validation_result=validation_result
    )

    print("\n" + "=" * 60)

    print("SCANNED PDF PIPELINE COMPLETED")

    print("=" * 60)

    return final_report