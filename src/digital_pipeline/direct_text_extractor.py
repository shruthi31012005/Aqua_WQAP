# direct_text_extractor.py
import fitz


# =========================================================
# CLEAN TEXT
# =========================================================

def clean_text(text):

    if text is None:

        return ""

    text = str(text)

    # -----------------------------------------------------
    # REMOVE EXTRA SPACES
    # -----------------------------------------------------

    text = " ".join(

        text.split()
    )

    return text.strip()


# =========================================================
# EXTRACT TEXT FROM PAGE
# =========================================================

def extract_page_text(page):

    try:

        text = page.get_text()

        return clean_text(text)

    except Exception as e:

        print("\nPAGE TEXT EXTRACTION FAILED")

        print(str(e))

        return ""


# =========================================================
# EXTRACT TEXT FROM PDF
# =========================================================

def extract_text_from_pdf(pdf_path):

    full_text = ""

    try:

        doc = fitz.open(pdf_path)

        total_pages = len(doc)

        print(

            f"\nREADING {total_pages} PAGES"
        )

        for page_number in range(total_pages):

            try:

                page = doc[page_number]

                page_text = extract_page_text(
                    page
                )

                if page_text:

                    full_text += (
                        page_text + "\n"
                    )

            except Exception as e:

                print(

                    f"\nFAILED PAGE "
                    f"{page_number + 1}"
                )

                print(str(e))

                continue

        doc.close()

        print("\nDIRECT TEXT EXTRACTION COMPLETED")

        return full_text

    except Exception as e:

        print("\nPDF TEXT EXTRACTION FAILED")

        print(str(e))

        return ""