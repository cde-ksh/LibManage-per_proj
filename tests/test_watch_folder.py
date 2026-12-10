import shutil
from pathlib import Path

import backend.memory.memory as memory_module
import backend.put_to_respective_folder as put_module
import watch_folder

TEST_DATA_DIR = Path(__file__).resolve().parent / "test_data"


def test_process_inbox_organizes_ready_files_and_skips_ignored(tmp_path, monkeypatch):
    inbox = tmp_path / "Desktop_Inbox"
    inbox.mkdir()

    fm_dir = tmp_path / "filemanager"
    fm_dir.mkdir()

    monkeypatch.setattr(put_module, "BASE_DIR", fm_dir)
    monkeypatch.setattr(put_module, "OTHER_DIR", fm_dir / "other")
    monkeypatch.setattr(
        put_module,
        "FOLDERS",
        {
            "resume": fm_dir / "resume",
            "other": fm_dir / "other",
        },
    )
    monkeypatch.setattr(memory_module, "MEMORY_FILE", tmp_path / "rules.json")

    # Ready file: should be organized into filemanager/resume/
    resume_file = inbox / "candidate_cv.pdf"
    shutil.copy(TEST_DATA_DIR / "resume_sample.pdf", resume_file)

    # Ignored files: hidden and partial download should stay in inbox
    ds_store = inbox / ".DS_Store"
    ds_store.write_text("junk")
    partial = inbox / "downloading.crdownload"
    partial.write_text("partial")

    moved = watch_folder.process_inbox(inbox)

    assert len(moved) == 1
    assert moved[0] == fm_dir / "resume" / "candidate_cv.pdf"
    assert moved[0].exists()
    assert not resume_file.exists()
    assert ds_store.exists()
    assert partial.exists()
