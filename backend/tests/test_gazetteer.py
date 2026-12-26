from app.domain.gazetteer import find_place
from app.domain.qualification import qualify


def test_ambiguous_place_goes_to_review():
    assert qualify("Tourism in Lagos", None, []).tier == "low"


def test_clear_place_is_preferred_and_traceable():
    evidence = qualify("From Lagos to Ibadan", None, []).evidence[0]
    assert (evidence["place_id"], evidence["state"]) == ("NG-P007", "Oyo")


def test_alias_is_matched():
    assert find_place("Farming in Ogbomosho")[0].name == "Ogbomoso"
