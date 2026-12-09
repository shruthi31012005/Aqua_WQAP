# layout_detector.py
import cv2

# ============================================
# DETECT LAYOUT
# ============================================

def detect_layout(image_path):

    image = cv2.imread(image_path)

    gray = cv2.cvtColor(

        image,

        cv2.COLOR_BGR2GRAY
    )

    thresh = cv2.threshold(

        gray,

        150,

        255,

        cv2.THRESH_BINARY_INV
    )[1]

    contours, _ = cv2.findContours(

        thresh,

        cv2.RETR_EXTERNAL,

        cv2.CHAIN_APPROX_SIMPLE
    )

    boxes = []

    for cnt in contours:

        x, y, w, h = cv2.boundingRect(cnt)

        # --------------------------------
        # IGNORE VERY SMALL REGIONS
        # --------------------------------

        if w < 400:
            continue

        if h < 120:
            continue

        # --------------------------------
        # IGNORE TINY AREA
        # --------------------------------

        area = w * h

        if area < 40000:
            continue

        boxes.append(

            (x, y, w, h)
        )

    # --------------------------------
    # SORT TOP -> BOTTOM
    # --------------------------------

    boxes = sorted(

        boxes,

        key=lambda b: b[1]
    )
    print("\nLAYOUT BOXES:")
    for box in boxes:
        print(box)
    return image, boxes

# ============================================
# EXTRACT TABLE REGIONS
# ============================================

def extract_table_regions(layout):

    filtered = []

    for (x, y, w, h) in layout:

        # --------------------------------
        # IGNORE SQUARES
        # --------------------------------

        aspect_ratio = w / h

        if 0.8 <= aspect_ratio <= 1.2:
            continue

        filtered.append(

            (x, y, w, h)
        )
    print("\nTABLE REGIONS:")
    for region in filtered:
        print(region)

    return filtered

