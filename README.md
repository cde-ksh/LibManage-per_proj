# LibManage — Automated Local Document Organizer

LibManage is an automated local file organizer for macOS and Python environments. It routes incoming files into structured folders under `~/Desktop/FileManager` using user-defined keyword rules, file extensions, text extraction, OCR, and statistical text classification—plus optional automatic Google Drive backup for certificates.

---

## 1. Program Flow Diagram

```mermaid
flowchart TD
    A["Input File (CLI / organize API / Desktop 4D_Pocket Watcher)"] --> B{"Explicit Destination Provided?"}
    B -- Yes --> C["Save rule: add_rule(stem or keyword, dest)"]
    C --> M["Check Duplicate Filename: get_unique_document()"]
    B -- No --> D{"Memory Rule Match? find_rule(filename)"}
    D -- Yes --> M
    D -- No --> E{"Extension Check"}
    E -- ".pptx / .ppt" --> F["Route to presentations/"]
    E -- ".zip / .tar / .gz / .bz2 / .7z / .rar" --> G["Route to archives/"]
    E -- ".png / .jpg / .jpeg / .webp / .bmp / .tiff / .gif" --> H["Extract OCR Text: extract_img_text()"]
    H --> I{"Text Found & Confident? _is_confident_prediction()"}
    I -- Yes --> K["Route to predicted category folder"]
    I -- No --> J["Route to images/"]
    E -- ".pdf / .docx / .doc / .csv / .txt" --> L["Extract Text: extract_text() (with OCR fallback for scanned PDFs)"]
    L --> N{"Confident Prediction? _is_confident_prediction()"}
    N -- Yes --> K
    N -- No --> O{"Interactive CLI Mode?"}
    O -- Yes --> P["Prompt user for folder & save rule"]
    O -- No --> Q["Fallback to other/"]
    F --> M
    G --> M
    J --> M
    K --> M
    P --> M
    Q --> M
    M --> R["Move file to ~/Desktop/FileManager/<category>/"]
    R --> S{"Destination folder == certificates?"}
    S -- Yes --> T["Upload to Google Drive: upload_to_gdrive()"]
    S -- No --> U["Done"]
    T --> U
```

---

## 2. High-Level Execution Flow

- **Step 1 — Intake**: A file enters either through the interactive CLI (`backend.main`), the programmatic `organize()` function, or the background Desktop folder watcher (`watch_folder.py` watching `~/Desktop/4D_Pocket`).
- **Step 2 — Priority 1 (Manual Destination)**: If a destination is explicitly provided, LibManage moves the file there and remembers the rule in `rules.json`.
- **Step 3 — Priority 2 (Memory Lookup)**: `find_rule()` checks if any saved keyword in `rules.json` is a case-insensitive substring of the filename.
- **Step 4 — Priority 3 & 4 (Extension Routing)**: Presentations (`.pptx`, `.ppt`) go directly to `presentations/`, and archives (`.zip`, `.tar`, `.gz`, `.bz2`, `.7z`, `.rar`) go directly to `archives/`.
- **Step 5 — Priority 5 (Image OCR + Classification)**: Images are scanned with Tesseract OCR. If readable text produces a confident prediction, the image is routed to that document category (e.g., `certificates/`); otherwise it goes to `images/`.
- **Step 6 — Priority 6 (Document Text Extraction + Classification)**: Supported documents (`.pdf`, `.docx`, `.doc`, `.csv`, `.txt`) have text extracted (with automatic 200-DPI OCR fallback for scanned PDFs) and are classified across 30 categories using TF-IDF + Logistic Regression. Low-confidence or unreadable files fall back to `other/` (or prompt the user in interactive CLI mode).
- **Step 7 — Collision-Safe Move**: `get_unique_document()` auto-renames duplicates (`file_1.pdf`, `file_2.pdf`) so existing files are never overwritten, then moves the file into `~/Desktop/FileManager/<category>/`.
- **Step 8 — Google Drive Sync (Certificates)**: Whenever a file lands in `certificates/`, `upload_to_gdrive()` uploads a copy to the configured Google Drive folder.

---

## 3. Project Components

- **`watch_folder.py`** — Polls `~/Desktop/4D_Pocket` in the background, waits for newly dropped files to finish copying, skips hidden/temporary files, and calls `organize()`.
- **`backend/main.py`** — Main application entry point providing both the interactive terminal CLI (`main()`) and the programmatic API (`organize()`).
- **`backend/upload_file.py`** — Handles interactive terminal prompts for selecting a source file and optional destination folder under `~/Desktop/FileManager`.
- **`backend/put_to_respective_folder.py`** — Core routing orchestrator implementing the 6-level priority waterfall, confidence gating, dynamic category folder creation, duplicate filename auto-renaming, and the Google Drive hook.
- **`backend/memory/memory.py`** — Manages persistent keyword-to-folder rules stored in root `rules.json` (bootstrapped safely from `rules.json.example`).
- **`backend/extractor/text_extractor.py`** — Extracts text from PDFs (embedded text + scanned PDF OCR fallback), DOCX/DOC, PPTX, images (OCR), and CSV/TXT files.
- **`backend/classifier/classification.py`** — Loads and validates `training_data.csv`, trains/caches the TF-IDF + Logistic Regression pipeline in `document_classifier.joblib`, and returns category predictions with probability scores.
- **`backend/classifier/training_data.csv`** — Labeled dataset containing 633 training examples across 30 document categories.
- **`backend/uploader.py`** — Authenticates with the Google Drive v3 API using `nomies.json` and `token.json` and uploads certificate files to the target Drive folder.

