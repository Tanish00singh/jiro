import pytest
from httpx import AsyncClient
from backend.models import User, Project
from backend.ml.priority_classifier import PriorityClassifier
from backend.ml.duplicate_detector import DuplicateDetector
from backend.ml.summariser import summarise

@pytest.mark.asyncio
async def test_ai_priority_classifier():
    classifier = PriorityClassifier()
    
    # 1. Deterministic Rule Matching Check
    priority, conf = classifier.predict("CRITICAL: Server is completely down", "Emergency crash")
    assert priority == "CRITICAL"
    assert conf == 1.0

    priority_low, conf_low = classifier.predict("Minor typo in README copyright line", "Trivial spelling error")
    assert priority_low == "LOW"
    assert conf_low == 0.8

    # 2. General Prediction Output Verification
    priority_mid, conf_mid = classifier.predict("Add search filter in sprint board dashboard view", "Feature enhancement request")
    assert priority_mid in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    assert 0.0 <= conf_mid <= 1.0

@pytest.mark.asyncio
async def test_ai_duplicate_detector(db):
    detector = DuplicateDetector()

    # Create dummy mock issue entities
    class MockIssue:
        def __init__(self, id_val, title_val, desc_val):
            self.id = id_val
            self.title = title_val
            self.description = desc_val

    existing = [
        MockIssue(101, "Database connection timeout issue", "Production database is throwing connection timeouts since last release"),
        MockIssue(102, "Typo in navbar footer menu link", "Minor typo in the settings copyright year in the footer menu link")
    ]

    results = detector.detect(
        "Database connection timeout issue on production server",
        "Production database is throwing connection timeouts since last release",
        existing
    )
    assert len(results) == 1
    assert results[0] == 101

    # Test detection with low similarity text -> should return nothing
    no_results = detector.detect(
        "Create developer guides documentation page",
        "Add a page with setup instructions for new developers",
        existing
    )
    assert len(no_results) == 0

@pytest.mark.asyncio
async def test_ai_summariser():
    # Summariser should return non-empty summary
    summary = await summarise("Main database down", "The database has run out of disk space and has shut down all connections. All services are currently failing.")
    assert len(summary) > 0
    assert isinstance(summary, str)
