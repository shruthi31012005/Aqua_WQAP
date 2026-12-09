# pdf_images.py
from pdf2image import convert_from_path
from pdf2image.pdf2image import pdfinfo_from_path

import os
import gc
from src.config.config_manager import ConfigManager

config_manager = ConfigManager()


# =========================================================
# DETERMINE DPI
# =========================================================

def determine_dpi(pdf_type):

    if pdf_type == "print_to_pdfs":

        return 300

    return 200


# =========================================================
# CONVERT PDF TO IMAGES
# =========================================================

def convert_pdf_to_images(

    pdf_path,

    output_folder,

    pdf_type="print_to_pdfs",

    grayscale=True
):

    os.makedirs(

        output_folder,

        exist_ok=True
    )

    image_paths = []

    # =====================================================
    # DPI
    # =====================================================

    dpi = determine_dpi(
        pdf_type
    )

    # =====================================================
    # GET PDF INFO
    # =====================================================

    try:
        poppler_path = config_manager.get_poppler_bin_dir()
        info = pdfinfo_from_path(
            pdf_path,
            poppler_path=poppler_path
        )

        total_pages = info["Pages"]

    except Exception as e:

        print("\nFAILED TO READ PDF INFO")

        print(str(e))

        return []

    # =====================================================
    # PAGE LOOP
    # =====================================================

    for page_number in range(

        1,

        total_pages + 1
    ):

        output_path = os.path.join(

            output_folder,

            f"page_{page_number}.png"
        )

        # -------------------------------------------------
        # REUSE EXISTING IMAGE
        # -------------------------------------------------

        if os.path.exists(output_path):

            image_paths.append(output_path)

            continue

        try:

            # =============================================
            # CONVERT SINGLE PAGE
            # =============================================

            images = convert_from_path(
                pdf_path,
                dpi=dpi,
                first_page=page_number,
                last_page=page_number,
                poppler_path=config_manager.get_poppler_bin_dir()
            )

            if not images:

                continue

            image = images[0]

            # =============================================
            # GRAYSCALE
            # =============================================

            if grayscale:

                image = image.convert("L")

            # =============================================
            # SAVE IMAGE
            # =============================================

            image.save(

                output_path,

                "PNG"
            )

            image_paths.append(output_path)

            # =============================================
            # CLEAN MEMORY
            # =============================================

            del image
            del images

            gc.collect()

        except Exception as e:

            print(

                f"\nFAILED PAGE {page_number}"
            )

            print(str(e))

            gc.collect()

    return image_paths

