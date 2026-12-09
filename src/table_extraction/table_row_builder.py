# row_constructor.py
import statistics


# --------------------------------
# SAFE Y EXTRACTION
# --------------------------------

def get_y(item):

    try:

        return item["bbox"][0][1]

    except Exception:

        return 0


# --------------------------------
# SAFE X EXTRACTION
# --------------------------------

def get_x(item):

    try:

        return item["bbox"][0][0]

    except Exception:

        return 0


# --------------------------------
# GROUP OCR INTO ROWS
# --------------------------------

def group_rows(

    ocr_results,

    y_threshold=None
):

    if not ocr_results:

        return []

    # --------------------------------
    # SORT TOP -> BOTTOM
    # --------------------------------

    ocr_results = sorted(

        ocr_results,

        key=get_y
    )

    # --------------------------------
    # DYNAMIC Y THRESHOLD
    # --------------------------------

    if y_threshold is None:

        y_values = [

            get_y(item)

            for item in ocr_results
        ]

        diffs = []

        for i in range(

            1,

            len(y_values)
        ):

            diff = abs(

                y_values[i]

                - y_values[i - 1]
            )

            if diff > 0:

                diffs.append(diff)

        if diffs:

            median_diff = statistics.median(diffs)

            y_threshold = max(

                15,

                min(
                    35,
                    int(median_diff * 0.8)
                )
            )

        else:

            y_threshold = 25

    rows = []

    current_row = []

    current_y = None

    # --------------------------------
    # BUILD ROWS
    # --------------------------------

    for item in ocr_results:

        try:

            y = get_y(item)

            # --------------------------------
            # START FIRST ROW
            # --------------------------------

            if current_y is None:

                current_row.append(item)

                current_y = y

            # --------------------------------
            # SAME ROW
            # --------------------------------

            elif abs(y - current_y) <= y_threshold:

                current_row.append(item)

            # --------------------------------
            # NEW ROW
            # --------------------------------

            else:

                if current_row:

                    rows.append(

                        sorted(

                            current_row,

                            key=get_x
                        )
                    )

                current_row = [item]

                current_y = y

        except Exception:

            continue

    # --------------------------------
    # LAST ROW
    # --------------------------------

    if current_row:

        rows.append(

            sorted(

                current_row,

                key=get_x
            )
        )

    # --------------------------------
    # REMOVE EMPTY/NOISY ROWS
    # --------------------------------

    cleaned_rows = []

    for row in rows:

        valid_items = []

        for item in row:

            text = item.get(

                "text",

                ""
            ).strip()

            if text:

                valid_items.append(item)

        if len(valid_items) > 0:

            cleaned_rows.append(valid_items)

    return cleaned_rows

