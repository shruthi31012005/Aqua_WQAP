# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_all, copy_metadata

datas = []
binaries = []
hiddenimports = [
    'customtkinter',
    'cv2',
    'numpy',
    'pandas',
    'openpyxl',
    'PIL',
    'pdfplumber',
    'fitz',
    'sqlite3',
    'psutil',
    'pyclipper',
    'shapely',
    'imgaug',
    'imghdr',
    'decorator',
    'astor',
    'opt_einsum',
    'protobuf',
    'httpx',
    'attrdict',
    'fire',
    'rapidfuzz',
    'visualdl',
    'pdf2docx',
    'premailer',
    'bs4'
]

# 1. Collect all resources for paddle, paddleocr, and Cython dynamically
for pkg in ['paddle', 'paddleocr', 'Cython']:
    tmp_datas, tmp_binaries, tmp_hidden = collect_all(pkg)
    datas.extend(tmp_datas)
    binaries.extend(tmp_binaries)
    hiddenimports.extend(tmp_hidden)

# 1.5. Collect package metadata for libraries that require runtime metadata lookups
for pkg in ['imageio', 'imgaug', 'paddleocr', 'tqdm']:
    try:
        datas.extend(copy_metadata(pkg))
    except Exception as e:
        print(f"Could not copy metadata for {pkg}: {e}")

# 2. Include local runtime resources for portable deployment

def add_tree(src_dir, target_dir):
    """Recursively add files from a local directory to the datas list."""
    for root, _, files in os.walk(src_dir):
        for filename in files:
            src_path = os.path.join(root, filename)
            rel_path = os.path.relpath(root, src_dir)
            dest_dir = target_dir if rel_path == '.' else os.path.join(target_dir, rel_path)
            datas.append((src_path, dest_dir))

local_trees = [
    ("tesseract", "tesseract"),
    ("poppler", "poppler"),
    ("configs", "configs"),
    ("ocr_models", "ocr_models"),
    ("models", "models"),
    ("templates", "templates"),
    ("assets", "assets")
]
for src_dir, target_dir in local_trees:
    if os.path.exists(src_dir):
        add_tree(src_dir, target_dir)

block_cipher = None

# 2. Run analysis passing datas, binaries, and hiddenimports
a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AquaWQAP',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_pdf=None,
    icon='configs/aquawqap_logo.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AquaWQAP',
)
