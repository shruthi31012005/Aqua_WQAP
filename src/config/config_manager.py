# src/config/config_manager.py
import os
import json
import threading

class ConfigManager:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if not cls._instance:
                cls._instance = super(ConfigManager, cls).__new__(cls, *args, **kwargs)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._lock = threading.Lock()
        import sys
        if getattr(sys, 'frozen', False):
            self.base_dir = os.path.dirname(sys.executable)
        else:
            self.base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.configs_dir = os.path.join(self.base_dir, "configs")
        os.makedirs(self.configs_dir, exist_ok=True)
        self.version_file = os.path.join(self.base_dir, "version.txt")
        self._cache = {}
        self.load_all_configs()
        self._initialized = True

    def is_frozen(self) -> bool:
        import sys
        return getattr(sys, 'frozen', False)

    def get_path(self, *relative_parts: str) -> str:
        return os.path.abspath(os.path.join(self.base_dir, *relative_parts))

    def get_config_path(self, filename: str) -> str:
        if not filename.endswith(".json"):
            filename += ".json"
        return os.path.join(self.configs_dir, filename)

    def load_all_configs(self):
        with self._lock:
            if not os.path.exists(self.configs_dir):
                return
            for f in os.listdir(self.configs_dir):
                if f.endswith(".json"):
                    config_name = f[:-5]  # strip .json
                    self._load_config_unlocked(config_name)

    def _load_config_unlocked(self, name: str):
        path = self.get_config_path(name)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    self._cache[name] = json.load(f)
            except Exception as e:
                print(f"Error loading config {name}: {e}")
                self._cache[name] = self.get_defaults(name)
        else:
            self._cache[name] = self.get_defaults(name)
            # Save default to file
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(self._cache[name], f, indent=4)
            except Exception as e:
                print(f"Error writing default config {name}: {e}")

    def get_defaults(self, name: str) -> dict:
        defaults = {
            "paths": {
                "uploads_dir": "data/input_pdfs",
                "true_pdf_dir": "data/valid_pdfs",
                "false_pdf_dir": "data/false_pdfs",
                "excel_report_path": "reports/master_reports/MasterWaterQualityReport.xlsx",
                "process_array_path": "reports/pdf_metadata/ProcessedFileMetadata_Master.xlsx"
            },
            "performance_config": {
                "batch_size": 5,
                "max_workers": 2,
                "ocr_threads": 4,
                "timeout": 120,
                "retry_count": 3,
                "memory_threshold": 80,
                "cpu_mode": "multiprocess",
                "smart_resume_processing": True
            },
            "pipelines": {
                "digital_pipeline": True,
                "scanned_pipeline": True
            },
            "ui_config": {
                "window_title": "Water Quality Analysis Laboratory Platform",
                "default_user": "LAB-TECH-01"
            }
        }
        return defaults.get(name, {})

    def get_config(self, name: str) -> dict:
        with self._lock:
            if name not in self._cache:
                self._load_config_unlocked(name)
            # Return a copy to prevent direct mutation of cache without saving
            return dict(self._cache.get(name, {}))

    def get_val(self, name: str, key: str, default=None):
        config = self.get_config(name)
        if name == "performance_config":
            aliases = {
                "ocr_thread_count": "ocr_threads",
                "max_retries": "retry_count",
                "timeout_sec": "timeout",
                "ocr_cache_enabled": "smart_resume_processing",
                "memory_threshold_percent": "memory_threshold",
                "max_workers": "max_workers"
            }
            if key in aliases:
                target_key = aliases[key]
                if target_key in config:
                    return config[target_key]
        return config.get(key, default)

    def set_val(self, name: str, key: str, value):
        with self._lock:
            if name not in self._cache:
                self._load_config_unlocked(name)
            if name == "performance_config":
                aliases = {
                    "ocr_thread_count": "ocr_threads",
                    "max_retries": "retry_count",
                    "timeout_sec": "timeout",
                    "ocr_cache_enabled": "smart_resume_processing",
                    "memory_threshold_percent": "memory_threshold",
                    "max_workers": "max_workers"
                }
                if key in aliases:
                    self._cache[name][aliases[key]] = value
            self._cache[name][key] = value

    def save_config(self, name: str) -> bool:
        with self._lock:
            if name not in self._cache:
                return False
            path = self.get_config_path(name)
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(self._cache[name], f, indent=4)
                return True
            except Exception as e:
                print(f"Error saving config {name}: {e}")
                return False

    def get_application_version(self) -> str:
        if os.path.exists(self.version_file):
            try:
                with open(self.version_file, "r", encoding="utf-8") as f:
                    version_raw = f.read().strip()
                    if version_raw:
                        return version_raw
            except Exception:
                pass
        return "1.0.0"

    def get_tesseract_executable(self) -> str:
        return self.get_path("tesseract", "tesseract.exe")

    def get_tessdata_dir(self) -> str:
        return self.get_path("tesseract", "tessdata")

    def get_poppler_bin_dir(self) -> str:
        return self.get_path("poppler", "Library", "bin")

    def get_ocr_model_dirs(self):
        return (
            self.get_path("ocr_models", "det", "en", "en_PP-OCRv3_det_infer"),
            self.get_path("ocr_models", "rec", "en", "en_PP-OCRv4_rec_infer"),
            self.get_path("ocr_models", "cls", "ch_ppocr_mobile_v2.0_cls_infer")
        )

    def get_required_config_files(self):
        return [
            self.get_path("configs", filename)
            for filename in [
                "dashboard.json",
                "labels.json",
                "ocr_settings.json",
                "parameters.json",
                "paths.json",
                "performance_config.json",
                "pipelines.json",
                "report_config.json",
                "report_types.json",
                "reports.json",
                "thresholds.json",
                "ui_config.json",
                "workflows.json"
            ]
        ]

    def configure_tesseract(self):
        tesseract_exe = self.get_tesseract_executable()
        tessdata_dir = self.get_tessdata_dir()
        if os.path.exists(tesseract_exe):
            try:
                import pytesseract
                pytesseract.pytesseract.tesseract_cmd = tesseract_exe
            except Exception:
                pass
        if os.path.isdir(tessdata_dir):
            os.environ["TESSDATA_PREFIX"] = tessdata_dir
        return os.path.exists(tesseract_exe) and os.path.isdir(tessdata_dir)

    def validate_startup_dependencies(self):
        missing = []
        status = {
            "tesseract_executable": self.get_tesseract_executable(),
            "tessdata_dir": self.get_tessdata_dir(),
            "poppler_bin_dir": self.get_poppler_bin_dir(),
            "models": [],
            "config_files": [],
            "all_valid": True
        }

        if not os.path.isfile(status["tesseract_executable"]):
            status["all_valid"] = False
            missing.append(f"Missing Tesseract executable: {status['tesseract_executable']}")

        if not os.path.isdir(status["tessdata_dir"]):
            status["all_valid"] = False
            missing.append(f"Missing Tesseract tessdata directory: {status['tessdata_dir']}")

        if not os.path.isdir(status["poppler_bin_dir"]):
            status["all_valid"] = False
            missing.append(f"Missing Poppler binaries: {status['poppler_bin_dir']}")
        else:
            expected_bin = os.path.join(status["poppler_bin_dir"], "pdfinfo.exe")
            if not os.path.isfile(expected_bin):
                status["all_valid"] = False
                missing.append(f"Missing Poppler executable pdfinfo.exe in {status['poppler_bin_dir']}")

        model_dirs = self.get_ocr_model_dirs()
        for model_dir in model_dirs:
            model_status = {
                "path": model_dir,
                "valid": True,
                "missing_files": []
            }
            for model_file in ["inference.pdiparams", "inference.pdmodel"]:
                full_path = os.path.join(model_dir, model_file)
                if not os.path.isfile(full_path):
                    model_status["valid"] = False
                    model_status["missing_files"].append(model_file)
            status["models"].append(model_status)
            if not model_status["valid"]:
                status["all_valid"] = False
                missing.append(f"Missing OCR model files in {model_dir}: {', '.join(model_status['missing_files'])}")

        for config_path in self.get_required_config_files():
            if not os.path.isfile(config_path):
                status["config_files"].append(config_path)
                status["all_valid"] = False
                missing.append(f"Missing config file: {config_path}")

        status["missing"] = missing
        status["application_version"] = self.get_application_version()
        return status
