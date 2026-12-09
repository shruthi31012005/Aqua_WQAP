from paddleocr import PaddleOCR

import gc
import cv2
import os
import sys
from src.config.config_manager import ConfigManager

config_manager = ConfigManager()


# =========================================================
# GET LOCAL OCR MODEL PATHS
# =========================================================

def get_ocr_model_paths():
    """
    Dynamically resolves the path to the offline ocr_models folder.
    Uses centralized ConfigManager path resolution.
    """
    det_path, rec_path, cls_path = config_manager.get_ocr_model_dirs()
    if (
        os.path.isfile(os.path.join(det_path, "inference.pdiparams")) and
        os.path.isfile(os.path.join(det_path, "inference.pdmodel")) and
        os.path.isfile(os.path.join(rec_path, "inference.pdiparams")) and
        os.path.isfile(os.path.join(rec_path, "inference.pdmodel")) and
        os.path.isfile(os.path.join(cls_path, "inference.pdiparams")) and
        os.path.isfile(os.path.join(cls_path, "inference.pdmodel"))
    ):
        return det_path, rec_path, cls_path

    print(f"[OCR] Warning: Local offline models not found at {config_manager.get_path('ocr_models')}. Falling back to default download behavior.")
    return None, None, None


# =========================================================
# INITIALIZE OCR MODEL
# =========================================================


ocr_model = None

def get_ocr_model():
    global ocr_model
    if ocr_model is None:
        config_manager.configure_tesseract()
        det_path, rec_path, cls_path = get_ocr_model_paths()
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
            print(f"[OCR] MKLDNN initialization failed: {e}. Retrying without MKLDNN.")
            kwargs["enable_mkldnn"] = False
            try:
                ocr_model = PaddleOCR(**kwargs)
            except Exception as e2:
                print(f"[OCR] RETRY FAILED: {e2}. Attempting minimal config.")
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


# =========================================================
# RUN RAW OCR
# =========================================================

import time

ocr_time_accumulator = 0.0

def reset_ocr_time():
    global ocr_time_accumulator
    ocr_time_accumulator = 0.0

def get_accumulated_ocr_time():
    global ocr_time_accumulator
    return ocr_time_accumulator

def run_paddle_ocr(
    image_path,
    classify_angle=True
):
    global ocr_time_accumulator
    t_start = time.time()
    try:
        model = get_ocr_model()
        result = model.ocr(
            image_path,
            cls=classify_angle
        )

        # =================================================
        # EMPTY RESULT
        # =================================================

        if (
            result is None
            or len(result) == 0
            or result[0] is None
        ):
            return []

        extracted = []

        # =================================================
        # EXTRACT OCR ITEMS
        # =================================================

        for line in result[0]:
            try:
                bbox = line[0]
                text = line[1][0]
                extracted.append({
                    "bbox": bbox,
                    "text": text
                })
            except Exception:
                continue

        gc.collect()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass
        ocr_time_accumulator += time.time() - t_start
        return extracted

    except Exception as e:
        print("\nPADDLE OCR FAILED")
        print(str(e))
        gc.collect()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass
        ocr_time_accumulator += time.time() - t_start
        return []


# =========================================================
# EXTRACT PLAIN TEXT
# =========================================================

def extract_plain_text(image_path):

    rows = run_paddle_ocr(
        image_path
    )

    if not rows:

        return ""

    text_output = []

    for row in rows:

        text = row.get(

            "text",

            ""
        ).strip()

        if text:

            text_output.append(text)

    return "\n".join(text_output)








