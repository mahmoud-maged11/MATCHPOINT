
import pytest
from scrapers.sources.egyincs_mapper import EgyincsMapper


@pytest.mark.parametrize("slugs,title,expected", [
    (
        ["internship", "job", "graduate-internship", "full-time"],
        "Motorola Solutions Egypt System Engineer",
        "job",
    ),
    (
        ["internship", "freelance", "winter-internship", "student-internship"],
        "\u062a\u062f\u0631\u064a\u0628 \u0627\u0648\u0646\u0644\u0627\u064a\u0646 Banque Misr Online Sessions",
        "internship",
    ),
    (
        ["job", "full-time", "student-internship"],
        "Olam SVI Storekeeper - Fresh graduate or student",
        "job",
    ),
    (
        ["internship", "job", "full-time", "summer-internship", "student-internship"],
        "BayanTech Egypt Career Summit",
        "event",
    ),
    (
        ["job", "full-time", "student-internship"],
        "Olam SVI Electrical/Mechanical Maintenance Engineer (Student/Recent Graduate)",
        "job",
    ),
    (
        ["job", "full-time", "student-internship"],
        "Olam SVI production Engineer (Student/Recent Graduate)",
        "job",
    ),
    (
        ["job", "part-time", "student-internship"],
        "Siemens Mobility Egypt Training & Education Working Student",
        "job",
    ),
])
def test_observed_classification(slugs, title, expected):
    terms = {"jobs-type": [{"slug": s} for s in slugs]}
    assert EgyincsMapper.extract_opportunity_type(
        terms, title, "jobs"
    ) == expected


@pytest.mark.parametrize("slugs,title", [
    ([], "New and Renewable Energy Authority - NREA"),
    (
        ["internship", "job", "student-internship"],
        "Lamar Egypt Internships & Jobs",
    ),
])
def test_unresolved_classification(slugs, title):
    terms = {"jobs-type": [{"slug": s} for s in slugs]}
    with pytest.raises(ValueError):
        EgyincsMapper.extract_opportunity_type(
            terms, title, "jobs"
        )


@pytest.mark.parametrize("description,expected", [
    ("Apply for this job", "job"),
    (
        "\u0645\u0646 \u0641\u0636\u0644\u0643 "
        "\u0642\u0645 \u0628\u0645\u0644\u0626 "
        "\u0627\u0644\u0646\u0645\u0648\u0630\u062c "
        "\u0627\u0644\u062a\u0627\u0644\u064a "
        "\u0644\u0644\u062a\u0642\u062f\u0645 "
        "\u0644\u0644\u0648\u0638\u064a\u0641\u0629",
        "job",
    ),
    ("Apply for this job or apply for an internship", None),
    ("Company information", None),
    (None, None),
])
def test_mixed_application_evidence(description, expected):
    terms = {"jobs-type": [
        {"slug": "job"},
        {"slug": "internship"},
        {"slug": "student-internship"},
    ]}

    args = (terms, "Internships & Jobs", "jobs")

    if expected is None:
        with pytest.raises(ValueError):
            EgyincsMapper.extract_opportunity_type(
                *args, description=description
            )
    else:
        assert EgyincsMapper.extract_opportunity_type(
            *args, description=description
        ) == expected
