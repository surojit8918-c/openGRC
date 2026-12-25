"""Small business rules from the requirements that the AI module needs. Plain code, no AI."""

from __future__ import annotations

FREQUENCIES = [
    "Annual",
    "Quarterly",
    "Monthly",
    "Weekly",
    "Daily",
    "Many times a day",
    "As needed",
]
NATURES = ["Preventive", "Detective"]
METHODS = ["Manual", "Automated"]
DEFAULT_SEVERITIES = ["Low", "Medium", "High", "Critical"]
OVERALL_RATINGS = ["Satisfactory", "Needs improvement", "Unsatisfactory"]

DEFAULT_SAMPLE_SIZE = {
    "Annual": 1,
    "Quarterly": 2,
    "Monthly": 2,
    "Weekly": 5,
    "Daily": 25,
    "Many times a day": 40,
    "As needed": 25,
}


def risk_score(impact: int, likelihood: int) -> int:
    return impact * likelihood


def risk_rating(score: int) -> str:
    if score <= 4:
        return "Low"
    if score <= 9:
        return "Medium"
    if score <= 14:
        return "High"
    return "Critical"


def default_sample_size(frequency: str) -> int:
    return DEFAULT_SAMPLE_SIZE[frequency]
