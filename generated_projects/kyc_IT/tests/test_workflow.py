"""
Integration tests for the KYC LangGraph workflow.
These tests run the full graph in offline/demo mode without a database.
"""
import pytest
from src.agents.kyc_graph import KYCState, build_kyc_graph
from src.models.decision import DecisionOutcome


def _base_state(overrides: dict = {}) -> KYCState:
    state: KYCState = {
        "application_id": "test-001",
        "application_type": "retail",
        "applicant_data": {
            "first_name": "John",
            "last_name": "Doe",
            "full_name": "John Doe",
            "date_of_birth": "1985-03-15",
            "nationality": "GB",
            "nationalities": ["GB"],
            "former_nationalities": [],
            "tax_residency": "GB",
            "tax_residencies": ["GB"],
            "crs_self_certification_completed": True,
            "fatca_form_type": "none",
            "fatca_form_completed": False,
            "postcode": "SW1A1AA",
            "address": "123 High Street, London, SW1A 1AA",
            "purpose_of_account": "Salary and everyday banking",
            "onboarding_channel": "branch_face_to_face",
        },
        "documents": [
            {"document_type": "passport", "filename": "passport.pdf"},
            {"document_type": "utility_bill", "filename": "bill.pdf"},
        ],
        "sanctions_result": None,
        "pep_result": None,
        "adverse_media_result": None,
        "address_result": None,
        "company_registry_result": None,
        "document_analysis_results": [],
        "rule_results": [],
        "missing_documents": [],
        "mismatch_fields": [],
        "risk_score": 0,
        "confidence_score": 1.0,
        "risk_band": "LOW",
        "outcome": "REVIEW",
        "human_review_required": False,
        "reasons": [],
        "triggered_rules": [],
        "evidence_references": [],
        "ai_summary": "",
        "errors": [],
    }
    state.update(overrides)
    return state


def test_clean_retail_approves():
    graph = build_kyc_graph()
    result = graph.invoke(_base_state())
    assert result["outcome"] == DecisionOutcome.APPROVE
    assert result["human_review_required"] is False
    assert result["risk_score"] < 40


def test_sanctions_hit_routes_to_review():
    graph = build_kyc_graph()
    state = _base_state({
        "applicant_data": {
            "first_name": "Viktor",
            "last_name": "Petrov",
            "full_name": "Viktor Petrov",
            "date_of_birth": "1965-04-12",
            "nationality": "RU",
            "postcode": "XX1 1XX",
            "address": "Unknown",
        }
    })
    result = graph.invoke(state)
    assert result["outcome"] == DecisionOutcome.REVIEW
    assert result["human_review_required"] is True
    assert result["sanctions_result"]["hit"] is True


def test_pep_hit_routes_to_review():
    graph = build_kyc_graph()
    state = _base_state({
        "applicant_data": {
            "first_name": "James",
            "last_name": "Thornton",
            "full_name": "James Thornton",
            "nationality": "GB",
            "postcode": "EH11YZ",
            "address": "7 Royal Mile, Edinburgh",
        }
    })
    result = graph.invoke(state)
    assert result["outcome"] == DecisionOutcome.REVIEW
    assert result["pep_result"]["hit"] is True


def test_missing_documents_routes_to_review():
    graph = build_kyc_graph()
    state = _base_state({"documents": []})  # No documents uploaded
    result = graph.invoke(state)
    assert result["outcome"] == DecisionOutcome.REVIEW
    assert len(result["missing_documents"]) > 0


