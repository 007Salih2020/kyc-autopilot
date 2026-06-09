"""Tests for sanctions screening tool."""
import pytest
from src.tools.sanctions import check_sanctions


def test_exact_sanctions_hit():
    result = check_sanctions("Viktor Petrov")
    assert result["hit"] is True
    assert result["match_score"] == 1.0


def test_no_sanctions_hit():
    result = check_sanctions("Alice Green")
    assert result["hit"] is False
    assert result["match_score"] == 0.0


def test_partial_name_match():
    result = check_sanctions("Viktor Petrov Jr")
    # Should still hit on partial match
    assert result["hit"] is True


def test_case_insensitive():
    result = check_sanctions("VIKTOR PETROV")
    assert result["hit"] is True


def test_company_sanctions_hit():
    result = check_sanctions("Global Trade Holdings Ltd")
    assert result["hit"] is True
