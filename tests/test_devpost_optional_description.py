from datetime import datetime, timezone

import pytest

from scrapers.sources.devpost_mapper import map_devpost_opportunity


@pytest.mark.parametrize("status", ["upcoming", "open"])
def test_missing_description_policy(status):
    record = {
        "id": 123,
        "url": "https://test-hackathon.devpost.com/",
        "title": "Test Hackathon",
        "invite_only": False,
        "displayed_location": {"location": "Online"},
        "open_state": status,
    }
    observed = datetime.now(timezone.utc)

    if status == "upcoming":
        result = map_devpost_opportunity(record, "<html></html>", observed)
        assert result.description is None
        assert result.opportunity_type == "hackathon"
    else:
        with pytest.raises(ValueError, match="Missing hackathon description"):
            map_devpost_opportunity(record, "<html></html>", observed)

    result = map_devpost_opportunity(
        record,
        '<div id="challenge-description">Verified description</div>',
        observed,
    )
    assert result.description == "Verified description"
