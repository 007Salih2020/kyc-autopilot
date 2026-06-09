"""Tests for risk scoring engine."""
from datetime import datetime, timezone

import pytest
from src.policies.rules import (
    RuleResult,
    evaluate_sanctions,
    evaluate_pep,
    evaluate_adverse_media,
    evaluate_account_purpose,
    evaluate_crs_documentation,
    evaluate_delivery_channel,
    evaluate_document_completeness,
    evaluate_fatca_documentation,
    evaluate_fatf_exposure,
)
from src.tools.risk_scoring import (
    build_kyc_review_schedule,
    calculate_confidence_score,
    calculate_risk_factor_scores,
    calculate_risk_score,
    determine_kyc_review_period_years,
    determine_risk_band,
)


def test_sanctions_hit_adds_risk():
    rules = [evaluate_sanctions(True, "SDN match")]
    score = calculate_risk_score(rules)
    assert score == 60


def test_pep_hit_adds_risk():
    rules = [evaluate_pep(True, "PEP match")]
    score = calculate_risk_score(rules)
    assert score == 25


def test_fatf_call_for_action_adds_risk():
    rules = [
        evaluate_fatf_exposure(
            {
                "call_for_action": [{"country_code": "IR", "name": "Iran"}],
                "increased_monitoring": [],
                "notes": "FATF call-for-action match: IR",
            }
        )
    ]
    score = calculate_risk_score(rules)
    assert score == 30


def test_fatca_missing_form_adds_risk():
    rules = [
        evaluate_fatca_documentation(
            {
                "status": "us_person",
                "recommended_form": "W-9",
                "missing_required_form": True,
                "notes": "W-9 missing",
            }
        )
    ]
    score = calculate_risk_score(rules)
    assert score == 15


def test_crs_missing_self_cert_adds_risk():
    rules = [
        evaluate_crs_documentation(
            {
                "reportable_countries": ["DE"],
                "missing_self_certification": True,
                "notes": "CRS self-certification is missing",
            }
        )
    ]
    score = calculate_risk_score(rules)
    assert score == 10


def test_account_purpose_adds_product_service_risk():
    rules = [evaluate_account_purpose("Investment settlement account")]
    score = calculate_risk_score(rules)
    assert score == 15


def test_delivery_channel_adds_channel_risk():
    rules = [evaluate_delivery_channel("digital_non_face_to_face")]
    score = calculate_risk_score(rules)
    assert score == 8


def test_combined_risk_capped_at_100():
    rules = [
        evaluate_sanctions(True),
        evaluate_pep(True),
        evaluate_adverse_media("high"),
        evaluate_document_completeness("retail", []),
    ]
    score = calculate_risk_score(rules)
    assert score <= 100


def test_no_triggers_zero_risk():
    rules = [
        evaluate_sanctions(False),
        evaluate_pep(False),
        evaluate_adverse_media("none"),
    ]
    score = calculate_risk_score(rules)
    assert score == 0


def test_confidence_penalty_applied():
    rules = [evaluate_document_completeness("retail", [])]  # missing docs
    confidence = calculate_confidence_score(rules, 0.95)
    assert confidence < 0.95


def test_risk_factor_breakdown_groups_scores():
    rules = [
        evaluate_pep(True, "PEP match"),
        evaluate_fatf_exposure(
            {
                "call_for_action": [{"country_code": "IR", "name": "Iran"}],
                "increased_monitoring": [],
                "notes": "FATF call-for-action match: IR",
            }
        ),
        evaluate_account_purpose("Family support / remittances"),
        evaluate_delivery_channel("digital_non_face_to_face"),
    ]
    breakdown = calculate_risk_factor_scores(rules)
    assert breakdown["customer"] == 25
    assert breakdown["geographic"] == 30
    assert breakdown["product_service"] == 10
    assert breakdown["delivery_channel"] == 8


def test_risk_band_very_high():
    assert determine_risk_band(80) == "VERY_HIGH"


def test_risk_band_high():
    assert determine_risk_band(60) == "HIGH"


def test_risk_band_medium():
    assert determine_risk_band(35) == "MEDIUM"


def test_risk_band_low():
    assert determine_risk_band(20) == "LOW"


def test_kyc_review_periods_follow_risk_band():
    assert determine_kyc_review_period_years("LOW") == 5
    assert determine_kyc_review_period_years("MEDIUM") == 3
    assert determine_kyc_review_period_years("HIGH") == 2
    assert determine_kyc_review_period_years("VERY_HIGH") == 1


def test_kyc_review_schedule_for_medium_risk():
    schedule = build_kyc_review_schedule(
        datetime(2026, 4, 5, tzinfo=timezone.utc),
        35,
        as_of_date=datetime(2026, 4, 5, tzinfo=timezone.utc),
    )
    assert schedule["risk_band"] == "MEDIUM"
    assert schedule["kyc_review_period_years"] == 3
    assert schedule["next_kyc_review_due"] == "2029-04-05"
    assert schedule["next_kyc_review_due_display"] == "05.04.2029"
    assert schedule["kyc_review_time_remaining"] == "3 yil kaldi"


def test_kyc_review_schedule_for_high_risk_is_two_years():
    schedule = build_kyc_review_schedule(
        datetime(2026, 4, 5, tzinfo=timezone.utc),
        60,
        as_of_date=datetime(2026, 5, 16, tzinfo=timezone.utc),
    )
    assert schedule["risk_band"] == "HIGH"
    assert schedule["kyc_review_period_years"] == 2
    assert schedule["next_kyc_review_due"] == "2028-04-05"
    assert schedule["kyc_review_time_remaining"] == "1 yil 10 ay 20 gun kaldi"
