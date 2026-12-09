# table_ocr.py
from paddleocr import PaddleOCR

import cv2
import gc
import os
import json
import tempfile
from src.config.config_manager import ConfigManager

config_manager = ConfigManager()


# --------------------------------
# OCR MODEL
# --------------------------------

ocr_model = None

def get_ocr_model():
    global ocr_model
    if ocr_model is None:
        det_path, rec_path, cls_path = config_manager.get_ocr_model_dirs()
        
        kwargs = {
            "use_angle_cls": True,
            "lang": "en",
            "use_gpu": False,
            "show_log": False,
            "enable_mkldnn": True,
            "cpu_threads": 4
        }
        if det_path and rec_path and cls_path:
            kwargs["det_model_dir"] = det_path
            kwargs["rec_model_dir"] = rec_path
            kwargs["cls_model_dir"] = cls_path
            
        try:
            ocr_model = PaddleOCR(**kwargs)
        except Exception as e:
            print(f"[Table OCR] MKLDNN initialization failed: {e}. Retrying without MKLDNN.")
            kwargs["enable_mkldnn"] = False
            try:
                ocr_model = PaddleOCR(**kwargs)
            except Exception as e2:
                print(f"[Table OCR] RETRY FAILED: {e2}. Attempting minimal config.")
                fallback_kwargs = {
                    "use_angle_cls": True,
                    "lang": "en",
                    "use_gpu": False,
                    "show_log": False
                }
                if det_path and rec_path and cls_path:
                    fallback_kwargs["det_model_dir"] = det_path
                    fallback_kwargs["rec_model_dir"] = rec_path
                    fallback_kwargs["cls_model_dir"] = cls_path
                ocr_model = PaddleOCR(**fallback_kwargs)
    return ocr_model


# --------------------------------
# OCR CACHE PATH
# --------------------------------

def get_cache_path(image_path):

    return image_path.replace(
        ".png",
        "_ocr.json"
    )


# --------------------------------
# SAVE OCR CACHE
# --------------------------------

def save_cache(cache_path, data):

    try:

        with open(
            cache_path,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(

                data,

                f,

                ensure_ascii=False
            )

    except Exception as e:

        print("\nCACHE SAVE FAILED")
        print(e)


# --------------------------------
# LOAD OCR CACHE
# --------------------------------

def load_cache(cache_path):

    try:

        if not os.path.exists(cache_path):

            return None

        with open(
            cache_path,
            "r",
            encoding="utf-8"
        ) as f:

            return json.load(f)

    except Exception as e:

        print("\nCACHE LOAD FAILED")
        print(e)

        return None


# --------------------------------
# RUN OCR
# --------------------------------

def run_ocr(image_path):

    model = get_ocr_model()
    result = model.ocr(

        image_path,

        cls=True
    )

    # --------------------------------
    # EMPTY OCR RESULT
    # --------------------------------

    if (

        result is None

        or len(result) == 0

        or result[0] is None
    ):

        return []

    rows = []

    for line in result[0]:

        try:

            bbox = line[0]

            text = line[1][0]

            confidence = line[1][1]

            rows.append({

                "bbox": bbox,

                "text": text,

                "confidence": confidence
            })

        except Exception:

            continue

    gc.collect()
    try:
        cv2.destroyAllWindows()
    except Exception:
        pass

    return rows


# --------------------------------
# EXTRACT TABLE OCR
# --------------------------------

def extract_table_text(image_path):

    cache_path = get_cache_path(
        image_path
    )

    # --------------------------------
    # USE EXISTING OCR CACHE
    # --------------------------------

    cached = load_cache(cache_path)

    if (

        cached is not None

        and isinstance(cached, list)

        and len(cached) > 0
    ):

        print("Using Cached OCR")

        return cached

    # --------------------------------
    # FIRST OCR ATTEMPT
    # --------------------------------

    try:

        print("Running OCR")

        result = run_ocr(image_path)

        if result:

            save_cache(
                cache_path,
                result
            )

        gc.collect()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass

        return result

    except Exception as e:

        print("\nOCR FAILED -> RETRYING")

        print(image_path)

        print(e)

        gc.collect()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass

    # --------------------------------
    # SECOND ATTEMPT
    # RESIZE SMALLER IMAGE
    # --------------------------------

    try:

        image = cv2.imread(image_path)

        if image is None:

            return []

        height, width = image.shape[:2]

        # --------------------------------
        # MEMORY SAFE SCALING
        # --------------------------------

        scale = 0.5

        resized = cv2.resize(

            image,

            (

                int(width * scale),

                int(height * scale)
            )
        )

        temp_file = tempfile.NamedTemporaryFile(

            suffix=".png",

            delete=False
        )

        temp_path = temp_file.name

        temp_file.close()

        cv2.imwrite(
            temp_path,
            resized
        )

        del image
        del resized

        gc.collect()

        print("Running Retry OCR")

        result = run_ocr(temp_path)

        # --------------------------------
        # DELETE TEMP FILE
        # --------------------------------

        try:

            os.remove(temp_path)

        except Exception:

            pass

        if result:

            save_cache(
                cache_path,
                result
            )

        gc.collect()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass

        return result

    except Exception as e:

        print("\nSECOND OCR ATTEMPT FAILED")

        print(image_path)

        print(e)

        gc.collect()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass

        return []

# =========================================================
# PROCESS TABLE OCR
# =========================================================

def process_table_ocr(image_path):

    return extract_table_text(
        image_path
    )