# report_metadata_json_generator.py
import json
import os


# =========================================================
# MERGE METADATA
# =========================================================

def merge_metadata(

    existing_report,

    metadata
):

    merged_metadata = {}

    metadata_fields = [
        "file_name",
        "file_size",
        "num_pages",
        "extraction_mode",
        
        # -------------------------------------------------
        # REPORT METADATA
        # -------------------------------------------------

        "sample_id",

        "received_date",

        "received_time",

        "report_no",

        "collection_date",

        "collection_time",

        "chem_lab_temp",

        "bio_lab_temp",

        "test_package_code"
    ]

    # =====================================================
    # FIELD LOOP
    # =====================================================

    for field in metadata_fields:

        existing_value = existing_report.get(field)

        new_value = metadata.get(field)

        # -------------------------------------------------
        # PREFER NEWLY EXTRACTED VALUE WHEN AVAILABLE
        # -------------------------------------------------

        if new_value is None or (
            isinstance(new_value, str)
            and not new_value.strip()
        ) or (isinstance(new_value, str) and new_value.strip().lower() == "null"):
            merged_metadata[field] = existing_value
        else:
            merged_metadata[field] = new_value

    return merged_metadata


# =========================================================
# GENERATE METADATA JSON
# =========================================================

def generate_metadata_json(

    metadata,

    output_path
):

    print("\n" + "=" * 60)

    print("GENERATING METADATA JSON")

    print("=" * 60)

    # =====================================================
    # LOAD EXISTING JSON
    # =====================================================

    existing_report = {}

    if os.path.exists(output_path):

        try:

            with open(

                output_path,

                "r",

                encoding="utf-8"
            ) as f:

                existing_report = json.load(f)

            print("\nEXISTING JSON FOUND")

            print("MERGING METADATA")

        except Exception as e:

            print("\nFAILED TO LOAD EXISTING JSON")

            print(str(e))

            existing_report = {}

    # =====================================================
    # MERGE METADATA
    # =====================================================

    merged_metadata = merge_metadata(

        existing_report,

        metadata
    )

    # =====================================================
    # FINAL METADATA REPORT
    # =====================================================

    metadata_report = {

        
        "File Name":

                merged_metadata.get("file_name"),
        "File Size":   
            merged_metadata.get("file_size"),
                
        "Extraction Mode":

                merged_metadata.get(
                    "extraction_mode"
                ),
                
        "Pages":

                merged_metadata.get(
                    "num_pages"
                ),
        # -------------------------------------------------
        # REPORT METADATA
        # -------------------------------------------------

        "sample_id":

            merged_metadata.get("sample_id"),
        
        "received_date":

            merged_metadata.get(
                "received_date"
            ),

        "received_time":

            merged_metadata.get(
                "received_time"
            ),

        "report_no":

            merged_metadata.get("report_no"),

        "collection_date":

            merged_metadata.get(
                "collection_date"
            ),

        "collection_time":

            merged_metadata.get(
                "collection_time"
            ),

        "chem_lab_temp":

            merged_metadata.get(
                "chem_lab_temp"
            ),

        "bio_lab_temp":

            merged_metadata.get(
                "bio_lab_temp"
            ),

        "test_package_code":

            merged_metadata.get(
                "test_package_code"
            )
    }

    # =====================================================
    # CREATE OUTPUT DIRECTORY
    # =====================================================

    output_dir = os.path.dirname(
        output_path
    )

    os.makedirs(

        output_dir,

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

            metadata_report,

            f,

            indent=4,

            ensure_ascii=False
        )

    # =====================================================
    # SUCCESS LOGS
    # =====================================================

    print("\nMETADATA JSON SAVED SUCCESSFULLY")

    print(

        "OUTPUT PATH:",

        os.path.abspath(output_path)
    )

    print("\nTOTAL METADATA FIELDS:")

    print(len(metadata_report))

    return metadata_report
