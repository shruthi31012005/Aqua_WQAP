# preprocess.py
import cv2
import gc


# --------------------------------
# PREPROCESS IMAGE
# --------------------------------

def preprocess_image(image_path):

    image = cv2.imread(image_path)

    if image is None:

        print("\nFAILED TO READ IMAGE")
        print(image_path)

        return None

    try:

        # --------------------------------
        # GRAYSCALE
        # --------------------------------

        gray = cv2.cvtColor(

            image,

            cv2.COLOR_BGR2GRAY
        )

        # --------------------------------
        # CONTRAST ENHANCEMENT
        # --------------------------------

        clahe = cv2.createCLAHE(

            clipLimit=2.0,

            tileGridSize=(8, 8)
        )

        contrast = clahe.apply(gray)

        # --------------------------------
        # DENOISE
        # --------------------------------

        denoised = cv2.fastNlMeansDenoising(

            contrast,

            None,

            10,

            7,

            21
        )

        # --------------------------------
        # ADAPTIVE THRESHOLD
        # --------------------------------

        thresh = cv2.adaptiveThreshold(

            denoised,

            255,

            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,

            cv2.THRESH_BINARY,

            15,

            5
        )

        # --------------------------------
        # MORPHOLOGY CLEANUP
        # --------------------------------

        kernel = cv2.getStructuringElement(

            cv2.MORPH_RECT,

            (2, 2)
        )

        cleaned = cv2.morphologyEx(

            thresh,

            cv2.MORPH_OPEN,

            kernel
        )

        # --------------------------------
        # MEMORY CLEANUP
        # --------------------------------

        del image
        del gray
        del contrast
        del denoised
        del thresh

        gc.collect()

        return cleaned

    except Exception as e:

        print("\nPREPROCESS FAILED")
        print(e)

        gc.collect()

        return None