---

## 4. Complete Function Reference

### `watch_folder.py`
- **`is_ready_file(path)`**: Returns `True` only if `path` is a regular file, does not start with `.` (skips `.DS_Store`), and does not end with a partial-download extension (`.crdownload`, `.part`, `.download`, `.tmp`).
- **`wait_until_stable(path, delay=0.2)`**: Checks the file size before and after a short `0.2s` pause so files still being copied by macOS Finder are not moved prematurely.
- **`process_inbox(watch_dir)`**: Iterates through `watch_dir`, filters with `is_ready_file()` and `wait_until_stable()`, calls `organize(item)` on each ready file, logs results, and returns moved paths.
- **`watch(watch_dir=DEFAULT_WATCH_DIR, poll_interval=2.0)`**: Creates `~/Desktop/4D_Pocket` if missing and runs `process_inbox()` in a loop every `poll_interval` seconds until `Ctrl+C`.
- **`main()`**: Parses optional `--watch-dir` and `--interval` CLI flags and starts `watch()`.

### `backend/main.py`
- **`organize(file_path, destination=None)`**: Non-interactive programmatic entry point that delegates directly to `put_file(file_path, destination)` (`interactive=False`).
- **`main()`**: Interactive CLI entry point; calls `get_file()` and `get_destination()`, optionally prompts for a keyword to save via `add_rule()`, and runs `put_file(..., interactive=True)`.

### `backend/upload_file.py`
- **`get_file()`**: Prompts the user for a file path in the terminal, expands `~`, verifies the file exists, and returns a `Path` (or raises `FileNotFoundError`).
- **`get_destination()`**: Prompts the user for a destination subfolder name under `~/Desktop/FileManager`; returns `None` if skipped, or creates and returns the `Path`.

### `backend/memory/memory.py`
- **`init_rules_if_missing()`**: Safely creates root `rules.json` from `rules.json.example` on fresh setups if `rules.json` does not exist yet (never overwrites existing rules).
- **`load_rules(rules_file=None)`**: Loads JSON rules from root `rules.json` (or a custom path); returns `{"rules": []}` if the file is missing.
- **`add_rule(keyword, destination, rules_file=None)`**: Appends a new `{keyword, destination}` rule to `rules.json` while preventing case-insensitive duplicate keywords.
- **`find_rule(keyword, rules_file=None)`**: Checks whether any saved rule's keyword appears (case-insensitively) inside the given filename and returns its saved destination path or `None`.

### `backend/extractor/text_extractor.py`
- **`extract_pdf_text(file_path)`**: Opens PDFs with PyMuPDF (`fitz`) to extract embedded text; if empty (`not text.strip()`), renders each page at 200 DPI and runs Tesseract OCR.
- **`extract_docx_text(file_path)`**: Extracts plain text from `.docx`/`.doc` files using `pypandoc`, with automatic fallback to `python-docx` paragraph extraction if Pandoc fails.
- **`extract_img_text(file_path)`**: Opens an image safely with Pillow (`with Image.open(...)`) and extracts text via `pytesseract.image_to_string()`.
- **`extract_pptx_text(file_path)`**: Reads text frames and table cells across all slides in a `.pptx` presentation using `python-pptx`.
- **`extract_plain_text(file_path)`**: Reads `.csv` and `.txt` files directly as UTF-8 text (ignoring decode errors).
- **`extract_text(file_path)`**: Dispatcher that checks file existence, handles 0-byte empty files cleanly (`""`), routes by extension to the appropriate extractor, and raises `ValueError` for unsupported types.

### `backend/classifier/classification.py`
- **`load_dataset(dataset_path=DATASET_PATH)`**: Reads `training_data.csv`, validates `text` and `label` columns, strips whitespace, drops empty rows, and enforces at least 2 samples per category.
- **`build_pipeline()`**: Constructs the `scikit-learn` `Pipeline` combining `TfidfVectorizer(stop_words='english')` and `LogisticRegression()`.
- **`train_classifier(dataset_path=DATASET_PATH)`**: Splits the dataset 80/20 (stratified, `random_state=42`), fits the pipeline, and returns `(clf, (X_test, y_test))`.
- **`_is_saved_model_fresh()`**: Returns `True` if `document_classifier.joblib` exists and its modification time is at least as recent as `training_data.csv`.
- **`get_model()`**: Lazily loads the cached model from memory or `document_classifier.joblib`; automatically retrains and saves a fresh `.joblib` file if missing, corrupted, or older than `training_data.csv`.
- **`__getattr__(name)`**: Supports lazy `module.model` attribute access by calling `get_model()`.
- **`classify_document(text)`**: Returns the predicted category string for non-empty text, or `"other"` for empty/non-string input.
- **`predict_document(text)`**: Returns a dictionary with `"category"`, `"confidence"` (top probability rounded to 4 decimals), and `"probabilities"` (full class probability map).

