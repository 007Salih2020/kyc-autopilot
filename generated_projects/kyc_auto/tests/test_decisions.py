"""Tests for the recommendation / decision builder."""
import pytest
from src.policies.rules import evaluate_sanctions, evaluate_pep, evaluate_adverse_media
from src.tools.recommendation import build_recommendation
from src.models.decision import DecisionOutcome


def test_clean_application_approves():
    rules = [
        evaluate_sanctions(False),
        evaluate_pep(False),
        evaluate_adverse_media("none"),
    ]
    rec = build_recommendation(rules, risk_score=5, confidence_score=0.97, missing_documents=[])
    assert rec["outcome"] == DecisionOutcome.APPROVE
    assert rec["human_review_required"] is False


def test_sanctions_hit_routes_to_review():
    rules = [evaluate_sanctions(True, "SDN match")]
    rec = build_recommendation(rules, risk_score=60, confidence_score=0.95, missing_documents=[])
    assert rec["outcome"] == DecisionOutcome.REVIEW
    assert rec["human_review_required"] is True


def test_pep_hit_routes_to_review():
    rules = [evaluate_pep(True, "PEP match")]
    rec = build_recommendation(rules, risk_score=25, confidence_score=0.95, missing_documents=[])
    assert rec["outcome"] == DecisionOutcome.REVIEW
    assert rec["human_review_required"] is True


def test_missing_documents_routes_to_review():
    rules = []
    rec = build_recommendation(rules, risk_score=0, confidence_score=0.99, missing_documents=["passport"])
    assert rec["outcome"] == DecisionOutcome.REVIEW
    assert rec["human_review_required"] is True


def test_low_confidence_routes_to_review():
    rules = []
    rec = build_recommendation(rules, risk_score=10, confidence_score=0.70, missing_documents=[])
    assert rec["outcome"] == DecisionOutcome.REVIEW
    assert rec["human_review_required"] is True


def test_high_risk_score_routes_to_review():
    rules = []
    rec = build_recommendation(rules, risk_score=80, confidence_score=0.95, missing_documents=[])
    assert rec["outcome"] == DecisionOutcome.REVIEW
    assert rec["human_review_required"] is True
