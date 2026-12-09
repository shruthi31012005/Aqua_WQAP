# build_wqap.py
import os
import shutil
import subprocess
import sys

def main():
    print("==================================================================")
    print("Water Quality WQAP Standalone Packaging Builder")
    print("==================================================================")
    
    # 1. Check for PyInstaller
    try:
        import PyInstaller
        print(f"Found PyInstaller Version: {PyInstaller.__version__}")
    except ImportError:
        print("PyInstaller is not installed in the active environment.")
        print("Running: pip install pyinstaller...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)

    # 2. Trigger PyInstaller build
    print("\nTriggering PyInstaller compilation using WaterQualityLIMS.spec...")
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "WaterQualityLIMS.spec"
    ]
    
    try:
        subprocess.run(cmd, check=True)
        print("PyInstaller compilation finished successfully!")
    except subprocess.CalledProcessError as e:
        print(f"PyInstaller compilation failed: {e}")
        sys.exit(1)
        
    # 3. Setup standalone dependencies in dist directory
    dist_dir = os.path.join("dist", "AquaWQAP")
    print(f"\nInjecting local database and JSON configurations into '{dist_dir}'...")
    
    # Target folders to copy
    folders_to_copy = ["configs", "data", "ocr_models", "models", "tesseract", "poppler", "templates", "assets"]
    
    for folder in folders_to_copy:
        src = folder
        dest = os.path.join(dist_dir, folder)
        if os.path.exists(src):
            try:
                # Remove if dest folder already exists to prevent merge errors
                if os.path.exists(dest):
                    shutil.rmtree(dest)
                shutil.copytree(src, dest, ignore=shutil.ignore_patterns("*.pdf", "*.xlsx", "*.log", "__pycache__", "false_pdf*"))
                print(f"  - Copied folder: {folder}/ -> {dest}/")
            except Exception as e:
                print(f"  - Warning: Failed to copy {folder}: {e}")
        else:
            os.makedirs(dest, exist_ok=True)
            print(f"  - Created empty folder: {dest}/")
            
    # Clean up any legacy obsolete directories if they exist in dist/AquaLIMS
    legacy_folders = ["generated_reports", "logs", "garbage_collection"]
    for folder in legacy_folders:
        legacy_path = os.path.join(dist_dir, folder)
        if os.path.exists(legacy_path):
            try:
                shutil.rmtree(legacy_path)
                print(f"  - Cleaned up legacy folder: {folder}/")
            except Exception as e:
                print(f"  - Warning: Failed to clean up legacy folder {folder}: {e}")

    # 4. Copy User Guide & README documents
    for doc in ["Application_User_Guide.txt", "README.md"]:
        doc_src = doc
        doc_dest = os.path.join(dist_dir, doc)
        if os.path.exists(doc_src):
            try:
                shutil.copy2(doc_src, doc_dest)
                print(f"  - Copied document: {doc} -> {doc_dest}")
            except Exception as e:
                print(f"  - Warning: Failed to copy document {doc}: {e}")

    # 5. Clean and initialize SQLite database in the dist folder
    db_dest = os.path.join(dist_dir, "data", "laboratory.db")
    if os.path.exists(db_dest):
        try:
            import sqlite3
            conn = sqlite3.connect(db_dest)
            cursor = conn.cursor()
            tables_to_clear = [
                "processing_history", "report_metadata", "extracted_parameters",
                "application_logs", "file_performance", "batch_performance",
                "audit_logs", "processing_sessions", "system_performance",
                "duplicate_files", "notifications"
            ]
            for table in tables_to_clear:
                cursor.execute(f"DELETE FROM {table}")
            conn.commit()
            conn.close()
            print("  - Cleaned and initialized local laboratory database for fresh install.")
        except Exception as e:
            print(f"  - Warning: Failed to initialize database in dist: {e}")

    # Create empty folders that pipelines expect
    empty_folders = [
        "processed_data/json",
        "processed_data/tables",
        "processed_data/images",
        "processed_data/preprocessed",
        "processed_data/logs/processing_logs",
        "processed_data/garbage_collection",
        "reports/master_reports",
        "reports/custom_reports",
        "reports/pdf_metadata",
        "reports/performance/pdf_processing",
        "reports/performance/batch_processing",
        "data/input_pdfs",
        "data/valid_pdfs/save_as_pdfs",
        "data/valid_pdfs/print_to_pdfs",
        "data/false_pdfs",
        "data/duplicate_pdfs"
    ]
    for folder in empty_folders:
        dest = os.path.join(dist_dir, folder)
        os.makedirs(dest, exist_ok=True)
        print(f"  - Created empty WQAP folder: {dest}/")
        
    print("\n==================================================================")
    print("WQAP APPLICATION SUCCESSFULLY COMPILED!")
    print(f"Location: {os.path.abspath(dist_dir)}")
    print("==================================================================")

if __name__ == "__main__":
    main()
