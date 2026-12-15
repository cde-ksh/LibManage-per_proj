import shutil
from pathlib import Path

import logging

logger = logging.getLogger(__name__)

from backend.upload_file import get_file, get_destination
from backend.classifier.classification import predict_document
from backend.extractor.text_extractor import extract_text
from backend.memory.memory import find_rule, add_rule
from backend.uploader import upload_to_gdrive

CONFIDENCE_THRESHOLD = 0.15


def _is_confident_prediction(prediction, min_confidence=CONFIDENCE_THRESHOLD):
    """Accept predictions above threshold or with a clear margin over the runner-up."""
    confidence = prediction.get("confidence", 0.0)
    if confidence >= min_confidence:
        return True

    probs = sorted(prediction.get("probabilities", {}).values(), reverse=True)
    if len(probs) >= 2 and probs[0] >= 0.075 and probs[0] >= 1.5 * probs[1]:
        return True

    return False


def _looks_like_research_paper(text: str) -> bool:
    """Detect academic/research papers when full-text length dilutes TF-IDF confidence."""
    lowered = text.lower()
    if "abstract" not in lowered:
        return False
    markers = (
        "introduction",
        "related work",
        "references",
        "et al.",
        "arxiv",
        "doi:",
        "proceedings",
        "experiments",
        "bibliography",
    )
    hits = sum(1 for marker in markers if marker in lowered)
    return hits >= 2


# FileManager base directory on Desktop
BASE_DIR = Path.home() / "Desktop" / "FileManager"

RESUME_DIR = BASE_DIR / "resume"
IMAGES_DIR = BASE_DIR / "images"
CERTIFICATE_DIR = BASE_DIR / "certificates"
MARKSHEET_DIR = BASE_DIR / "marksheets"
PROJECT_DIR = BASE_DIR / "projects"
PRESENTATION_DIR = BASE_DIR / "presentations"
REPORT_DIR = BASE_DIR / "reports"
RESEARCH_PAPER_DIR = BASE_DIR / "research_papers"
ARCHIVE_DIR = BASE_DIR / "archives"
OTHER_DIR = BASE_DIR / "other"


FOLDERS = {
    "resume": RESUME_DIR,
    "certificate": CERTIFICATE_DIR,
    "certificates": CERTIFICATE_DIR,
    "image": IMAGES_DIR,
    "images": IMAGES_DIR,
    "marksheet": MARKSHEET_DIR,
    "marksheets": MARKSHEET_DIR,
    "project": PROJECT_DIR,
    "projects": PROJECT_DIR,
    "presentation": PRESENTATION_DIR,
    "presentations": PRESENTATION_DIR,
    "report": REPORT_DIR,
    "reports": REPORT_DIR,
    "research_paper": RESEARCH_PAPER_DIR,
    "research_papers": RESEARCH_PAPER_DIR,
    "archive": ARCHIVE_DIR,
    "archives": ARCHIVE_DIR,
    "other": OTHER_DIR
}


IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".gif"
}

PRESENTATION_EXTENSIONS = {
    ".pptx", ".ppt"
}

ARCHIVE_EXTENSIONS = {
    ".zip", ".tar", ".gz", ".bz2", ".7z", ".rar"
}

def get_unique_document(destination_folder, source):
    destination = destination_folder / source.name
    count = 1

    while destination.exists():
        destination = destination_folder / f"{source.stem}_{count}{source.suffix}"
        count += 1
    return destination


def put_file(file_path, dest_loca=None, interactive=False):
    source = Path(file_path)

    if not source.is_file():
        raise FileNotFoundError(
            f"File does not exist: {source}"
        )

    # Priority 1: User-provided destination
    if dest_loca is not None:
        destination_folder = Path(dest_loca)
        add_rule(source.stem, destination_folder)

    else:
        # Priority 2: Previously saved memory rule
        rem_dest = find_rule(source.name)

        if rem_dest is not None:
            destination_folder = Path(rem_dest)

        else:

            extension = source.suffix.lower()

            # Priority 3: Direct routing for presentations
            if extension in PRESENTATION_EXTENSIONS:
                document_type = "presentation"

            # Priority 4: Direct routing for archives
            elif extension in ARCHIVE_EXTENSIONS:
                document_type = "archives"

            # Priority 5: OCR and ML classification for images
            elif extension in IMAGE_EXTENSIONS:
                try:
                    text = extract_text(str(source))

                    if isinstance(text, str) and text.strip():
                        prediction = predict_document(text)
                        if _is_confident_prediction(prediction):
                            document_type = prediction["category"]
                        else:
                            document_type = "image"
                    else:
                        document_type = "image"

                except Exception as exc:
                    logger.warning(
                        "Could not extract text from image %s: %s: %s. "
                        "Routing to images.",
                        source.name,
                        type(exc).__name__,
                        exc
                    )
                    document_type = "image"

            # Priority 6: ML classification for other supported documents
            else:
                try:
                    text = extract_text(str(source))
                    prediction = predict_document(text)
                    if _is_confident_prediction(prediction):
                        document_type = prediction["category"]
                    elif _looks_like_research_paper(text):
                        document_type = "research_paper"
                    elif interactive:
                        print(f"Low confidence ({prediction['confidence']:.2f}) for '{source.name}'.")
                        user_destination = get_destination()
                        if user_destination is not None:
                            destination_folder = user_destination
                            add_rule(source.stem, destination_folder)
                            document_type = None
                        else:
                            document_type = "other"
                    else:
                        document_type = "other"

                except Exception as exc:
                    logger.warning(
                        "Could not process %s: %s: %s. "
                        "Routing to other.",
                        source.name,
                        type(exc).__name__,
                        exc
                    )
                    document_type = "other"

            if document_type is not None:
                destination_folder = FOLDERS.get(
                    document_type,
                    BASE_DIR / document_type
                )

    # Create destination directory if it does not exist
    destination_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    destination = destination_folder / source.name


    # Prevent accidental overwriting
    if destination.exists():
        destination = get_unique_document(destination_folder, source)
        # raise FileExistsError(
        #     f"A file with this name already exists: {destination}"
        # )
    

    # Move file safely
    shutil.move(
        str(source),
        str(destination)
    )

    if destination_folder.name == "certificates":
        try:
            upload_to_gdrive(destination, folder_name="certificates")
        except Exception as exc:
            logger.warning(
                "Moved locally, but Google Drive upload failed for %s: %s",
                destination.name,
                exc,
            )

    return destination


if __name__ == "__main__":
    uploaded_file = get_file()
    destination = get_destination()

    moved_file = put_file(
        uploaded_file,
        destination,
        interactive=True
    )

    print(f"File moved successfully to: {moved_file}")
