# table_cropper.py
import cv2
import os
import gc


# --------------------------------
# CROP TABLES
# --------------------------------

def crop_tables(

    image_path,

    tables,

    output_dir
):

    os.makedirs(

        output_dir,

        exist_ok=True
    )

    image = cv2.imread(image_path)

    if image is None:

        print("\nFAILED TO READ IMAGE")
        print(image_path)

        return []

    image_height, image_width = image.shape[:2]

    cropped_paths = []

    # --------------------------------
    # PAGE NAME
    # --------------------------------

    base_name = os.path.splitext(
        os.path.basename(image_path)
    )[0]

    # --------------------------------
    # PROCESS TABLES
    # --------------------------------

    for i, table in enumerate(tables):

        try:

            x, y, w, h = table

            # --------------------------------
            # SAFE BOUNDARIES
            # --------------------------------

            x = max(0, x)
            y = max(0, y)

            w = min(w, image_width - x)
            h = min(h, image_height - y)

            # --------------------------------
            # IGNORE INVALID TABLES
            # --------------------------------

            if w <= 0 or h <= 0:

                continue
            print(
                f"Crop Candidate -> "
                f"x={x}, y={y}, w={w}, h={h}"
            )

            if w < 200 or h < 80:
                print("Skipping small region")
                continue

            output_path = os.path.join(

                output_dir,

                f"{base_name}_table_{i+1}.png"
            )

            # --------------------------------
            # REUSE EXISTING TABLE
            # --------------------------------

            if os.path.exists(output_path):

                print(
                    f"Using Existing Table -> "
                    f"{os.path.basename(output_path)}"
                )

                cropped_paths.append(output_path)

                continue

            # --------------------------------
            # CROP TABLE
            # --------------------------------

            cropped = image[
                y:y+h,
                x:x+w
            ]

            if cropped is None:

                continue

            if cropped.size == 0:

                continue

            cv2.imwrite(

                output_path,

                cropped
            )

            cropped_paths.append(output_path)

            print(f"Saved: {output_path}")

            del cropped

            gc.collect()

        except Exception as e:

            print("\nTABLE CROP FAILED")
            print(e)

            gc.collect()

            continue

    del image

    gc.collect()

    return cropped_paths