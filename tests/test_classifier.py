from src.result_classifier import ClassificationInput, ResultClassifier


def test_low_ocr_confidence_has_priority():
    status, _ = ResultClassifier().classify(
        ClassificationInput(exact_key_found=True, values_equal=True, ocr_confidence=0.52)
    )
    assert status == "OCR_LOW_CONF"


def test_ocr_page_text_candidate_requires_review():
    status, _ = ResultClassifier().classify(
        ClassificationInput(unstructured_ocr_evidence=True, ocr_confidence=0.95)
    )
    assert status == "REVIEW"
