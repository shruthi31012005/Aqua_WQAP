# direct_table_extractor.py
import pdfplumber


# =========================================================
# CLEAN CELL
# =========================================================

def clean_cell(cell):

    if cell is None:

        return ""

    cell = str(cell)

    # -----------------------------------------------------
    # REMOVE NEWLINES
    # -----------------------------------------------------

    cell = cell.replace(

        "\n",

        " "
    )

    # -----------------------------------------------------
    # REMOVE EXTRA SPACES
    # -----------------------------------------------------

    cell = " ".join(

        cell.split()
    )

    return cell.strip()


# =========================================================
# CLEAN ROW
# =========================================================

def clean_row(row):

    if row is None:

        return []

    cleaned = []

    for cell in row:

        cleaned.append(

            clean_cell(cell)
        )

    return cleaned


# =========================================================
# EMPTY ROW CHECK
# =========================================================

def is_empty_row(row):

    if not row:

        return True

    for cell in row:

        if str(cell).strip():

            return False

    return True


# =========================================================
# EXTRACT TABLES FROM PDF
# =========================================================

def extract_tables_from_pdf(pdf_path):

    extracted_tables = []

    try:

        with pdfplumber.open(pdf_path) as pdf:

            total_pages = len(pdf.pages)

            print(

                f"\nREADING TABLES FROM "
                f"{total_pages} PAGES"
            )

            # =================================================
            # PAGE LOOP
            # =================================================

            for page_index, page in enumerate(pdf.pages):

                try:

                    tables = page.extract_tables()

                    if not tables:

                        continue

                    # =========================================
                    # TABLE LOOP
                    # =========================================

                    for table_index, table in enumerate(tables):

                        if not table:

                            continue

                        cleaned_table = []

                        # =====================================
                        # ROW LOOP
                        # =====================================

                        for row in table:

                            cleaned_row = clean_row(
                                row
                            )

                            # ---------------------------------
                            # SKIP EMPTY ROWS
                            # ---------------------------------

                            if is_empty_row(
                                cleaned_row
                            ):

                                continue

                            cleaned_table.append(
                                cleaned_row
                            )

                        # =====================================
                        # EMPTY TABLE
                        # =====================================

                        if len(cleaned_table) == 0:

                            continue

                        extracted_tables.append({

                            "page_number":
                                page_index + 1,

                            "table_number":
                                table_index + 1,

                            "table_data":
                                cleaned_table
                        })

                except Exception as e:

                    print(

                        f"\nFAILED PAGE "
                        f"{page_index + 1}"
                    )

                    print(str(e))

                    continue

        print(

            f"\nTOTAL TABLES EXTRACTED: "
            f"{len(extracted_tables)}"
        )

        return extracted_tables

    except Exception as e:

        print("\nDIRECT TABLE EXTRACTION FAILED")

        print(str(e))

        return []