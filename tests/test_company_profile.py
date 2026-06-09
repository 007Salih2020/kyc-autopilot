"""Tests for company profiling helpers."""
from src.tools.company_profile import classify_enterprise_size


def test_micro_enterprise_classification():
    profile = classify_enterprise_size(7, 1_500_000)
    assert profile["classification"] == "micro"


def test_small_enterprise_classification():
    profile = classify_enterprise_size(35, 7_800_000)
    assert profile["classification"] == "small"


def test_medium_enterprise_classification():
    profile = classify_enterprise_size(180, 24_500_000)
    assert profile["classification"] == "medium"


def test_large_enterprise_classification():
    profile = classify_enterprise_size(640, 120_000_000)
    assert profile["classification"] == "large"


def test_undetermined_when_data_missing():
    profile = classify_enterprise_size(None, None)
    assert profile["classification"] == "undetermined"
