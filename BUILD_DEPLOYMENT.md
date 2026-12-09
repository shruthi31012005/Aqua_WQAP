# WQAP Portable Build and Deployment Instructions

## Portable Build Instructions

1. Open a PowerShell terminal in the project root directory (the folder containing `app.py` and `build_wqap.py`) and run all commands from there:
   ```powershell
   .\venv310\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python build_wqap.py
   ```

2. The build script will automatically install PyInstaller if needed, compile `app.py` using `WaterQualityLIMS.spec`, and create a portable folder at `dist\AquaWQAP`.

3. Ensure the following bundled runtime folders are present in the application root before building or deploying:
   - `tesseract\tesseract.exe`
   - `tesseract\tessdata\*.traineddata`
   - `poppler\Library\bin\pdfinfo.exe`
   - `poppler\Library\bin\pdftoppm.exe`
   - `ocr_models\...` (Paddle OCR model directories)
   - `configs\*.json`
   - `templates\` (optional UI templates)
   - `assets\` (optional assets used by the application)

4. The build script will copy these folders into `dist\AquaWQAP` so the final deployment does not require global Python, Tesseract, or Poppler installs.

## Deployment Instructions

1. After build completion, copy the full `dist\AquaWQAP` directory to a USB drive or another Windows machine.

2. On the target machine, open the copied folder and run `AquaWQAP.exe`.

3. No additional installation is required as long as:
   - `tesseract\tesseract.exe` and `tesseract\tessdata` are available inside the application folder,
   - `poppler\Library\bin` is available inside the application folder,
   - the `ocr_models` directory contains the required offline model files,
   - the `configs` directory contains the app JSON configuration files.

## Troubleshooting

- If the application fails to start, open the `System Diagnostics` tab in the debug menu.
- Missing dependency details are reported during startup with clear messages.
- Ensure the portable folder is copied intact and that no runtime folder names were changed.

## Notes

- The application supports both development mode and PyInstaller packaged mode.
- When running from source, paths are resolved relative to the workspace root.
- When running from `AquaWQAP.exe`, paths are resolved relative to the executable directory.
