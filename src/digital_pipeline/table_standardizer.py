# table_standardizer.py

# =========================================================
# TABLE STANDARDIZER
# =========================================================


# =========================================================
# CLEAN CELL
# =========================================================

def clean_cell(cell):

    if cell is None:

        return ""

    # -----------------------------------------------------
    # CONVERT TO STRING
    # -----------------------------------------------------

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
# CHECK EMPTY ROW
# =========================================================

def is_empty_row(row):

    if not row:

        return True

    for cell in row:

        if str(cell).strip():

            return False

    return True


# =========================================================
# STANDARDIZE SINGLE TABLE
# =========================================================

def standardize_single_table(table):

    page_number = table.get(

        "page_number",

        0
    )

    table_number = table.get(

        "table_number",

        0
    )

    table_data = table.get(

        "table_data",

        []
    )

    cleaned_table = []

    # -----------------------------------------------------
    # CLEAN EACH ROW
    # -----------------------------------------------------

    for row in table_data:

        cleaned_row = clean_row(row)

        # -------------------------------------------------
        # SKIP EMPTY ROWS
        # -------------------------------------------------

        if is_empty_row(cleaned_row):

            continue

        cleaned_table.append(
            cleaned_row
        )

    # -----------------------------------------------------
    # EMPTY TABLE
    # -----------------------------------------------------

    if len(cleaned_table) == 0:

        return None

    return {

        "page_number":
            page_number,

        "table_number":
            table_number,

        "table_data":
            cleaned_table
    }


# =========================================================
# STANDARDIZE TABLES
# =========================================================

def standardize_tables(raw_tables):

    standardized_tables = []

    if not raw_tables:

        return standardized_tables

    for table in raw_tables:

        try:

            standardized = (
                standardize_single_table(
                    table
                )
            )

            if standardized is None:

                continue

            standardized_tables.append(
                standardized
            )

        except Exception as e:

            print("\nTABLE STANDARDIZATION FAILED")

            print(str(e))

            continue

    print(

        f"\nSTANDARDIZED "
        f"{len(standardized_tables)} TABLES"
    )

    return standardized_tables