### `backend/put_to_respective_folder.py`
- **`_is_confident_prediction(prediction, min_confidence=CONFIDENCE_THRESHOLD)`**: Accepts a prediction if `confidence >= 0.15`, or if the top probability is `>= 0.075` and at least `1.5x` the second-highest probability (handles noisy OCR across 30 classes).
- **`get_unique_document(destination_folder, source)`**: Generates `{stem}_{count}{suffix}` (`_1`, `_2`, ...) whenever a file with the same name already exists in `destination_folder`.
- **`put_file(file_path, dest_loca=None, interactive=False)`**: Executes the 6-level routing waterfall, creates the destination folder if needed, resolves filename collisions, moves the file via `shutil.move()`, and triggers `upload_to_gdrive()` if the file landed in `certificates/`.

### `backend/uploader.py`
- **`get_drive_service()`**: Loads `token.json`, refreshes expired OAuth tokens automatically, or runs the browser OAuth flow using `nomies.json` on first setup, then returns a Google Drive v3 client.
- **`get_or_create_folder(service, folder_name)`**: Searches Google Drive for an existing non-trashed folder matching `folder_name`, or creates it and returns its Drive folder ID.
- **`upload_to_gdrive(file_path, folder_name="certificates", folder_id=CERTIFICATES_FOLDER_ID)`**: Uploads the local file into the target Google Drive folder using resumable `MediaFileUpload` and returns the created Drive file ID.

---

## 5. Supported Formats & Categories

- **Document Formats**: `.pdf` (embedded text + scanned OCR), `.docx`, `.doc`, `.csv`, `.txt`
- **Image Formats (OCR)**: `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tiff`, `.gif`
- **Direct Extension Formats**: `.pptx`, `.ppt` $\rightarrow$ `presentations/`; `.zip`, `.tar`, `.gz`, `.bz2`, `.7z`, `.rar` $\rightarrow$ `archives/`
- **30 Classifier Categories**:
  - Original 5: `resume`, `certificate`, `project`, `marksheet`, `report`
  - Expanded 25: `assignment`, `bank_statement`, `contract`, `ebook`, `form`, `id_document`, `insurance_policy`, `invoice`, `legal_notice`, `letter`, `manual`, `medical_record`, `meeting_minutes`, `notes`, `offer_letter`, `payslip`, `presentation`, `proposal`, `question_paper`, `receipt`, `research_paper`, `spreadsheet`, `syllabus`, `tax_document`, `travel_itinerary`

---

## 6. Installation & System Requirements

- **System Dependencies (macOS)**:
  ```bash
  brew install pandoc tesseract
  ```
- **Python Environment**:
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
  ```
- **Development / Testing Dependencies**:
  ```bash
  python -m pip install -r requirements-dev.txt
  ```
- **Memory Rules Setup (Optional)**:
  - Root `rules.json` is auto-created from `rules.json.example` on first run if missing.

---

## 7. Running the Program

- **Desktop Folder Watcher (`~/Desktop/4D_Pocket` $\rightarrow$ `~/Desktop/FileManager`)**:
  ```bash
  ./venv/bin/python -m watch_folder
  ```
- **Interactive CLI**:
  ```bash
  ./venv/bin/python -m backend.main
  ```
- **Programmatic Python API**:
  ```python
  from backend.main import organize

  moved_path = organize("/path/to/document.pdf")
  print(f"Moved to: {moved_path}")
  ```
- **Google Drive First-Time Auth** (requires your OAuth client JSON at `nomies.json`):
  ```bash
  ./venv/bin/python -c "from backend.uploader import get_drive_service; get_drive_service()"
  ```

---

## 8. Testing

- **Run the Full Test Suite (86 tests)**:
  ```bash
  ./venv/bin/python -m pytest tests/ -v
  ```
- **Test Modules**:
  - `tests/test_classification.py` — Dataset validation, 30-category coverage, `.joblib` persistence, and prediction checks.
  - `tests/test_file_routing.py` — 6-level routing priority, confidence gating, noisy OCR margin, dynamic folders, and duplicate renaming.
  - `tests/test_integration.py` — End-to-end `main()` and `organize()` workflows.
  - `tests/test_memory.py` — `rules.json` loading, duplicate prevention, case-insensitive matching, and template bootstrapping.
  - `tests/test_text_extractor.py` — PDF, scanned PDF OCR, DOCX, PPTX, PNG/JPEG/WEBP/GIF OCR, CSV, and empty/corrupted files.
  - `tests/test_upload_file.py` — CLI input validation and destination creation.
  - `tests/test_watch_folder.py` — `4D_Pocket` inbox polling and ignored temporary/hidden file handling.