def test_corporate_complex_routes_to_review():
    graph = build_kyc_graph()
    state = _base_state({
        "application_type": "corporate",
        "applicant_data": {
            "company_legal_name": "ACME SOLUTIONS LTD",
            "registration_number": "12345678",
            "country_of_incorporation": "GB",
            "business_postcode": "EC1A1BB",
            "business_address": "1 Business Park, London",
            "industry_type": "Technology Consulting",
            "employee_count": 180,
            "annual_turnover_eur": 24500000,
            "enterprise_size_classification": "medium",
            "trade_registry_record": "Companies House extract ref CH-12345678",
            "responsible_manager": {
                "name": "John Patel",
                "title": "Managing Director",
            },
            "shareholders": [
                {"name": "Jane Smith", "ownership_percentage": 60, "jurisdiction": "GB", "is_corporate": False},
                {"name": "Offshore BV", "ownership_percentage": 40, "jurisdiction": "NL", "is_corporate": True},
            ],
            "authorized_signatories": [
                {"name": "John Patel", "title": "Managing Director", "signing_rule": "sole"},
                {"name": "Sarah Cole", "title": "Finance Director", "signing_rule": "joint"},
            ],
            "beneficial_owners": [
                {"name": "Jane Smith", "is_corporate": False, "jurisdiction": "GB"},
                {"name": "Offshore BV", "is_corporate": True, "jurisdiction": "NL"},
                {"name": "Another Corp", "is_corporate": True, "jurisdiction": "KY"},
                {"name": "Yet Another", "is_corporate": True, "jurisdiction": "BVI"},
            ],
        },
        "documents": [
            {"document_type": "certificate_of_incorporation", "filename": "cert.pdf"},
            {"document_type": "company_registry_extract", "filename": "registry.pdf"},
        ],
    })
    result = graph.invoke(state)
    assert result["outcome"] == DecisionOutcome.REVIEW
    assert any("Enterprise size profile" in ref for ref in result["evidence_references"])
    assert any("Trade registry record declared" in ref for ref in result["evidence_references"])
    assert any("Authorized signatory declarations provided" in ref for ref in result["evidence_references"])


def test_us_person_without_fatca_form_routes_to_review():
    graph = build_kyc_graph()
    state = _base_state({
        "applicant_data": {
            "first_name": "John",
            "last_name": "Miller",
            "full_name": "John Miller",
            "date_of_birth": "1988-01-11",
            "nationality": "US",
            "nationalities": ["US"],
            "tax_residencies": ["US"],
            "place_of_birth_country": "US",
            "national_id_country": "US",
            "fatca_form_type": "none",
            "fatca_form_completed": False,
            "postcode": "10001",
            "address": "11 Madison Ave, New York",
            "purpose_of_account": "Salary and everyday banking",
            "onboarding_channel": "digital_non_face_to_face",
        }
    })
    result = graph.invoke(state)
    assert result["outcome"] == DecisionOutcome.REVIEW
    assert "RULE-011-FATCA" in result["triggered_rules"]


def test_crs_missing_self_cert_routes_to_review():
    graph = build_kyc_graph()
    state = _base_state({
        "applicant_data": {
            "first_name": "Lena",
            "last_name": "Schmidt",
            "full_name": "Lena Schmidt",
            "date_of_birth": "1992-09-21",
            "nationality": "DE",
            "nationalities": ["DE"],
            "tax_residencies": ["DE"],
            "crs_self_certification_completed": False,
            "postcode": "10115",
            "address": "1 Invalidenstrasse, Berlin",
            "purpose_of_account": "Salary and everyday banking",
            "onboarding_channel": "digital_non_face_to_face",
        }
    })
    result = graph.invoke(state)
    assert result["outcome"] == DecisionOutcome.REVIEW
    assert "RULE-012-CRS" in result["triggered_rules"]


def test_fatf_listed_country_routes_to_review():
    graph = build_kyc_graph()
    state = _base_state({
        "applicant_data": {
            "first_name": "Sara",
            "last_name": "Rahimi",
            "full_name": "Sara Rahimi",
            "date_of_birth": "1987-04-03",
            "nationality": "IR",
            "nationalities": ["IR"],
            "tax_residencies": ["IR"],
            "crs_self_certification_completed": True,
            "postcode": "75001",
            "address": "1 Example Street, Paris",
            "purpose_of_account": "Family support / remittances",
            "onboarding_channel": "digital_non_face_to_face",
        }
    })
    result = graph.invoke(state)
    assert result["outcome"] == DecisionOutcome.REVIEW
    assert "RULE-010-FATF" in result["triggered_rules"]


def test_ai_summary_generated():
    graph = build_kyc_graph()
    result = graph.invoke(_base_state())
    assert isinstance(result["ai_summary"], str)
    assert len(result["ai_summary"]) > 10
