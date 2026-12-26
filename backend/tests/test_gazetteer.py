from app.domain.gazetteer import Place, find_places
from app.domain.qualification import qualify
from app.tools.build_gazetteer import add_missing_lgas, build


def line(number, name, feature, code, country="NG", admin="05", population=5000):
    r = [""] * 19
    r[0], r[1], r[2], r[6], r[7] = str(number), name, name, feature, code
    r[8], r[10], r[14] = country, admin, str(population)
    return "\t".join(r)


def test_build_links_states_and_marks_shared_names():
    nigeria = "\n".join([line(1, "Lagos State", "A", "ADM1"), line(2, "Ikeja", "P", "PPL"),
                         line(3, "Lagos", "P", "PPL"), line(4, "Hamlet", "P", "PPL", population=10)])
    result = {p["name"]: p for p in build(nigeria, line(9, "Lagos", "P", "PPL", "PT"))}
    assert set(result) == {"Lagos State", "Ikeja", "Lagos"}
    assert result["Ikeja"]["state"] == "Lagos"
    assert result["Lagos"]["ambiguous"] == "yes"


def test_longest_capitalised_name_wins():
    places = {"port harcourt": Place("a", "Port Harcourt", "Rivers", False),
              "bar": Place("b", "Bar", "X", False)}
    assert [m for _, m in find_places("A bar in Port Harcourt", places)] == ["Port Harcourt"]


def test_single_shared_name_goes_to_review():
    assert qualify("Tourism in Lagos", None, []).tier == "low"


def test_two_places_in_one_state_support_each_other():
    assert qualify("Markets of Akure and Ondo State", None, []).tier == "medium"


def test_missing_official_lgas_are_added():
    places = [{"name": "Obafemi Owode"}]
    report = add_missing_lgas(places, ["Obafemi-Owode", "Ikeja"], set())
    assert report["added"] == ["Ikeja"]
    assert [p["name"] for p in places] == ["Obafemi Owode", "Ikeja"]
