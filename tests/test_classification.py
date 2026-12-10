import pytest
from backend.classifier.classification import classify_document, predict_document, load_dataset, model


def test_classify_empty_string():
    assert classify_document("") == "other"


def test_classify_whitespace_only():
    assert classify_document("   \n\t  ") == "other"


def test_classify_none_input():
    assert classify_document(None) == "other"


def test_classify_non_string():
    assert classify_document(12345) == "other"
    assert classify_document(["list", "of", "text"]) == "other"


def test_predict_document_empty():
    res = predict_document("")
    assert res["category"] == "other"
    assert res["confidence"] == 0.0
    assert res["probabilities"] == {}


def test_predict_document_valid():
    sample_resume = "Software Engineer with experience in Python, FastAPI, Docker, and SQL."
    res = predict_document(sample_resume)
    assert "category" in res
    assert "confidence" in res
    assert "probabilities" in res
    assert isinstance(res["confidence"], float)
    assert res["category"] in model.classes_
    # Sum of probabilities should be approximately 1.0
    total_prob = sum(res["probabilities"].values())
    assert pytest.approx(total_prob, abs=1e-2) == 1.0


def test_classify_clear_resume():
    text = "John Doe Curriculum Vitae Education B.S. Computer Science Experience Python Software Developer"
    pred = classify_document(text)
    assert pred == "resume"


def test_classify_clear_certificate():
    text = "Certificate of Completion awarded to student for successfully completing machine learning course"
    pred = classify_document(text)
    assert pred == "certificate"


def test_classify_clear_marksheet():
    text = "Student Examination Marksheet Roll Number Subject Code Marks Grade Total SGPA CGPA"
    pred = classify_document(text)
    assert pred == "marksheet"


def test_report_classification_behavior():
    # Reports should classify as report
    report_text = (
        "Investigative report detailing the sequence of events, forensic evidence collected, "
        "and conclusions regarding an organizational incident."
    )
    res = predict_document(report_text)
    assert res["category"] == "report"
    assert res["confidence"] > 0.25


def test_known_categories_coverage():
    core_categories = {"certificate", "marksheet", "project", "report", "resume"}
    dataset_categories = set(load_dataset()["label"].unique())
    model_categories = set(model.classes_)
    assert core_categories.issubset(model_categories)
    assert model_categories == dataset_categories


@pytest.mark.parametrize(
    "sample_text,expected_category",
    [
        ("Tax Invoice Number INV-2026-0451 Bill To Acme Corp Subtotal Tax GST Total Amount Due Payment Terms Net 30", "invoice"),
        ("Monthly Salary Payslip Employee Name Employee ID Pay Period Basic Pay HRA Allowances Deductions Net Pay", "payslip"),
        ("Monthly Bank Account Statement Account Number Statement Period Opening Balance Deposits Withdrawals Closing Balance", "bank_statement"),
        ("Flight E Ticket Itinerary Passenger Name Booking Reference PNR Departure Arrival Gate Terminal Baggage", "travel_itinerary"),
    ],
)
def test_classify_new_categories(sample_text, expected_category):
    res = predict_document(sample_text)
    assert res["category"] == expected_category
    assert res["confidence"] >= 0.15


def test_load_dataset_missing_columns(tmp_path):
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("content,tag\nhello,resume\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must contain 'text' and 'label'"):
        load_dataset(bad_csv)


def test_load_dataset_empty_records(tmp_path):
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("text,label\n   ,  \n", encoding="utf-8")
    with pytest.raises(ValueError, match="contains no valid records"):
        load_dataset(empty_csv)


def test_load_dataset_insufficient_class_examples(tmp_path):
    small_csv = tmp_path / "small.csv"
    small_csv.write_text("text,label\nhello world,resume\nfoo bar,invoice\nfoo baz,invoice\n", encoding="utf-8")
    with pytest.raises(ValueError, match="at least 2 training examples"):
        load_dataset(small_csv)


def test_model_persistence_saves_and_loads_joblib(tmp_path, monkeypatch):
    import backend.classifier.classification as clf_mod

    model_file = tmp_path / "test_model.joblib"
    monkeypatch.setattr(clf_mod, "MODEL_PATH", model_file)
    monkeypatch.setattr(clf_mod, "_cached_model", None)

    # First call trains and persists to disk
    first_model = clf_mod.get_model()
    assert model_file.exists()
    assert first_model is not None

    # Second call with cleared memory cache should load from joblib without retraining
    monkeypatch.setattr(clf_mod, "_cached_model", None)
    monkeypatch.setattr(
        clf_mod,
        "train_classifier",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("Should load from joblib instead of retraining")),
    )
    loaded_model = clf_mod.get_model()
    assert list(loaded_model.classes_) == list(first_model.classes_)


def test_model_persistence_retrains_when_dataset_newer(tmp_path, monkeypatch):
    import os
    import joblib
    import backend.classifier.classification as clf_mod

    model_file = tmp_path / "stale_model.joblib"
    joblib.dump("stale_placeholder", model_file)
    stale_time = clf_mod.DATASET_PATH.stat().st_mtime - 100
    os.utime(model_file, (stale_time, stale_time))

    monkeypatch.setattr(clf_mod, "MODEL_PATH", model_file)
    monkeypatch.setattr(clf_mod, "_cached_model", None)

    refreshed_model = clf_mod.get_model()
    assert hasattr(refreshed_model, "predict")
    assert model_file.stat().st_mtime >= clf_mod.DATASET_PATH.stat().st_mtime
