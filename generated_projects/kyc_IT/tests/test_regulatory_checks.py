"""Tests for regulatory screening helpers."""
from src.tools.pep import check_pep
from src.tools.regulatory_checks import (
    assess_crs_relevance,
    assess_fatca_relevance,
    assess_fatf_exposure,
)


def test_self_declared_pep_is_detected():
    result = check_pep(
        "Jane Doe",
        applicant_data={
            "full_name": "Jane Doe",
            "pep_self_declared": True,
            "pep_status": "current",
            "pep_country": "DE",
            "pep_roles": ["Minister"],
        },
    )
    assert result["hit"] is True
    assert result["pep_category"] == "SELF_DECLARED_CURRENT_PEP"


def test_fatca_us_person_requires_w9_when_missing():
    result = assess_fatca_relevance(
        {
            "nationalities": ["US"],
            "tax_residencies": ["US"],
            "place_of_birth_country": "US",
            "fatca_form_type": "none",
            "fatca_form_completed": False,
        }
    )
    assert result["relevant"] is True
    assert result["recommended_form"] == "W-9"
    assert result["missing_required_form"] is True


def test_crs_non_us_tax_residency_requires_self_cert():
    result = assess_crs_relevance(
        {
            "tax_residencies": ["DE", "GB"],
            "crs_self_certification_completed": False,
        }
    )
    assert result["relevant"] is True
    assert result["missing_self_certification"] is True


def test_fatf_exposure_detects_official_list_country():
    result = assess_fatf_exposure(
        {
            "nationalities": ["IR"],
            "former_nationalities": [],
            "tax_residencies": ["IR"],
        }
    )
    assert result["hit"] is True
    assert any(item["country_code"] == "IR" for item in result["call_for_action"])
