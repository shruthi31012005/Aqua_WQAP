# AquaWQAP: Smart Lab Report Management System

An enterprise-grade, softcoded desktop Laboratory Information Management System (WQAP) designed for structured water analysis report ingestion, validation, parameter extraction, and custom reporting. Built as a native desktop platform, it provides a clean WQAP interface featuring an operator-controlled workflow designed to give technicians, developers, and researchers full control over data extraction, verification, and analysis.

> [!IMPORTANT]
> This application is built strictly as a **Desktop Application** for native Windows environments using **CustomTkinter** and **Python 3.10**. It operates fully offline, ensuring laboratory data security, zero cloud dependency, and low-latency processing of complex character recognition (OCR) and computer vision pipelines. All data stays local to the operator's workstation.

---

## Table of Contents
- [AquaWQAP: Smart Lab Report Management System](#aquawqap-smart-lab-report-management-system)
  - [Table of Contents](#table-of-contents)
  - [Technologies Used](#technologies-used)
  - [Overview](#overview)
    - [Core Capabilities](#core-capabilities)
  - [Features](#features)
  - [Document Processing Workflow](#document-processing-workflow)
    - [The Processing Pipeline Steps](#the-processing-pipeline-steps)
  - [Application Pages](#application-pages)
    - [Dashboard](#dashboard)
    - [Upload PDFs](#upload-pdfs)
    - [Validate Inputs](#validate-inputs)
    - [Extract Data](#extract-data)
    - [Reports](#reports)
    - [Analytics & Insights](#analytics--insights)
    - [Parameters](#parameters)
    - [Settings](#settings)
    - [Debug](#debug)
    - [Notifications](#notifications)
  - [Project Architecture](#project-architecture)
    - [Folder Explanations](#folder-explanations)
  - [Source Code Documentation](#source-code-documentation)
  - [Root File Documentation](#root-file-documentation)
  - [Data Output Structure \& Lifecycle](#data-output-structure--lifecycle)
    - [Folder Lifecycle](#folder-lifecycle)
  - [Reports Section](#reports-section)
    - [Report Naming Standards](#report-naming-standards)
    - [Performance Reports](#performance-reports)
  - [Supported Report Types](#supported-report-types)
  - [Report Classification \& Routing System](#report-classification--routing-system)
  - [Database Documentation](#database-documentation)
    - [Database Schema Map](#database-schema-map)
    - [Table Definitions \& Maintenance](#table-definitions--maintenance)
  - [Configuration Reference](#configuration-reference)
    - [paths.json](#pathsjson)
    - [performance\_config.json](#performance_configjson)
    - [ocr\_settings.json](#ocr_settingsjson)
    - [thresholds.json](#thresholdsjson)
    - [ui\_config.json](#ui_configjson)
    - [analytics\_config.json](#analytics_configjson)
  - [Settings Page Options](#settings-page-options)
  - [Notification System](#notification-system)
  - [Performance Monitoring](#performance-monitoring)
  - [Project Metrics & Performance Benchmarks](#project-metrics--performance-benchmarks)
  - [Security and Data Privacy](#security-and-data-privacy)
  - [Backup and Recovery](#backup-and-recovery)
    - [Backup Procedure](#backup-procedure)
    - [Recovery Procedure](#recovery-procedure)
  - [Installation Guide](#installation-guide)
    - [Prerequisites](#prerequisites)
    - [Setup Steps](#setup-steps)
    - [Runtime Dependencies & Excluded Resources](#runtime-dependencies--excluded-resources)
  - [How to Run the Application](#how-to-run-the-application)
  - [Building Standalone Executables](#building-standalone-executables)
  - [Distributing to Another Computer](#distributing-to-another-computer)
  - [Updating the Application](#updating-the-application)
  - [Version History](#version-history)
  - [Known Limitations](#known-limitations)
  - [Troubleshooting Guide](#troubleshooting-guide)
  - [Error Handling \& Diagnostics Guide](#error-handling--diagnostics-guide)
  - [Dependencies](#dependencies)
  - [Developer Guide](#developer-guide)
    - [Naming Conventions](#naming-conventions)
    - [Adding a New Report Type](#adding-a-new-report-type)
  - [Maintenance \& Folder Cleanup Guide](#maintenance--folder-cleanup-guide)
    - [Folders Safe to Clean](#folders-safe-to-clean)
    - [Folders to NEVER Delete](#folders-to-never-delete)
  - [Frequently Asked Questions (FAQ)](#frequently-asked-questions-faq)

---

## Technologies Used

| Layer / Category | Technologies | Purpose in AquaWQAP |
| :--- | :--- | :--- |
| **Language & Runtime** | Python 3.10 (`venv310`), Windows 10/11 | Core application runtime, multiprocessing/threading, and OS/UUID validation |
| **Desktop GUI** | CustomTkinter, Tkinter, Pillow (`PIL`) | Modern native desktop UI, custom `CircularGauge` canvas, and embedded chart rendering |
| **Digital PDF Parsing** | PyMuPDF (`fitz`), `pdfplumber` | Coordinate-based vector text and table extraction for saved PDFs |
| **Scanned PDF & OCR** | PaddleOCR, PaddlePaddle, OpenCV (`cv2`), `pdf2image`, Poppler | PDF-to-image rendering, adaptive binarization/de-skewing, and deep-learning text recognition |
| **Data Processing & Analytics** | Pandas, NumPy, SciPy (optional skewness), `statistics` | Data normalization, WQI health scoring, BIS compliance checks, IQR/Z-score outliers, regressions, and Pearson correlations |
| **Visualization & PDF Reporting** | Matplotlib (`pyplot`, `PdfPages`) | Trend lines, histograms, boxplots, compliance donuts, correlation heatmaps, and multi-page PDF reports |
| **Spreadsheet Export** | OpenPyXL | Styled multi-level Master Excel workbooks (`PowerBI_Data` sheet) and custom parameter reports |
| **Database** | SQLite (`sqlite3`) | Local relational storage (`data/laboratory.db`) for history, metadata, parameters, notifications, and telemetry |
| **Automation & Monitoring** | `watchdog`, `psutil`, `concurrent.futures` | Directory watching, CPU/RAM memory-threshold monitoring, and worker execution |
| **Packaging & Distribution** | PyInstaller (`build_wqap.py`, `WaterQualityLIMS.spec`) | Compiles standalone Windows executable (`dist/AquaWQAP/AquaWQAP.exe`) |

---

## Overview

**AquaWQAP** is designed to streamline the ingestion, digitization, and consolidation of high-density water quality analysis reports. By translating unstructured or semi-structured PDF files into clean, queryable datasets, it enables labs to automate database entry, validation, and custom reporting.

### Core Capabilities
* **Dual-Pipeline PDF Ingestion**: Intelligently processes both vector-based (saved) PDFs and raster-based (printed/photographed) PDFs.
* **OpenCV Preprocessing**: Features adaptive binarization, Hough-transform de-skewing, and DPI scaling for printed sheets.
* **Deep Learning OCR**: Incorporates the PaddleOCR engine for high-precision text detection and bounding box classification.
* **Dynamic Parameter Filtering**: An interactive checklist interface enabling custom data exports matching specific chemical parameters.
* **Standardized Excel Generation**: Consolidates analytical records into master Excel spreadsheets and generates process logs.

---

## Features

* **Operating System Validation**: Automatically restricts execution to Microsoft Windows 10/11 environments, preventing startup on unsupported systems like macOS or Linux.
* **Hardware UUID Acquisition**: Dynamically retrieves the workstation's hardware UUID (System UUID) at startup to trace WQAP batch executions.
* **Saved PDF Processing**: Directly parses text segments, vector matrices, and character tables using PyMuPDF coordinates without layout distortion.
* **Printed PDF OCR Processing**: Employs deep-learning text models (PaddleOCR) to read non-digitized worksheets and images.
* **Dynamic Report Classification**: Uses a routing score calculator to automatically categorize input documents as Saved PDF or Printed PDF.
* **Metadata Ingestion**: Identifies Sample IDs, Lab Numbers, Collection Dates, and Chem/Bio Laboratory Temperatures from headers.
* **Parameter Extraction**: Cleanses, standardizes, and normalizes chemical levels (e.g., pH, Conductivity, Lead, E. coli) using a regular expression map.
* **Categorized Multi-level Master Reporting**: Dynamically compiles and sorts active columns under color-coded merged headers representing Metadata, Physical (with pH), Chemical, and Microbiological parameter blocks.
* **Custom Report Generation**: Custom selection of chemical parameters via checkable lists to generate client-specific spreadsheets.
* **Duplicate & Partial updates Vault**: Computes SHA-256 hashes of input files and checks Sample IDs to skip duplicates/partial updates and automatically moves files to `data/duplicate_pdfs/`.
* **Notification Center**: Real-time pop-up alerts, unread counts, and a persistent inbox history categorized by severity.
* **Performance Monitoring**: High-frequency telemetry tracking CPU/RAM usage, file processing durations, and batch throughput.
* **SQLite Database Tracking**: Sandboxed, offline SQL database storing operational histories, schemas, and notifications.
* **Offline Processing**: Complete offline capability with zero external API calls, ensuring high security and privacy.
* **Audit Logging**: Generates detailed processed PDF logs to record PDF sizes, pipelines, and validation status.
* **Analytics & Visualization Suite**: Generates descriptive parameter statistics, BIS standards compliance verification matrices, regression trend slope analysis, Pearson correlation heatmaps, and parameter distribution histograms/boxplots.
* **Sample-Level Water Quality Assessment**: Classifies individual samples as `SAFE`, `NEEDS MONITORING`, or `UNSAFE` across package contexts (`BPT`, `CPT`, `GPT`, `FCT`, `TTPFC`, `DLB`, `ROP`), identifies root-cause parameter violations, and flags critical alerts.
* **WQI Health Score**: Formulates a weighted overall Water Quality Health Score (0–100) using softcoded parameter weights in `configs/analytics_config.json`.
* **Dynamic Date Resolution**: Handles trend continuity with fallbacks tracking `Collection Date` -> `Received Date` -> `Report Date`.
* **Outlier & Anomaly Flags**: Detects chemical/physical anomalies using IQR and Z-score deviation benchmarks.
* **Publication-Quality PDF Reports**: Compiles dynamic, multi-page summary and water quality assessment PDFs (`executive_summary.pdf` and `water_quality_assessment.pdf`) with embedded Matplotlib charts via `PdfPages`.

---

## Document Processing Workflow

To meet rigorous quality assurance standards in industrial WQAP operations, AquaWQAP implements a **strictly supervised, step-by-step workflow**. This ensures no data enters the system without operator verification and prevents uncontrolled CPU spikes during resource-heavy OCR runs.

```mermaid
graph TD
    Start([Start PDF Ingestion]) --> Upload[STEP 1: Upload PDFs to Queue]
    Upload --> Validate[STEP 2: Trigger Manual Validation]
    Validate --> Routing{STEP 3: Processing Router}
    Routing -->|Saved PDF| DigitalPipe[STEP 4a: Run Saved PDF Pipeline]
    Routing -->|Printed PDF| ScannedPipe[STEP 4b: Run Printed PDF Pipeline]
    DigitalPipe --> ReportGen[STEP 5: Update DB & Master Excel]
    ScannedPipe --> ReportGen
    ReportGen --> AnalyticsPipe[STEP 6: Run Analytics & Assessment Engine]
    AnalyticsPipe --> AnalyticsUI[STEP 7: Inspect Analytics & Insights / Custom Exports]
```

### The Processing Pipeline Steps
1. **Upload PDF**: Operator adds one or more PDF files via the "Upload PDFs" tab, which copies files into `data/input_pdfs/`.
2. **Validation**: The operator triggers validation. The system checks if the PDF is corrupt, computes a SHA-256 hash to check for duplicates, and scans for water analysis keywords.
3. **Classification**: Evaluates whether the PDF is vector-based (saved) or raster-based (printed).
4. **Processing Pipeline**:
   * *Saved PDF Pipeline*: Directly extracts digital characters, text coordinates, and vector table grids without OCR.
   * *Printed PDF Pipeline*: Converts PDF pages to images, applies OpenCV preprocessing (binarization, scaling, de-skewing), runs PaddleOCR, and groups coordinates into rows.
5. **Metadata Extraction**: Extracts sample ID, report number, collection date/time, and test package codes.
6. **Parameter Extraction**: Classifies and normalizes text entries into physical parameters (e.g., pH, TDS) and chemical parameters (e.g., Lead, Hardness).
7. **Report Generation**: Updates the local SQLite database, writes raw data, CSV tables, and structured JSONs, and compiles `MasterWaterQualityReport.xlsx` (including the flat `PowerBI_Data` sheet).
8. **Analytics & Quality Assessment**: Automatically executes `analytics_engine.py` on `PowerBI_Data` to compute statistics, BIS compliance, trends, correlations, WQI health scores, sample-level safety assessments, Matplotlib plots, and PDF reports, logging the run to `analytics_runs`.
9. **Explore & Export**: Operator inspects results in the **Analytics & Insights** dashboard, downloads full PDF assessment reports, or selects specific parameters in **Parameters** to export custom Excel sheets.

---

## Application Pages

The application is structured into the following pages accessible from the sidebar:

### Dashboard
* **Purpose**: Serves as the operator's homepage, displaying system status, processing success rates, and a quick-view of recent activities.
* **Key Widgets**: Metric cards (PDFs Ingested, Saved PDF/Printed PDF Counts, Success Rate, Custom Reports Generated), throughput trends chart, and recent activity feed.

### Upload PDFs
* **Purpose**: Manages the ingestion queue, allowing operators to browse or drag-and-drop raw PDF reports into the platform.
* **Key Widgets**: File browser button, drag-and-drop zone, file queue table listing pdf size, and delete triggers.

### Validate Inputs
* **Purpose**: Performs integrity checks on uploaded PDFs, checks for duplicates, and assigns PDFs to their classified processing pipeline (Saved PDF or Printed PDF).
* **Key Widgets**: "Run Validation & Routing" button, interactive PDF validation grid showing checkmark statuses, hash codes, and pipeline routing targets.

### Extract Data
* **Purpose**: Triggers the extraction engines for validated reports in the queue and monitors execution in real-time.
* **Key Widgets**: Progress bar, active file tags, stop/pause triggers, and a real-time stdout console printing logs.

### Reports
* **Purpose**: Provides a structured file explorer to review and launch successfully compiled master spreadsheets, custom reports, and raw extraction intermediates.
* **Key Widgets**: Output folders checklist (JSON models, CSV tables, Cropped OCR sub-images), Master Report launcher button (with shortcuts for both styled multi-level sheets and the flat `PowerBI_Data` sheet), and a detailed selection info panel.

### Analytics & Insights
* **Purpose**: Interactive Water Quality Analytics & Decision Support dashboard ([analytics_page.py](src/ui/analytics_page.py)) displaying WQI Health Scores, sample-level safety assessments, descriptive statistics, BIS standards compliance, regression trends, parameter distributions, and Pearson correlation heatmaps.
* **Key Widgets**:
  * **Header Actions**: `Run Analytics Pipeline` (triggers [analytics_engine.py](src/analytics/analytics_engine.py) in a background thread), `Download Full PDF Report` (saves and opens `outputs/analytics/water_quality_assessment.pdf`), and `Refresh`.
  * **8 KPI Metric Cards**: `Total Water Samples`, `Water Quality Health Score`, `Overall Compliance Rate`, `Total Limit Violations`, `Most Violated Parameter`, `Highest TDS (mg/L)`, `Highest Hardness (mg/L)`, and `Primary Assessment Type`.
  * **9 Scroll-Synced Sections** (via segmented navigation bar):
    1. **Overview**: Executive insights and automated observations feed.
    2. **Assessment**: Sample-level Water Quality Assessment (`Safe`, `Needs Monitoring`, `Unsafe` counts, Top Safest & Highest Risk samples, Water Quality Story narrative, critical alerts, and detailed assessment table).
    3. **Health Score**: Custom `CircularGauge` (0–100 WQI Health Index) with rating classification (`Excellent`, `Good`, `Moderate`, `Poor`, `Unsafe`).
    4. **Compliance**: Standards compliance donut chart, BIS limit violations bar chart, and Top Violated Parameters table.
    5. **Trends**: Monthly parameter trend charts and direction indicators.
    6. **Correlations**: Pearson correlation matrix heatmap and significant parameter relationships list.
    7. **Explorer**: Parameter selector dropdown (`pH`, `Total Dissolved Solids`, `Turbidity`, `Total Hardness`, `Chloride`, `Fluoride`, `Sulphate`) paired with distribution skewness, IQR/Z-score outliers, BIS limits, and histogram/boxplot visuals.
    8. **Statistics**: Full descriptive statistics matrix table.
    9. **Summary**: Dashboard summary report & run metadata.

### Parameters
* **Purpose**: Allows operators to customize report generation by selecting the specific chemical and physical parameters to compile.
* **Key Widgets**: Tabbed parameters layout (Physical / Chemical / Microbiological), report-type filtering backed by SQLite, check/uncheck controls, and a "Generate Custom Excel Report" trigger.

### Settings
* **Purpose**: Runtime performance, concurrency, and system information panel ([settings_page.py](src/ui/settings_page.py)).
* **Key Widgets**: Performance Settings (`Batch Size`, `Max Workers`, `OCR Threads`), Processing Controls (`Timeout`, `Retry Count`, `Memory Threshold %`), CPU Processing Mode selector (`Multiprocess` vs `Thread` vs `Auto` comparison guide), `Smart Resume Processing` checkbox, System Recommendation Panel, and System & License Information (Hardware UUID).

### Debug
* **Purpose**: Diagnostic console for developers to inspect configurations, edit scripts, view SQLite tables, monitor background workers, and inspect OCR/intermediate artifacts ([debug_page.py](src/ui/debug_page.py)).
* **Key Widgets**: 11 diagnostic tabs — `Pipeline Settings`, `System Diagnostics`, `Configuration Editor` (live JSON editor for `configs/`), `Workspace Explorer`, `Script Editor`, `SQLite Logs` (table browser for `data/laboratory.db`), `Background Watchdog`, `Live Processing Logs`, `OCR Debug Viewer`, `Garbage Collection Inspector`, and `Intermediate Output Viewer`.

### Notifications
* **Purpose**: Centralized notification inbox accessible from the top-right bell button (`🔔`) ([notifications_page.py](src/ui/notifications_page.py)).
* **Key Widgets**: Severity filter (`ALL`, `SUCCESS`, `WARNING`, `ERROR`, `BATCH_SUMMARY`, `RECOVERY`), timeline cards with `Possible Cause` and `Recommended Action` callouts, `Mark All Read`, and `Clear History`.

---

## Project Architecture

The root directory of AquaWQAP is organized as follows:

```text
water_analysis/
│
├── app.py                      # Desktop Application Entry Point (CustomTkinter GUI)
├── build_wqap.py               # Packaging script compiling standalone desktop app
├── WaterQualityLIMS.spec       # PyInstaller specification for compilation
├── TRminer.py                  # CLI Batch Processing Engine & Script Interface
├── Launch_WQAP.bat             # Batch launcher running app.py using venv interpreter
├── requirements.txt            # Python system dependencies
├── Application_User_Guide.txt  # End-user application walkthrough and manual
├── BUILD_DEPLOYMENT.md         # Build and deployment guide for standalone packaging
├── version.txt                 # Application release version file
│
├── build/                      # Intermediate PyInstaller compilation artifacts (can delete)
├── configs/                    # Softcoded Dynamic Configuration System (DO NOT DELETE)
│   ├── analytics_config.json   # Softcoded BIS standards, WQI weights, correlation limits
│   ├── dashboard.json          # Dashboard widgets configuration
│   ├── labels.json             # Parameter mapping labels
│   ├── ocr_settings.json       # PaddleOCR confidence and GPU preferences
│   ├── parameters.json         # Physical/Chemical parameters lists (used for DB & UI)
│   ├── paths.json              # Custom input/output directory definitions
│   ├── performance_config.json # Workers, threads, memory limits, and timeouts
│   ├── pipelines.json          # Pipeline settings (OCR caching, retries)
│   ├── report_config.json      # Output paths for master/custom spreadsheets and performance logs
│   ├── report_types.json       # Standard report code mappings (GPT, CPT, BWP, SBP, DRF)
│   ├── reports.json            # Custom report styling settings
│   ├── thresholds.json         # Keyword lists and classification scoring bounds
│   ├── ui_config.json          # Fonts, colors, typography, and sidebar navigation items
│   └── workflows.json          # Queue and pipeline scheduling properties
│
├── outputs/                    # Structured Analytics Reports & Graphs (Autogenerated)
│   └── analytics/              # Folder housing mathematical data models and publication-ready outputs
│       ├── charts/             # Saved visual plots in PNG and vector PDF format
│       │   ├── trends/         # Parameter trend charts (pH, TDS, Chloride, Hardness)
│       │   └── distributions/  # Parameter frequency distributions (Histograms and Boxplots)
│       ├── statistical_summary.xlsx / .json      # Metric matrices per parameter
│       ├── insights_report.txt / .json           # Automated insights and critical alerts
│       ├── distribution_summary.txt / .json      # Skewness and IQR/Z-score outlier summaries
│       ├── trend_analysis.xlsx / .json           # Regression slopes and MoM delta summaries
│       ├── compliance_report.xlsx / .json        # Acceptable/Permissible violations checks
│       ├── correlation_analysis.xlsx             # Pearson matrix correlation scores
│       ├── parameter_rankings.xlsx               # Sorted ranks of highest chemical outliers
│       ├── sample_quality_scores.xlsx            # Sample-level WQI health scores
│       ├── water_quality_assessment.xlsx / .json / .pdf # Sample-level safety assessments & PDF report
│       ├── executive_summary.pdf / .txt / .json  # Dynamic Executive Reports and summaries
│       └── dashboard_summary.json                # Latest run summary model feeding Analytics UI cards
│
├── data/                       # Local SQLite and PDF Storage Vault (DO NOT DELETE)
│   ├── input_pdfs/             # Operator upload directory for ingested water reports
│   ├── valid_pdfs/             # Verified real reports filtered by validation
│   │   ├── save_as_pdfs/       # Validated saved reports awaiting pipeline processing
│   │   └── print_to_pdfs/      # Validated printed reports awaiting OCR pipeline
│   ├── false_pdfs/             # Rejected or corrupted PDFs that failed validation
│   ├── duplicate_pdfs/         # Identical reports moved out of processing queue
│   └── laboratory.db           # SQLite operational database (runs, logs, parameters)
│
├── dist/                       # Compiled standalone binary output folder (regenerated by build)
│   └── AquaWQAP/               # Standalone application folder containing executable and interior folders
│
├── processed_data/             # Intermediate Analytical Artifacts (Autogenerated, Safe to delete)
│   ├── json/                   # Extracted JSON schemas per document
│   ├── tables/                 # Extracted CSV and JSON table matrices
│   ├── images/                 # Converted page images (rasterized pages)
│   ├── preprocessed/           # Binarized, rotated, and scaled page images
│   ├── logs/processing_logs/   # Processing exception logs and trace logs
│   └── garbage_collection/     # Sweep directory for archived debugging intermediates
│
├── reports/                    # Structured Compilation Outputs (DO NOT DELETE content)
│   ├── master_reports/         # Consolidated chemical parameter sheets (Excel)
│   ├── custom_reports/         # Custom user-compiled parameter sheets (Excel)
│   ├── pdf_metadata/           # Process arrays and validation audit spreadsheets
│   └── performance/            # Folder housing PDF and batch performance logs
│       ├── pdf_processing/     # XML/JSON metrics for single PDF runtimes
│       └── batch_processing/   # Batch runtime stats
│
└── src/                        # Processing Pipeline Source Code Base
    ├── analytics/              # Statistical calculations, WQI scoring, and visual generators
    ├── automation/             # Auto-queueing and watchdogs
    ├── config/                 # Dynamic config manager
    ├── database/               # Database schemas, connections, and loggers
    ├── digital_pipeline/       # Save_As_PDF processing workflows
    ├── export/                 # Excel exporters and report managers
    ├── layout_analysis/        # Document layout and column segmentation
    ├── metadata_extraction/    # Header/Footer parsing (Sample ID, Dates, Temp)
    ├── ocr/                    # PaddleOCR model wrappers and confidence filters
    ├── parameter_extraction/   # Chemical parsers and classifiers
    ├── pdf_conversion/         # PDF-to-Image rendering
    ├── preprocessing/          # OpenCV image binarization and de-skew algorithms
    ├── report_generation/      # Process array spreadsheets and JSON models
    ├── scanned_pipeline/       # Raster PDF processing workflows
    ├── table_extraction/       # Bounding box croppers and row compilers
    ├── ui/                     # Modular CustomTkinter windows, tabs, and styles
    └── validation/             # PDF validator, hash checks, and router logic
```

### Folder Explanations
* **configs/**: Purpose is to separate logic from parameters. Allows technicians to add chemical thresholds or adjust OCR tolerances without changing Python scripts. Used at startup.
* **data/**: Storage vault. `laboratory.db` acts as the persistent store. Subfolders hold raw and routed PDFs.
* **outputs/**: Houses autogenerated analytic data models, Excel matrices, charts, and Matplotlib `PdfPages` executive & assessment PDF reports.
* **processed_data/**: Acts as a scratchpad. When a PDF is processed, its pages are binarized and extracted data is saved here.
* **reports/**: Production outputs. Master files, custom-built reports, and performance logs are output here.
* **src/**: Core source files. Divided into isolated, single-responsibility modules.
* **venv310/**: Sandboxed Python environment with exact library versions.

---

## Source Code Documentation

The source code in [src/](src/) is modularized to prevent monolithic code dependencies:

| Module Directory | Purpose & Responsibilities | Key Files | Interaction & Dependencies |
| :--- | :--- | :--- | :--- |
| [**analytics/**](src/analytics/) | Computes parameter statistics, distributions/outliers, trend classifications, compliance checks, Pearson correlations, rankings, WQI health scores, sample-level safety assessments, and PDF summaries. | [analytics_engine.py](src/analytics/analytics_engine.py), [water_quality_assessor.py](src/analytics/water_quality_assessor.py), [statistics_analyzer.py](src/analytics/statistics_analyzer.py), [distribution_analyzer.py](src/analytics/distribution_analyzer.py), [insights_generator.py](src/analytics/insights_generator.py), [trend_analyzer.py](src/analytics/trend_analyzer.py), [compliance_analyzer.py](src/analytics/compliance_analyzer.py), [correlation_analyzer.py](src/analytics/correlation_analyzer.py), [parameter_rankings_analyzer.py](src/analytics/parameter_rankings_analyzer.py), [visualization_engine.py](src/analytics/visualization_engine.py), [executive_summary_generator.py](src/analytics/executive_summary_generator.py) | Executed by [report_updater.py](src/report_generation/report_updater.py) after master reports update, or manually from [analytics_page.py](src/ui/analytics_page.py). |
| **automation/** | Manages the upload queue and file watching operations. | `processing_queue.py`, `pdf_watcher.py` | Interfaces with `processing_router.py` to trigger pipelines. |
| **config/** | Loads, validates, and writes softcoded configuration values. | `config_manager.py` | Referenced across modules via `ConfigManager`. |
| **database/** | SQLite connection manager and performance/log tables builder. | `database_manager.py`, `performance_monitor.py` | Interacts with UI pages to display stats; updates extraction records. |
| **digital_pipeline/**| Extracts text directly from vector PDFs using PyMuPDF coordinates. | `digital_pdf_processor.py`, `direct_text_extractor.py`, `direct_table_extractor.py`, `digital_metadata_extractor.py`, `table_standardizer.py` | Called by validation router; passes extracted text to parameter parser. |
| **export/** | Generates customized worksheets, report-type filters, and master spreadsheets. | `excel_report_generator.py`, `custom_report_generator.py`, `report_type_manager.py` | Reads extracted JSONs and DB records to compile master and custom Excel sheets. |
| **layout_analysis/** | Analyzes document structure to identify columns and headers. | `layout_detector.py` | Used by pipelines to map table blocks. |
| **metadata_extraction/**| Parses headers for Sample IDs, Lab Numbers, and Dates. | `metadata_parser.py` | Extracts report identifiers; inputs them into `report_metadata` database. |
| **ocr/** | PaddleOCR wrapper handling bounding boxes and text prediction. | `paddle_ocr_engine.py`, `ocr_result_merger.py` | Called by table extraction to process cropped sub-images. |
| **parameter_extraction/**| Normalizes raw text into values, units, and limits. | `parameter_classifier.py`, `parameter_normalizer.py`, `parameter_table_parser.py` | Uses regex patterns in `configs/parameters.json` to categorize parameters. |
| **pdf_conversion/** | Renders PDF pages into high-resolution PNG images via `pdf2image`. | `pdf_to_images.py` | Scanned pipeline prerequisite; feeds image arrays to preprocessing. |
| **preprocessing/** | OpenCV image de-skewing, adaptive binarization, and scaling. | `image_preprocessor.py` | Feeds normalized, binarized images to PaddleOCR engine. |
| **report_generation/**| Reconstructs audit sheets, updates master Excel reports, and triggers analytics. | `report_updater.py`, `process_array_excel_generator.py`, `report_json_generator.py`, `report_metadata_json_generator.py`, `parameters_json_generator.py` | Updates `MasterWaterQualityReport.xlsx` and triggers `run_analytics()`. |
| **scanned_pipeline/**| Orchestrates the scanned document extraction flow. | `scanned_pdf_processor.py` | High-level orchestrator calling preprocessing, OCR, and row building. |
| **table_extraction/** | Crops table boxes and reconstructs rows from coordinate vectors. | `table_cropper.py`, `table_ocr_processor.py`, `table_row_builder.py` | Groups character bounding boxes into horizontal table arrays. |
| **ui/** | CustomTkinter application frames, tabs, analytics dashboard, and styling. | `dashboard_page.py`, `upload_page.py`, `validation_page.py`, `extraction_page.py`, `reports_page.py`, `analytics_page.py`, `parameters_page.py`, `notifications_page.py`, `settings_page.py`, `debug_page.py`, `brand_logo.py`, `theme.py` | The desktop GUI controller displaying status, logs, analytics, and pages. |
| **validation/** | Checks file hashes, evaluates file integrity, routes files, and manages alerts. | `file_validator.py`, `processing_router.py`, `error_handler.py`, `notification_manager.py` | Decides if file goes to Digital vs Scanned folder, or gets rejected. |
| **utils/** | Shared formatting and time helper utilities. | `time_utils.py` | Formats durations across performance reports and dialogs. |

---

## Root File Documentation

* **app.py**:
  - **Purpose**: The main desktop application GUI launch script.
  - **When it runs**: Executed when the user launches the application (via source, batch file, or desktop shortcut).
  - **Dependencies**: CustomTkinter, Python standard libraries, and all `src/ui` page controllers.
  - **Role**: Coordinates the application window, frame switching, unread notification counts, live log streaming, and links GUI buttons to background pipelines.
* **TRminer.py**:
  - **Purpose**: Batch processing CLI engine and analytics processor.
  - **When it runs**: Run from terminal to run batch migrations without starting the Tkinter desktop GUI.
  - **Dependencies**: Core pipelines (`src/validation/processing_router.py`).
  - **Role**: Allows automated processing of directories of PDFs.
* **build_wqap.py**:
  - **Purpose**: Standalone packaging script.
  - **When it runs**: Run by developers to compile the application into a single executable bundle.
  - **Dependencies**: PyInstaller.
  - **Role**: Executes PyInstaller, collects configuration files, database defaults, and binary files, and places them in `dist/AquaWQAP/`.
* **Launch_WQAP.bat**:
  - **Purpose**: Native Windows execution script.
  - **When it runs**: Double-clicked by lab operators.
  - **Role**: Activates the local `venv310` virtual environment and launches `python app.py` silently.
* **WaterQualityLIMS.spec**:
  - **Purpose**: PyInstaller configuration instructions.
  - **When it runs**: Triggered during standalone compilation by `build_wqap.py`.
  - **Role**: Explicitly details binaries, imports, hidden packages, icons, and asset trees to package.
* **requirements.txt**:
  - **Purpose**: Declares Python dependencies.
  - **When it runs**: Used during environment setup via `pip install -r requirements.txt`.
* **Application_User_Guide.txt** & **BUILD_DEPLOYMENT.md** & **version.txt**:
  - **Purpose**: Operator user manual, build/deployment instructions, and release version file (`1.0.0`).

---

## Data Output Structure & Lifecycle

The `processed_data/` folder is created at runtime and serves as an intermediate storage area. It contains:

```text
processed_data/
├── json/                   # Extracted JSON schemas per document
│   └── [file_name]/        # Subfolder per processed PDF
│       ├── report_metadata.json   # Extracted header metadata (dates, lab, temp)
│       ├── parameter_data.json    # Structured parameter values, units, limits
│       └── consolidated_report.json # Final merged analytical record
├── tables/                 # Extracted CSV and JSON table matrices
│   └── [file_name]/        # Extracted table sheets in CSV form
├── images/                 # Converted page images (rasterized pages)
├── preprocessed/           # OpenCV binarized, rotated, and scaled page images
├── logs/processing_logs/   # Processing exception logs and trace logs
└── garbage_collection/     # Sweep directory for archived debugging intermediates
```

### Folder Lifecycle
* **Creation**: Created automatically during the **Data Extraction** pipeline run. Subfolders matching the source file's base name are initialized dynamically.
* **Update**: Re-written if the operator runs the extraction pipeline again on the same pdf name, overwriting existing records.
* **Deletion**: Safe to delete at any time. The central application database (`data/laboratory.db`) is unaffected.
* **After Deletion**: Deleting these files recovers disk space. If a report is re-ingested or re-processed, the folders are automatically recreated.

---

## Reports Section

The application outputs structured spreadsheet reports into `reports/`:

### Report Naming Standards
* **MasterWaterQualityReport.xlsx** (`reports/master_reports/MasterWaterQualityReport.xlsx`):
  - **Purpose**: Consolidated compilation worksheet of all processed report records.
  - **Contents**:
    - **Water Reports Sheet**: A styled dashboard where rows represent individual reports and columns are grouped under physical, chemical, and microbiological headers.
    - **PowerBI_Data Sheet**: A flat database representation of the compiled water reports using a single header row for direct BI ingestion.
* **ProcessedPDFMetadata.xlsx** (`reports/pdf_metadata/ProcessedPDFMetadata.xlsx`):
  - **Purpose**: Validation and audit tracking sheet for all ingested PDFs.
  - **Contents**: Logs PDF Name, Size, SHA-256 Hash, PDF Integrity, PDF Type (Saved PDF/Printed PDF), and routing status.
* **CustomReports/** (`reports/custom_reports/`):
  - **Purpose**: User-generated custom worksheets.
  - **Contents**: Formatted Excel sheets containing only operator-selected parameters.

### Performance Reports
* **PDF Performance Logs** (`reports/performance/pdf_processing/`):
  - **Contents**: XML/JSON metrics for single PDF runtimes (validation, OCR, extraction).
* **Batch Performance Logs** (`reports/performance/batch_processing/`):
  - **Contents**: Batch runtime statistics and success rates.

### Analytics Reports & Visualizations
The system automatically executes a comprehensive statistical analysis and quality assessment suite after generating reports (or when triggered from **Analytics & Insights**). These models and visual charts are outputted directly to `outputs/analytics/`:

* **Water Quality Assessment PDF & Workbooks** (`outputs/analytics/water_quality_assessment.pdf`, `.xlsx`, `.json`, and `sample_quality_scores.xlsx`):
  - **Contents**: Multi-page publication-quality Matplotlib PDF report, styled Excel assessment sheet, JSON model for the UI, and per-sample WQI quality scores classifying samples as `SAFE`, `NEEDS MONITORING`, or `UNSAFE` with root-cause violation analysis.
* **Executive Summary Report** (`outputs/analytics/executive_summary.pdf`, `.txt`, `.json`):
  - **Format**: Multi-page Matplotlib `PdfPages` report (plus text and JSON versions) containing laboratory KPIs, overall Water Quality Health Score details, trend matrices, and embedded visual charts.
* **Descriptive Statistics** (`outputs/analytics/statistical_summary.xlsx` / `.json`):
  - **Contents**: Computes Count, Mean, Median, Mode, Min, Max, Std Dev, Variance, and Missing values count for all chemical and physical parameters.
* **Distribution & Outlier Summary** (`outputs/analytics/distribution_summary.txt` / `.json`):
  - **Contents**: Skewness classifications and IQR / Z-score outlier counts per parameter.
* **Standards Compliance Matrix** (`outputs/analytics/compliance_report.xlsx` / `.json`):
  - **Contents**: Maps acceptable and permissible BIS standard violation events, calculating compliance percentages.
* **Trend & Regression Analysis** (`outputs/analytics/trend_analysis.xlsx` / `.json`):
  - **Contents**: Groups average measurements by calendar month, classifies slope signs, and computes month-over-month percentage changes.
* **Pearson Correlation Matrix** (`outputs/analytics/correlation_analysis.xlsx`):
  - **Contents**: Pearson correlation coefficients mapping interactions between parameters, ignoring variables with sparse inputs.
* **Parameter Rankings Checklist** (`outputs/analytics/parameter_rankings.xlsx`):
  - **Contents**: Lists the Top 10 highest measurements recorded for key indicators like TDS, Hardness, and Chloride.
* **Dashboard Summary Cache** (`outputs/analytics/dashboard_summary.json`):
  - **Contents**: Consolidated KPIs, WQI score, assessment counts, safest/highest-risk samples, and critical alerts feeding [analytics_page.py](src/ui/analytics_page.py).
* **Visual Plots** (`outputs/analytics/charts/`):
  - **Contents**: High-resolution Matplotlib graphs (compliance donuts, violations bar charts, Pearson heatmaps, assessment charts, distribution histograms/boxplots, and linear regression parameter trends) exported in both PNG and vector PDF format.

---

## Supported Report Types

AquaWQAP processes laboratory worksheets by identifying the **Test Package Code** from the PDF headers. The platform supports the following laboratory profiles:

| Report Code | Full Name | Purpose | Typical Parameters | Processing Workflow |
| :---: | :--- | :--- | :--- | :--- |
| **GPT** | Groundwater Potability Test | Assesses standard well water safety. | pH, TDS, Electrical Conductivity, Nitrate, Fluoride, Total Hardness, E. coli. | Router -> Header parsing -> Parameter map -> Limits validation. |
| **BWP** | Bottled Water Potability | Enforces industrial bottled product standards. | Apparent Colour, Odour, Turbidity, Chloride, Nitrate, Sulphate, AMC. | OpenCV scaling -> PaddleOCR table extraction -> BWP limit checks. |
| **CPT** | Complete Potability Test | Detailed organic, inorganic, and microbiological profile. | pH, Total Alkalinity, Iron, Manganese, Nitrate, Nitrite, AMC, Coliforms. | Full text coordinate mapping -> Coordinate table row building -> Database log. |
| **DRF** | Dialysis RO Feed Water | Strict medical feedback quality audit. | Hardness, Chloride, Fluoride, Silica, Sodium, Potassium, AMC. | Vector text extraction -> High-accuracy decimal check -> RO threshold match. |
| **SBP** | Surface Water Basic Profile | Basic monitoring of reservoirs, rivers, and ponds. | pH, Electrical Conductivity, Turbidity, Total Suspended Solids, Ammonia. | Ingestion -> Classification -> Parameter matching -> Master compilation. |

* **Extensibility**: These codes are dynamically verified. You can add new report types to `configs/report_types.json` and they will be recognized without needing application code modifications.

---

## Report Classification & Routing System

The routing engine ([processing_router.py](src/validation/processing_router.py)) evaluates files and routes them through a score-based system:

```text
Upload PDF 
   │
   ▼
Calculate SHA-256 Hash ──(Match?)──► Move to 'data/duplicate_pdfs/' (SKIP PROCESSING)
   │
   ▼
Read PDF structure 
   │
   ├─► Contain vector characters / PDF text coordinates? 
   │     ├─► YES (Text score >= 2) ──► Route to 'data/valid_pdfs/save_as_pdfs/'
   │     └─► NO  ──► Route to 'data/valid_pdfs/print_to_pdfs/'
   │
   ▼
Ingest keyword verification list (thresholds.json)
   │
   ├─► Contains "water analysis", "ph", "sample id", etc.?
   │     ├─► YES ──► Marked VALID for extraction
   │     └─► NO  ──► Routed to 'data/false_pdfs/' (REJECTED)
```

If a document fails validation (is corrupted, or does not match water quality keyword profiles), it is routed to `data/false_pdfs/` and logged in `ProcessedPDFMetadata.xlsx` with status **Rejected**.

---

## Database Documentation

AquaWQAP utilizes a local relational SQLite database located at `data/laboratory.db`. The database is automatically initialized at startup and contains the following 13 user-defined tables (14 total including SQLite's internal `sqlite_sequence`):

### Database Schema Map

```mermaid
erDiagram
    processing_history ||--o| report_metadata : "1-to-1"
    processing_history ||--o{ extracted_parameters : "1-to-many"
    processing_history ||--o{ file_performance : "1-to-1"
    batch_performance ||--o{ file_performance : "1-to-many"
    
    analytics_runs {
        INTEGER id PK
        TIMESTAMP run_timestamp
        INTEGER records_processed
        REAL compliance_score
        TEXT generated_files
        TEXT status
    }
    
    processing_history {
        INTEGER id PK
        TEXT file_name
        TEXT file_path
        REAL file_size_mb
        TEXT sha256
        TEXT status
        TEXT pipeline
        TEXT pdf_type
        INTEGER is_valid_pdf
        TEXT error_msg
        TIMESTAMP processed_at
    }
    report_metadata {
        INTEGER id PK
        INTEGER processing_id FK
        TEXT sample_id
        TEXT report_no
        TEXT received_date
        TEXT received_time
        TEXT collection_date
        TEXT collection_time
        TEXT chem_lab_temp
        TEXT bio_lab_temp
        TEXT test_package_code
    }
    extracted_parameters {
        INTEGER id PK
        INTEGER processing_id FK
        TEXT parameter_name
        TEXT parameter_type
        TEXT value
        TEXT unit
        TEXT acceptable_limit
        TEXT permissible_limit
    }
    application_logs {
        INTEGER id PK
        TIMESTAMP timestamp
        TEXT log_level
        TEXT message
    }
    file_performance {
        INTEGER id PK
        TEXT device_id
        TEXT file_name
        TEXT sample_id
        TEXT report_number
        TEXT classification
        TEXT start_time
        TEXT end_time
        REAL validation_time
        REAL ocr_time
        REAL extraction_time
        REAL total_time
        INTEGER retry_count
        TEXT status
        TEXT success
        TEXT batch_id FK
        TIMESTAMP logged_at
    }
    batch_performance {
        INTEGER id PK
        TEXT batch_id UNIQUE
        TEXT device_id
        TEXT batch_start_time
        TEXT batch_end_time
        INTEGER total_files
        INTEGER digital_files
        INTEGER scanned_files
        INTEGER successful_files
        INTEGER failed_files
        INTEGER skipped_files
        INTEGER duplicate_files
        INTEGER partial_recovery_files
        REAL total_ocr_time
        REAL total_extraction_time
        REAL average_time_per_file
        REAL total_batch_time
        TEXT batch_status
        REAL files_per_minute
        REAL avg_ocr_time
        REAL avg_extraction_time
        REAL avg_processing_time
        TIMESTAMP logged_at
    }
    audit_logs {
        INTEGER id PK
        TEXT device_id
        TEXT user_id
        TEXT batch_id
        REAL processing_time
        TEXT ocr_engine
        INTEGER file_counts
        INTEGER failures
        REAL memory_usage
        REAL cpu_usage
        TEXT pipeline_used
        TEXT validation_results
        INTEGER retry_counts
        TEXT processing_status
        TIMESTAMP created_at
    }
    schema_version {
        INTEGER version PK
        TIMESTAMP applied_at
    }
    processing_sessions {
        INTEGER id PK
        TEXT session_id
        TEXT file_name
        TEXT file_path
        TEXT file_type
        TEXT status
        TEXT error_msg
        INTEGER retry_count
        TEXT batch_id
        TIMESTAMP updated_at
    }
    system_performance {
        INTEGER id PK
        TIMESTAMP timestamp
        REAL cpu_usage
        REAL memory_usage
        INTEGER active_workers
        TEXT engine_state
    }
    duplicate_files {
        INTEGER id PK
        TEXT file_name
        TEXT file_hash
        TEXT original_batch_id
        TEXT original_file_name
        TIMESTAMP duplicate_detected_at
        TEXT duplicate_reason
        TEXT duplicate_path
    }
    notifications {
        INTEGER id PK
        TIMESTAMP timestamp
        TEXT type
        TEXT title
        TEXT message
        TEXT cause
        TEXT action
        TEXT status
    }
```

### Table Definitions & Maintenance
1. **processing_history**: Core log of every processed file and pipeline status.
2. **report_metadata**: Ingested header details linked to `processing_history.id`.
3. **extracted_parameters**: Log of parsed chemical/physical levels.
4. **application_logs**: Internal diagnostic messages.
5. **file_performance**: PDF-level duration stats (validation, OCR, extraction).
6. **batch_performance**: Consolidated stats per batch run.
7. **audit_logs**: Audit trails of memory, CPU, and worker counts during batches.
8. **schema_version**: Version tracking table for automated migrations.
9. **processing_sessions**: Crash-recovery queue tracker. Holds states like `QUEUED`, `PROCESSING`.
10. **system_performance**: Log of CPU and memory usage to diagnose leaks.
11. **duplicate_files**: Records SHA-256 duplicate collision events.
12. **notifications**: Log of system notifications and toasts.
13. **analytics_runs**: Persistent log of all analytics executions, tracking records counts, overall compliance score, lists of output files, and execution statuses.

* **Database Maintenance**: SQLite vacuuming should be run if files are deleted. Perform backup by copying `data/laboratory.db`.

---

## Configuration Reference

The configuration is loaded dynamically from `configs/`. Settings include:

### paths.json
* `uploads_dir`: Source directory for raw uploads. Default: `"data/input_pdfs"`
* `true_pdf_dir`: Directory for validated PDFs. Default: `"data/valid_pdfs"`
* `false_pdf_dir`: Directory for rejected PDFs. Default: `"data/false_pdfs"`
* `outputs_json_dir`: Directory for intermediate JSONs. Default: `"processed_data/json"`
* `process_array_path`: Output Excel file for validation/process metadata. Default: `"reports/pdf_metadata/ProcessedFileMetadata.xlsx"`

### performance_config.json
* `batch_size`: Maximum parallel processing batch length. Default: `10`
* `max_workers`: CPU processes allowed for parallel OCR/extraction. Default: `2`
* `ocr_threads`: Threads per PaddleOCR process. Default: `4`
* `timeout`: Processing timeout per PDF (seconds). Default: `120`
* `retry_count`: Ingestion retries allowed on failure. Default: `3`
* `memory_threshold`: Maximum memory usage percentage before throttling. Default: `80`
* `cpu_mode`: Execution framework. Default: `"multiprocess"`
* `smart_resume_processing`: Allows resuming incomplete batches. Default: `true`

### ocr_settings.json
* `language`: OCR language key. Default: `"en"`
* `confidence_threshold`: Minimum probability bound for text. Default: `0.5`
* `use_gpu`: Run OCR on GPU if CUDA is available. Default: `false`
* `det_db_thresh`: DB binarization threshold. Default: `0.3`
* `det_db_box_thresh`: Bounding box filtering threshold. Default: `0.5`

### thresholds.json
* `digital_score_threshold`: Vector-text score for routing. Default: `2`
* `scanned_score_threshold`: Raster-image score for routing. Default: `2`
* `min_water_keywords_scanned`: Required keywords for printed PDFs. Default: `2`
* `min_water_keywords_digital`: Required keywords for saved PDFs. Default: `3`
* `fuzzy_match_cutoff`: Fuzzy-match comparison limit. Default: `0.80`
* `water_keywords`: Standard terms (e.g. `"water analysis"`, `"ph"`, `"turbidity"`).

### ui_config.json
* `window_title` & `header_title`: Window and top header bar text.
* `default_user`: Default operator label shown in the header (`"LAB-TECH-01"`).
* `colors`: Hex styles for `"bg"`, `"header"`, `"sidebar"`, `"card"`, `"border"`, `"text"`, `"muted"`, `"primary"`, `"secondary"`, `"success"`, `"warning"`, and `"failure"`.
* `typography`: Defines font families and sizes (`"Segoe UI"` / `"Consolas"`).
* `sidebar_items`: Ordered sidebar navigation labels and icons (including `"Analytics & Insights"`).

### [analytics_config.json](configs/analytics_config.json)
* `enable_statistics`: Toggles descriptive statistics calculations (default: `true`).
* `enable_trends`: Toggles regression trends analysis (default: `true`).
* `enable_compliance`: Toggles standards compliance checks (default: `true`).
* `enable_correlation`: Toggles Pearson correlation matrices (default: `true`).
* `enable_insights`: Toggles dynamic summary observations (default: `true`).
* `enable_parameter_rankings`: Toggles rankings spreadsheets compiling (default: `true`).
* `export_png` / `export_pdf`: Toggles image and vector export formats (default: `true`).
* `correlation_thresholds`: Dictionary of threshold cutoff coefficients.
* `water_quality_score_weights`: User-adjustable weight metrics mapped to standard chemical parameters to calculate WQI scoring.
* `bis_standards`: BIS permissible limits, acceptable limits, and unit parameters for Indian Drinking Water standards compliance checks.

---

## Settings Page Options

The **Settings** page in the GUI exposes the following runtime controls ([settings_page.py](src/ui/settings_page.py)):

* **Performance Settings**: Configure `Batch Size`, `Max Workers`, and `OCR Threads`.
* **Processing Controls**: Configure per-PDF `Timeout (seconds)`, `Retry Count`, and `Memory Threshold (%)`.
* **CPU Processing Mode**: Switch between `Multiprocess`, `Thread`, and `Auto` modes with a built-in comparison guide.
* **Smart Resume Processing**: Toggle crash recovery / resume support for interrupted batches.
* **System Recommendation & License Info**: Displays detected CPU/RAM hardware specs, recommended WQAP settings, and the workstation's Hardware System UUID.

> [!NOTE]
> Raw JSON configuration editing (`configs/*.json`), workspace exploration, Python script editing, and SQLite log browsing are located in the **Debug** page ([debug_page.py](src/ui/debug_page.py)).

---

## Notification System

The GUI includes a notification center in the top header:

* **Notification Bell Icon**: Displays unread counts (e.g. `🔔 3`). Clicking it switches to the **Notifications** tab.
* **Unread Count**: Tracks the unread status of notifications in `data/laboratory.db`. The badge updates in real-time.
* **Mark as Read**: Clicking notifications in the timeline list sets their status in SQLite from `Unread` to `Read`, updating the count.
* **Retention Period**: Notifications are persisted locally in SQLite. The background cleanup runner prunes records older than 90 days.
* **Categories**:
  - `SUCCESS`: Green notifications for completed extractions.
  - `WARNING`: Amber notifications for duplicate pdfs, skipped items, or performance throttling.
  - `ERROR`: Red alerts for pipeline crashes, missing configs, or database lockups.
  - `RECOVERY`: Blue indicators when a crashed session is successfully resumed.

---

## Performance Monitoring

AquaWQAP monitors performance metrics to ensure system stability:

* **OCR Processing Time**: Tracks seconds spent in PaddleOCR character detection.
* **Extraction Time**: Tracks seconds spent parsing tables and parameters.
* **Throughput Statistics**: Calculated as pdfs processed per minute.
* **System Metrics**: Monitors CPU usage, RAM footprint, and active worker count to detect memory leaks.
* **Performance Logs**: Written to `reports/performance/pdf_processing/` (JSON files tracking individual PDFs) and `reports/performance/batch_processing/` (batch runtime statistics).

---

## Project Metrics & Performance Benchmarks

AquaWQAP features standard logging and telemetry metrics captured directly during queue and pipeline executions. Below is a comprehensive breakdown of the system scale, performance, and architecture benchmarks compiled from the workspace analysis and the SQLite telemetry database (`data/laboratory.db`).

### System Scale Metrics

| Metric | Value | Verification Source |
| :--- | :---: | :--- |
| **Total Lines of Python Code** | 25,258 | Programmatic LOC scan of `src/` modules (`scratch/db_and_code_inspector.py`) |
| **Python Modules** | 60 | Count of `.py` modules under `src/` |
| **Classes** | 27 | AST class definition scan of `src/` |
| **Functions** | 421 | AST function definition scan of `src/` |
| **Configuration Schemas** | 14 | File scan of `configs/*.json` (including `analytics_config.json`) |
| **Supported Report Types** | 5 | Ingestion profiles in `configs/report_types.json` (`GPT`, `CPT`, `BWP`, `SBP`, `DRF`) |
| **Water Quality Parameters** | 37 | Parameters in `configs/parameters.json` (8 Physical, 29 Chemical) |
| **Database Tables** | 14 | SQLite `sqlite_master` table list (13 user-defined + `sqlite_sequence`) |
| **GUI Screens / Pages** | 10 | 9 sidebar pages (including `Analytics & Insights`) + `Notifications` page (12 `.py` files in `src/ui/`) |

#### Module-wise Codebase Breakdown
- **User Interface ([src/ui/](src/ui/))**: 12 modules \| 15 classes \| 155 functions \| 6,868 LOC
- **Analytics Engine ([src/analytics/](src/analytics/))**: 12 modules \| 0 classes \| 29 functions \| 3,489 LOC
- **Report Generation ([src/report_generation/](src/report_generation/))**: 5 modules \| 0 classes \| 29 functions \| 2,763 LOC
- **Validation & Routing ([src/validation/](src/validation/))**: 4 modules \| 8 classes \| 23 functions \| 2,207 LOC
- **Database Operations ([src/database/](src/database/))**: 2 modules \| 0 classes \| 38 functions \| 1,748 LOC
- **Direct Digital Pipeline ([src/digital_pipeline/](src/digital_pipeline/))**: 5 modules \| 0 classes \| 25 functions \| 1,523 LOC
- **Parameter Extraction ([src/parameter_extraction/](src/parameter_extraction/))**: 3 modules \| 1 class \| 23 functions \| 1,268 LOC
- **Metadata Extraction ([src/metadata_extraction/](src/metadata_extraction/))**: 1 module \| 0 classes \| 12 functions \| 1,226 LOC
- **Export & Report Types ([src/export/](src/export/))**: 3 modules \| 0 classes \| 14 functions \| 1,016 LOC
- **Automation & Queues ([src/automation/](src/automation/))**: 2 modules \| 2 classes \| 24 functions \| 780 LOC
- **Table Data Extraction ([src/table_extraction/](src/table_extraction/))**: 3 modules \| 0 classes \| 11 functions \| 737 LOC
- **PaddleOCR Engine Wrappers ([src/ocr/](src/ocr/))**: 2 modules \| 0 classes \| 11 functions \| 511 LOC
- **Scanned Ingestion Pipeline ([src/scanned_pipeline/](src/scanned_pipeline/))**: 1 module \| 0 classes \| 1 function \| 421 LOC
- **Configurations ([src/config/](src/config/))**: 1 module \| 1 class \| 20 functions \| 270 LOC
- **Other Modules (PDF Conversion, Preprocessing, Layout, Utils)**: 4 modules \| 0 classes \| 6 functions \| 431 LOC

### Document Ingestion & Telemetry Benchmarks

All performance benchmarks are compiled from local execution runs. The scanned PDF pipeline tests were performed using raw scanned PDF water reports (averaging 3 pages per document).

#### Processing Statistics
- **Total PDFs Ingested during Testing**: 2
- **Pipeline Ingestion Distribution**: 100% Scanned Pipeline (2 Documents) \| 0% Digital Pipeline (0 Documents)
- **Average Pages processed per Document**: 3.0 pages
- **Maximum File Size successfully processed**: 324 KB (0.31 MB)
- **Maximum Queue Batch Size tested**: Not Yet Measured
- **Duplicate Files detected & auto-routed**: 0
- **Validation & Pipeline Routing success rate**: 100%

#### Processing Telemetry Runtimes
- **Average Total Time per Scanned PDF**: 335.74 seconds (5 min 35 sec)
- **Average OCR Processing Time per Page**: 46.67 seconds
- **Average Extraction & Reconstruction Time**: 194.69 seconds
- **Average Validation & Routing Time**: 0.30 seconds
- **Throughput (Scanned Ingestion)**: 0.18 PDFs/minute (approx. 11 PDFs/hour)
- **Peak RAM Usage**: Not Yet Measured
- **Peak CPU Usage**: Not Yet Measured
- **Average CPU / RAM Sample Utilization**: Not Yet Measured

### Database & Storage Footprint

- **Database Size (`data/laboratory.db`)**: 118,784 bytes (0.11 MB) in the current workspace snapshot
- **Populated Baseline Tables**:
  - `application_logs`: 659 rows
  - `schema_version`: 3 rows (migrated to Schema Version 3)
  - `audit_logs`: 2 rows
  - Operational tables (`processing_history`, `report_metadata`, `extracted_parameters`, `file_performance`, `batch_performance`, `processing_sessions`, `system_performance`, `duplicate_files`, `notifications`, `analytics_runs`): initialized and populated dynamically during GUI/pipeline runs
- **Average Database Insertion latency**: Not Yet Measured

### Architecture & Capabilities

- **Workflows & Ingestion Pipelines**: 2 (Digital Text Extraction, Preprocessed Deep-Learning OCR)
- **Queue Automation & Watchdogs**: 2 (`processing_queue.py`, `pdf_watcher.py`)
- **System Ingestion Validation Rules**: 5 (Corruption check, SHA-256 duplicate check, Categorization check, Keyword thresholds, Empty results check)
- **System Notification Severity Types**: 4 (`SUCCESS`, `WARNING`, `ERROR`, `RECOVERY`)
- **Performance Telemetry Metrics collected**: 12 (Validation, OCR, Extraction, Total Times, Retry counts, CPU, Memory, Worker counts, Table counts, Page counts, Classification, File sizes)
- **Reporting Output Formats supported**: 3 (Structured JSON Schemas, Styled Master/Custom Excel worksheets, Matplotlib `PdfPages` PDF Executive & Water Quality Assessment reports)

### Future Telemetry Roadmaps

To collect currently unmeasured metrics, future releases will integrate the following monitoring enhancements:
1. **CPU/RAM Sampling hook**: Enable a background worker in `system_performance` to sample usage during direct CLI execution runs, not just GUI queue operations.
2. **Database profiling telemetry**: Profile database transaction times (read/write latencies) and store them in `system_performance`.
3. **OCR character accuracy evaluator**: Implement a validation script to compare OCR output text against reference character documents to compute character error rate (CER) metrics automatically.

---

## Security and Data Privacy

AquaWQAP is built with data security and compliance in mind:

* **Local Processing**: All processing occurs locally on the workstation. No files, metadata, or chemical values are transmitted over the internet.
* **No Cloud Dependency**: The application functions without an internet connection.
* **Sandboxed Database**: Operational logs and chemical values are stored in the local SQLite database.
* **Privacy Compliance**: Ideal for laboratories handling sensitive client data subject to strict confidentiality agreements.

---

## Backup and Recovery

### Backup Procedure
Ensure the application is closed, then copy the following files/folders to a backup directory:
1. `data/laboratory.db` (Database)
2. `configs/` (Configurations)
3. `reports/` (Spreadsheets and historical audit files)

### Recovery Procedure
1. **Application Corruption**: Re-install the dependencies in the virtual environment.
2. **Accidental Deletion**: Restore files from the backup directory.
3. **Workstation Migration**: Copy the project folder to the target machine and follow the [Installation Guide](#installation-guide).

---

## Installation Guide

### Prerequisites
* **Windows 10/11**
* **Python 3.10** (Ensure Python is added to the system PATH during installation).
* **Poppler** (Required for PDF-to-image rendering).

### Setup Steps
Clone the repository, open PowerShell in the project root directory, and run:

```powershell
# 1. Clone the repository
git clone https://github.com/shruthi31012005/Aqua_WQAP.git
cd Aqua_WQAP

# 2. Create virtual environment
python -m venv venv310

# 3. Activate virtual environment
.\venv310\Scripts\Activate.ps1

# 4. Install required packages
pip install -r requirements.txt
```

### Runtime Dependencies & Excluded Resources
Large binaries, model weights, and local runtime folders are excluded from the Git repository via `.gitignore`:

1. **Poppler (Required for Scanned PDFs)**:
   * Download Poppler for Windows from `https://github.com/oschwartz10612/poppler-windows/releases/`.
   * Either place the extracted folder at `./poppler/` in the project root or add its `bin` directory (e.g., `C:\Program Files\poppler\bin`) to your Windows `Path` environment variable, then restart your terminal/IDE.
2. **PaddleOCR Models (`ocr_models/`)**:
   * Excluded from Git due to file size. When running the scanned pipeline on a machine with internet access, PaddleOCR downloads the required detection/recognition models automatically on first run (or you can place pre-downloaded models in `./ocr_models/` for offline use).
3. **Tesseract OCR (`tesseract/`, Optional / Packaging)**:
   * Excluded from Git due to size (~739 MB). Install Tesseract OCR for Windows or place the portable `tesseract/` folder in the project root before building a standalone bundle.
4. **Local Database & Runtime Folders (`data/`, `processed_data/`, `reports/`, `outputs/`)**:
   * Excluded from Git to keep private/sample laboratory reports out of version control. `data/laboratory.db` and the required runtime directories are created automatically when the application initializes.

---

## How to Run the Application

The platform supports three launch methods:

| Method | Launch Command / Action | Target Audience | Advantages |
| :--- | :--- | :--- | :--- |
| **1. Source** | `python app.py` (with active `venv310`) | Developers | Enables live debuggers, console logs, and immediate code edits. |
| **2. Batch File** | Double-click `Launch_WQAP.bat` | Lab Operators | Launches the application silently using `venv310\Scripts\pythonw.exe` without a CLI window. |
| **3. Standalone** | Double-click `dist\AquaWQAP\AquaWQAP.exe` | Standalone Deployments | Runs without requiring a local Python installation or external Poppler setup once built. |

---

## Building Standalone Executables

AquaWQAP can be compiled into a standalone desktop application using **PyInstaller** via the included build script.

```powershell
# 1. Activate the virtual environment
.\venv310\Scripts\Activate.ps1

# 2. Execute the compiler builder script
python build_wqap.py
```

If you do not want to activate the PowerShell profile, you can also run the builder directly from the virtual environment interpreter:

```powershell
.\venv310\Scripts\python.exe build_wqap.py
```

* **Compilation Process**: `build_wqap.py` reads [WaterQualityLIMS.spec](WaterQualityLIMS.spec), packages dependencies, collects icon assets, compiles Python source files into binaries, and outputs the result to `dist/AquaWQAP/`.
* **Automatic PyInstaller install**: If `PyInstaller` is not present in the active environment, `build_wqap.py` installs it automatically before compiling.
* **Database & Config Injection**: The build script copies `configs/`, `data/`, and `ocr_models/` into `dist/AquaWQAP/` so the standalone folder is immediately runnable.
* **Verification**: A successful compilation displays the success banner:
  ```text
  ==================================================================
  WQAP APPLICATION SUCCESSFULLY COMPILED!
  Location: <project-root>\dist\AquaWQAP
  ==================================================================
  ```

---

## Distributing to Another Computer

To distribute the standalone application to a target workstation:

1. **Package the Application**: Compress the compiled `dist/AquaWQAP/` directory into a zip archive.
2. **Transfer**: Copy the zip file to the target workstation.
3. **Decompress**: Extract the folder (e.g. to `C:\Program Files\AquaWQAP`).
4. **Prerequisites on Target Workstation**: None. Standalone builds package Python, OpenCV, and PaddleOCR models inside the directory.
5. **First-time Launch**: Double-click `AquaWQAP.exe`. On first startup, the application initializes database connections and loads PaddleOCR weights, which may take up to 30 seconds.

---

## Updating the Application

To update the application without losing historical database records or report configurations:

1. **Backup Data**: Copy `data/laboratory.db` and your compiled spreadsheets in `reports/` to a safe location.
2. **Replace Executables**: If using the standalone version, replace the files in your installation directory with the new `dist/AquaWQAP/` files.
3. **Restore Database**: Restore the backed-up `laboratory.db` database into the `data/` folder.
4. **Launch Application**: Run the application. Automated migrations will update the database schema if needed.

---

## Version History

* **v3.0.0** (Current Version)
  - Developed and integrated the **Analytics & Visualization Module** ([src/analytics/](src/analytics/)) featuring statistical calculations, distribution/outlier detection, BIS standards compliance checks, trend assessments with linear regressions, and Pearson correlations.
  - Added the **Water Quality Assessor & Decision Support Engine** ([water_quality_assessor.py](src/analytics/water_quality_assessor.py)) for per-sample `SAFE` / `NEEDS MONITORING` / `UNSAFE` classifications, root-cause violation analysis, critical alerts, and publication-quality `water_quality_assessment.pdf` generation.
  - Implemented the dynamic **Water Quality Health Score** (WQI metric) using weighted indices in [analytics_config.json](configs/analytics_config.json).
  - Added flat-structured `"PowerBI_Data"` sheet generation to `MasterWaterQualityReport.xlsx` for external BI integration.
  - Added automated execution tracking and SQLite logging via the `analytics_runs` table (Schema Version 3).
  - Built the CustomTkinter **Analytics & Insights** dashboard page ([analytics_page.py](src/ui/analytics_page.py)) featuring 8 KPI cards, a custom `CircularGauge` WQI widget, 9 scroll-synced analytical sections (`Overview`, `Assessment`, `Health Score`, `Compliance`, `Trends`, `Correlations`, `Explorer`, `Statistics`, `Summary`), and one-click PDF report downloads.
* **v2.6.0**
  - Implemented mandatory Operating System validation (Windows 10/11 startup lock) and Hardware System UUID acquisition.
  - Redesigned the Master Excel Report to dynamically group and style columns into Metadata, Physical (with pH), Chemical, and Microbiological categories under multi-level headers with freeze-panes (A3 freeze) and empty column pruning.
  - Consolidated exact duplicate and partial update storage folders into `data/duplicate_pdfs/`.
* **v2.5.0**
  - Implemented SHA-256 duplicate checks, automatic routing to duplicate folders, and a garbage collection sweep runner for temp assets.
* **v2.0.0**
  - Upgraded the interface to CustomTkinter, added the real-time notification bell and timeline inbox, and added high-frequency performance tracking tables.
* **v1.2.0**
  - Added the local SQLite database integration, application logging, and the custom parameters checklist page.
* **v1.1.0**
  - Implemented OpenCV preprocessing (de-skewing, adaptive binarization) and integrated the PaddleOCR scanned pipeline.
* **v1.0.0**
  - Initial release featuring the digital pipeline using coordinate vectors.

---

## Known Limitations

* **OS Support**: Supported on Microsoft Windows environments only (compiled binary dependency matches Windows bootloaders).
* **Environment Prerequisite**: Rendering printed PDFs requires Poppler tools.
* **Resource Cost**: Deep-learning OCR runs slower on workstation CPUs compared to CUDA-enabled GPUs.
* **Memory Bounds**: Large document batch queues can cause memory spikes. The platform will throttle processing once RAM usage exceeds 80%.
* **OCR Reliability**: Character recognition accuracy depends on physical scan resolutions, noise margins, and sheet page orientation.

---

## Troubleshooting Guide

| Symptom | Possible Cause | Recommended Fix |
| :--- | :--- | :--- |
| **ModuleNotFoundError** | Dependencies missing or virtual environment not active. | Activate `venv310` and run `pip install -r requirements.txt`. |
| **pdf2image.exceptions.PDFInfoNotInstalledError**| Poppler path is not set in Windows environment variables. | Download Poppler, extract, and add the `bin` directory to PATH. |
| **PaddleOCR Engine fails to load** | Missing DLLs on Windows (common on fresh Windows Server instances). | Install the Visual C++ Redistributable package from Microsoft. |
| **PDF routed to printed instead of saved**| PDF contains vector paths but no embedded text fonts. | This is expected for printed PDFs. The printed OCR pipeline will process it. |
| **Database is locked** | Concurrent write processes are blocking SQLite. | Close other app sessions or CLI miners writing to `laboratory.db`. |
| **PDF extraction fails / missing reports**| PDF is corrupted or password-protected. | Verify the PDF opens in standard viewers. Password-protected PDFs must be decrypted. |
| **Missing output folders** | Directory permissions are blocking folder creation. | Run the application with appropriate directory permissions. |

---

## Error Handling & Diagnostics Guide

* **Trace Logs**: Error stack traces are saved to `processed_data/logs/processing_logs/`.
* **Real-time Console**: The **Extract Data** tab contains a stdout window streaming OCR processing steps.
* **Debug Screen**: Accessible via the sidebar in the GUI. Allows viewing system configs, checking system performance, and reviewing database logs.

---

## Dependencies

* **CustomTkinter**: Modern desktop GUI components.
* **PaddleOCR**: Fast and accurate text recognition.
* **OpenCV**: Image preprocessing (skew correction, scaling).
* **PyMuPDF & pdf2image / Poppler**: Digital vector text extraction and PDF-to-image rendering.
* **Pandas & NumPy**: Data manipulation, cleaning, and matrix calculations.
* **Matplotlib & SciPy**: Visual charts (histograms, boxplots, heatmaps, trends), statistical skewness, and multi-page `PdfPages` PDF reports.
* **OpenPyXL**: Styled Excel exports.
* **SQLite**: Local relational database engine.

---

## Developer Guide

### Naming Conventions
* **Folders**: `snake_case` (e.g., `digital_pipeline`, `parameter_extraction`, `report_generation`).
* **Python Files**: `snake_case.py` (e.g., `database_manager.py`).
* **Classes**: `PascalCase` (e.g., `NotificationManager`).
* **Functions & Variables**: `snake_case` (e.g., `route_pdf()`, `success_rate`).
* **Reports**: `MasterWaterQualityReport.xlsx` (Master worksheet), `ProcessedPDFMetadata.xlsx` (Validation sheet).
* **JSON Schema Files**: `report_metadata.json` (Header metadata), `parameter_data.json` (Analytical results), `consolidated_report.json` (Merged schema).

### Adding a New Report Type
1. Define the report code and description in `configs/report_types.json`.
2. Add key parameters and regex matching rules to `configs/parameters.json`.
3. The platform will automatically include the new parameters in the GUI checklists.

---

## Maintenance & Folder Cleanup Guide

### Folders Safe to Clean
* **processed_data/images/** (Rasterized page images)
* **processed_data/preprocessed/** (Binarized and scaled images)
* **processed_data/garbage_collection/** (Temporary intermediates)
* **processed_data/logs/processing_logs/** (Past stack traces)

### Folders to NEVER Delete
* **src/** (Core logic files)
* **configs/** (Required configuration schemas)
* **data/** (Local SQLite database)
* **data/duplicate_pdfs/** (Exact duplicates and partial updates repository vault)
* **reports/master_reports/** (Historical compiled spreadsheets)

---

## Frequently Asked Questions (FAQ)

**Q: Why is OCR processing slow?**
A: OCR processing utilizes deep learning models. Running on CPU is slower than running on GPU. Ensure the workload is split into small batches.

**Q: Why was my PDF detected as scanned?**
A: If a PDF contains raster images (e.g. scanned worksheets), it lacks coordinate text layers. The router automatically detects this and routes it to the scanned pipeline.

**Q: Can I delete processed_data?**
A: Yes, `processed_data/` contains temporary files. Deleting it will free up disk space without deleting database records.

**Q: Can I move reports to another folder?**
A: Yes, compiled spreadsheets in `reports/` can be moved or copied without affecting the database.
