import pytest

from ai_engine.extractors.experience import extract_experience
from ai_engine.extractors.location import parse_location, remote_type
from ai_engine.extractors.qualifications import QualificationMatcher
from ai_engine.extractors.salary import extract_salary, parse_salary_fields
from ai_engine.extractors.skills import SkillMatcher
from ai_engine.extractors.title import clean_title, normalize_title, seniority
from ai_engine.preprocessing import clean, strip_html
from database.seeds import load_qualifications, load_taxonomy


@pytest.fixture(scope="module")
def matcher():
    return SkillMatcher(load_taxonomy())


def names(m, text):
    return {x.skill for x in m.extract(text)}


def test_basic_and_symbol_skills(matcher):
    s = names(matcher, "Experience with C#, .NET Core, Node.js, scikit-learn, CI/CD and C++ is required.")
    assert {"C#", ".NET", "Node.js", "scikit-learn", "CI/CD", "C++"} <= s


def test_hyphen_space_variants(matcher):
    assert "Machine Learning" in names(matcher, "Strong machine-learning background")
    assert "scikit-learn" in names(matcher, "scikit learn and pandas")


def test_ambiguous_go_rejected_in_prose(matcher):
    assert "Go" not in names(matcher, "Go ahead and apply today. We go above and beyond.")
    assert "Go" in names(matcher, "Languages: Python, Go, Rust.")


def test_ambiguous_r_and_c(matcher):
    assert "R" not in names(matcher, "Section R of the contract. Plan C is fine.")
    assert "R" in names(matcher, "Proficiency in Python, R and SQL")
    assert "C" in names(matcher, "Programming in C, C++ and Python")


def test_excel_requires_context(matcher):
    assert "Microsoft Excel" not in names(matcher, "You will Excel in a fast-paced team.")
    assert "Microsoft Excel" in names(matcher, "Tools: SQL, Excel, Tableau")


def test_required_vs_optional(matcher):
    res = {m.skill: m.is_required for m in matcher.extract(
        "Requirements: Python is required.\nNice to have: Kubernetes experience.")}
    assert res["Python"] is True
    assert res["Kubernetes"] is False


def test_lookup(matcher):
    assert matcher.lookup("sklearn") == "scikit-learn"
    assert matcher.lookup("K8s") == "Kubernetes"
    assert matcher.lookup("totally unknown") is None


@pytest.mark.parametrize("text,lo,hi,cur,period", [
    ("Salary: $120,000 - $150,000 per year", 120000, 150000, "USD", "year"),
    ("Pay: £45k-£55k", 45000, 55000, "GBP", "year"),
    ("€60.000–€75.000 salary", 60000, 75000, "EUR", "year"),
    ("$45 - $60 per hour", 45, 60, "USD", "hour"),
    ("Compensation 90-110k USD", 90000, 110000, "USD", "year"),
    ("PKR 150,000 per month salary", 150000, 150000, "PKR", "month"),
    ("Salary 18-24 LPA", 1800000, 2400000, "INR", "year"),
])
def test_salary(text, lo, hi, cur, period):
    s = extract_salary(text)
    assert s and s["min"] == lo and s["max"] == hi and s["currency"] == cur and s["period"] == period


def test_salary_negative():
    assert extract_salary("We have 3-5 years experience and 200 employees") is None


def test_salary_fields():
    s = parse_salary_fields("50,000", "70000", "eur", "Yearly")
    assert s["min"] == 50000 and s["period"] == "year" and s["currency"] == "EUR"
    h = parse_salary_fields("30", "40", "USD", "hourly")
    assert h["annual_min"] == 30 * 2080


@pytest.mark.parametrize("text,lo,hi", [
    ("3-5 years of experience in Python", 3, 5),
    ("Minimum of five years professional experience", 5, None),
    ("5+ yrs exp with SQL", 5, None),
])
def test_experience(text, lo, hi):
    e = extract_experience(text)
    assert e["min"] == lo and e["max"] == hi


def test_experience_negative():
    assert extract_experience("The company was founded 20 years ago") is None


def test_qualifications():
    q = QualificationMatcher(load_qualifications())
    res = {x.name: x for x in q.extract("MSc in Computer Science required. AWS Certified Solutions Architect preferred.")}
    assert res["Master's degree"].is_required is True
    assert "Computer Science" in res["Master's degree"].field_of_study
    assert res["AWS Certified Solutions Architect"].is_required is False
    assert not q.extract("Proficient with MS Office and master data management")


def test_location_parsing():
    assert parse_location("Berlin, Germany")["country_code"] == "DE"
    loc = parse_location("Austin, TX")
    assert loc["country_code"] == "US" and loc["city"] == "Austin"
    r = parse_location("Remote - UK")
    assert r["remote_type"] == "remote" and r["country_code"] == "GB"
    assert remote_type("Hybrid, 2 days in office") == "hybrid"


def test_title_and_seniority():
    assert clean_title("Senior Data Scientist (m/w/d)") == "Senior Data Scientist"
    assert normalize_title("Sr. ML Engineer") == "senior machine learning engineer"
    assert seniority("Junior Data Analyst") == "junior"
    assert seniority("Data Analyst", exp_min=6) == "senior"
    assert seniority("Machine Learning Intern") == "intern"


def test_html_cleaning():
    assert "Python" in strip_html("<ul><li>Python</li><script>x()</script></ul>")
    assert "x()" not in strip_html("<ul><li>Python</li><script>x()</script></ul>")
    assert clean("A&amp;B   \n\n\n C") == "A&B\n\nC"
