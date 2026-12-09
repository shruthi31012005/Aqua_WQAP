# digital_pdf_processor.py
import os
import json
import gc
import traceback

from src.digital_pipeline.direct_text_extractor import (
    extract_text_from_pdf
)

from src.digital_pipeline.direct_table_extractor import (
    extract_tables_from_pdf
)

from src.digital_pipeline.table_standardizer import (
    standardize_tables
)

from src.digital_pipeline.digital_metadata_extractor import (
    extract_digital_metadata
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
# PROCESS DIGITAL PDF
# =========================================================

def process_digital_pdf(

    pdf_path,

    validation_result=None
):

    print("\n" + "=" * 60)

    print("STARTING SAVED PDF PIPELINE")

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
    # OUTPUT FOLDER
    # =====================================================

    json_folder = os.path.join(

        "processed_data/json",

        file_name
    )

    os.makedirs(

        json_folder,

        exist_ok=True
    )

    # =====================================================
    # OUTPUT FILES
    # =====================================================

    direct_text_path = os.path.join(

        json_folder,

        "extracted_text.json"
    )

    direct_tables_path = os.path.join(

        json_folder,

        "extracted_tables.json"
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
    # STEP 1
    # DIRECT TEXT EXTRACTION
    # =====================================================

    print("\n[1/5] Extracting direct text...")

    try:

        full_text = extract_text_from_pdf(
            pdf_path
        )

        with open(

            direct_text_path,

            "w",

            encoding="utf-8"
        ) as f:

            json.dump({"extracted_text": full_text}, f, indent=4)

        print("[OK] Direct text extracted")

    except Exception as e:

        print("\nDIRECT TEXT EXTRACTION FAILED")

        print(str(e))

        traceback.print_exc()

        return None

    # =====================================================
    # STEP 2
    # DIRECT TABLE EXTRACTION
    # =====================================================

    print("\n[2/5] Extracting direct tables...")

    try:

        raw_tables = extract_tables_from_pdf(
            pdf_path
        )

        print(

            f"RAW TABLES FOUND: "
            f"{len(raw_tables)}"
        )

    except Exception as e:

        print("\nDIRECT TABLE EXTRACTION FAILED")

        print(str(e))

        traceback.print_exc()

        return None

    # =====================================================
    # STEP 3
    # STANDARDIZE TABLES
    # =====================================================

    print("\n[3/5] Standardizing tables...")

    try:

        standardized_tables = standardize_tables(
            raw_tables
        )

        with open(

            direct_tables_path,

            "w",

            encoding="utf-8"
        ) as f:

            json.dump(

                standardized_tables,

                f,

                indent=4,

                ensure_ascii=False
            )

        print(

            f"[OK] STANDARDIZED "
            f"{len(standardized_tables)} TABLES"
        )

    except Exception as e:

        print("\nTABLE STANDARDIZATION FAILED")

        print(str(e))

        traceback.print_exc()

        return None

    # =====================================================
    # STEP 4
    # DIGITAL METADATA EXTRACTION
    # =====================================================

    print("\n[4/5] Extracting metadata...")

    try:

        metadata = extract_digital_metadata(
            full_text,
            pdf_path
        )

        generate_metadata_json(

            metadata=metadata,

            output_path=metadata_json_path
        )

        print("[OK] Metadata extracted")

    except Exception as e:

        print("\nMETADATA EXTRACTION FAILED")

        print(str(e))

        traceback.print_exc()

        return None

    # =====================================================
    # STEP 5
    # STRUCTURED PARAMETERS
    # =====================================================

    print("\n[5/5] Generating structured parameters...")

    try:

        generate_structured_parameters_json(

            combined_data_path=
            direct_tables_path,

            output_path=
            structured_json_path
        )

        print("[OK] Structured parameters generated")

    except Exception as e:

        print("\nSTRUCTURED PARAMETER GENERATION FAILED")

        print(str(e))

        traceback.print_exc()

        return None

    # =====================================================
    # FINAL REPORT
    # =====================================================

    print("\nGENERATING FINAL REPORT...")

    try:

        final_report = generate_final_report(

            folder_path=
            json_folder,

            validation_result=
            validation_result
        )

        print("[OK] Final report generated")

    except Exception as e:

        print("\nFINAL REPORT GENERATION FAILED")

        print(str(e))

        traceback.print_exc()

        return None

    # =====================================================
    # MEMORY CLEANUP
    # =====================================================

    gc.collect()

    print("\n" + "=" * 60)

    print("SAVED PDF PIPELINE COMPLETED")

    print("=" * 60)

    return final_report