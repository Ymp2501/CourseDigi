from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from coursedigi_backend.api import create_app
from coursedigi_backend.api.stubs import STUBS
from coursedigi_backend.loader import load_cities

from conftest import FIX, base_answers
from ts_shapes import TsTypes

TS = TsTypes()


@pytest.fixture
def client(loaded):
    factory, _ = loaded
    return TestClient(create_app(session_factory=factory, origins=["http://localhost:5173"]))


def assert_shape(value, ts_type):
    errs = TS.check(value, ts_type)
    assert not errs, "\n".join(errs[:20])


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["data"]["roles"] == 8


def test_config_skills(client):
    r = client.get("/config/skills")
    assert r.status_code == 200
    body = r.json()
    assert_shape(body, "SkillsConfig")
    assert body["version"] == 3
    ids = [s["id"] for s in body["skills"]]
    assert ids == ["computer_basics", "internet_email", "typing_english", "excel_basic", "spoken_english", "customer_handling", "accounting_basics", "electrical_wiring"]
    first = body["skills"][0]
    assert first["label"] == {"hi": "कंप्यूटर चलाना आता है", "en": "I can use a computer"}  # label overrides name
    assert "hint" in first and "hint" not in body["skills"][1]  # optional keys omitted, not null


def test_city_search(client):
    def ids(q):
        r = client.get("/cities", params={"q": q})
        assert r.status_code == 200
        assert_shape(r.json(), "City[]")
        return [c["id"] for c in r.json()]

    assert ids("jai") == ["jaipur"]
    assert ids("जय") == ["jaipur"]
    assert ids("banaras") == ["varanasi"]  # alias
    assert ids("बनारस") == ["varanasi"]
    assert ids("भीलवाडा") == ["bhilwara"]  # without nukta still matches भीलवाड़ा
    assert ids("pur") == ["jaipur", "jodhpur"]  # contains
    assert ids("raj") == ["bhilwara", "jaipur", "jodhpur"]  # state prefix
    assert ids("") == [] and ids("   ") == []
    assert client.get("/cities").json() == []


def test_city_search_limit_20(loaded, client, tmp_path):
    factory, _ = loaded
    import json

    cities = [{"id": f"pur_{i:02d}", "name": {"en": f"Pur {i}", "hi": f"पुर {i}"}, "state": {"en": "S", "hi": "S"}} for i in range(30)]
    (tmp_path / "c.json").write_text(json.dumps({"cities": cities}), encoding="utf-8")
    with factory() as s:
        load_cities(s, tmp_path / "c.json")
        s.commit()
    assert len(client.get("/cities", params={"q": "pur"}).json()) == 20


def test_get_city(client):
    r = client.get("/cities/lucknow")
    assert r.status_code == 200
    assert r.json() == {"id": "lucknow", "name": {"hi": "लखनऊ", "en": "Lucknow"}, "state": {"hi": "उत्तर प्रदेश", "en": "Uttar Pradesh"}}
    r = client.get("/cities/atlantis")
    assert r.status_code == 404 and r.json()["code"] == "not_found"


def test_roles(client):
    r = client.get("/roles")
    assert r.status_code == 200
    assert_shape(r.json(), "RoleSummary[]")
    assert [x["id"] for x in r.json()][:3] == ["data_entry", "customer_support", "it_helpdesk"]


PERSONAS = [
    (base_answers(), None),
    (base_answers(qualification="graduate", subject="commerce", budget="5000"), "accounts_assistant"),
    (base_answers(qualification="engineering", english="high", device="own_computer", budget="more", relocation="india", cityId="lucknow"), "qa_tester"),
    (base_answers(qualification="graduate", subject="education", teachingQuals=["bed"], english="low", device="phone", cityId="lucknow", interests=["teaching"]), None),
    (base_answers(qualification="other", english="low", device="phone", cityId="pune"), None),
]


@pytest.mark.parametrize("answers,role_id", PERSONAS)
def test_roadmap_preview_matches_web_types(client, answers, role_id):
    body = {"answers": answers} | ({"roleId": role_id} if role_id else {})
    r = client.post("/roadmap/preview", json=body)
    assert r.status_code == 200, r.text
    data = r.json()
    assert_shape(data, "Roadmap")
    # explicit key-name checks against the TS interfaces
    assert set(data) == TS.keys("Roadmap")
    for role in data["roles"]:
        assert set(role) == TS.keys("RoleMatch")
    for step in data["steps"]:
        assert set(step) <= TS.keys("RoadmapStep") and {"course", "weeks", "after"} <= set(step)
        assert set(step["course"]) <= TS.keys("Course")
    if role_id:
        assert data["selectedRoleId"] == role_id
    if data["selectedRoleId"] is not None:
        assert data["selectedRoleId"] in [x["roleId"] for x in data["roles"]]


def test_roadmap_preview_paid_step_shape(client):
    r = client.post("/roadmap/preview", json={"answers": base_answers(qualification="graduate", subject="commerce", budget="5000"), "roleId": "accounts_assistant"})
    step = next(s for s in r.json()["steps"] if s["course"]["costInr"] > 0)
    assert set(step) == TS.keys("RoadmapStep")  # freeAlternative present
    assert {"whyPaid", "freeAlternativeId", "costNote"} <= set(step["course"])


def test_roadmap_preview_is_the_engine_output(client, snap):
    from coursedigi_backend.recommender import recommend

    a = base_answers(interests=["people"])
    assert client.post("/roadmap/preview", json={"answers": a}).json() == recommend(snap, a, today=client.app.state.today())


@pytest.mark.parametrize(
    "answers",
    [
        base_answers(cityId="old_mock_city"),  # unknown city -> validation
        base_answers(budget="lots"),  # bad enum
        {"qualification": "class12"},  # incomplete
        base_answers(interests=["cooking"]),
    ],
)
def test_roadmap_preview_validation_errors(client, answers):
    r = client.post("/roadmap/preview", json={"answers": answers})
    assert r.status_code == 422
    assert r.json()["code"] == "validation" and r.json()["message"]
    assert_shape(r.json(), "{ code: ApiErrorCode; message?: string }")


def test_malformed_json_is_validation_error(client):
    r = client.post("/roadmap/preview", content=b"{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and r.json()["code"] == "validation"


def test_unknown_skills_ignored_by_api(client):
    r = client.post("/roadmap/preview", json={"answers": base_answers(skills=["old_id", "computer_basics"])})
    assert r.status_code == 200


def test_unknown_path_is_not_found(client):
    r = client.get("/nope")
    assert r.status_code == 404 and r.json() == {"code": "not_found", "message": "Not Found"}


@pytest.mark.parametrize("method,path", STUBS)
def test_out_of_scope_endpoints_are_501(client, method, path):
    r = client.request(method, path.replace("{course_id}", "x"), json={})
    assert r.status_code == 501
    assert r.json() == {"code": "server", "message": "not implemented in v1"}


def test_cors(client):
    r = client.options("/roles", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    r = client.options("/roles", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers


def test_cache_reloads_after_new_load(loaded, client):
    factory, _ = loaded
    assert client.get("/cities/newtown").status_code == 404
    import json
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "c.json"
        p.write_text(json.dumps([{"id": "newtown", "name": {"en": "Newtown", "hi": "न्यूटाउन"}, "state": {"en": "S", "hi": "S"}}]), encoding="utf-8")
        with factory() as s:
            load_cities(s, p)
            s.commit()
    assert client.get("/cities/newtown").status_code == 200
    assert client.get("/cities/jaipur").status_code == 200  # upsert, not replace


def test_course_titles(client):
    r = client.get("/courses", params={"ids": "pmgdisha, nope,incomplete_curated,pmgdisha"})
    assert r.status_code == 200
    assert r.json() == [
        {"id": "pmgdisha", "title": {"hi": "डिजिटल साक्षरता (PMGDISHA)", "en": "Digital literacy (PMGDISHA)"}},
        {"id": "incomplete_curated", "title": {"hi": "घंटे पता नहीं", "en": "Hours unknown"}},  # not recommendable, still titled
    ]
    assert client.get("/courses").json() == []


def test_answers_schema_matches_web_answers_type():
    """Hybrid web mode posts the web `Answers` object as-is, so every key (incl. `trade`) must be accepted."""
    from coursedigi_backend.api.schemas import AnswersIn

    assert {f.alias or n for n, f in AnswersIn.model_fields.items()} == TS.keys("Answers")


def test_roadmap_preview_trade(client):
    a = base_answers(qualification="iti", english="low")
    r = client.post("/roadmap/preview", json={"answers": {**a, "trade": "electrician"}})
    assert r.status_code == 200
    assert "ITI electrician" in r.json()["roles"][0]["reason"]["en"]
    # unknown / mismatched trade values are ignored, not rejected
    plain = client.post("/roadmap/preview", json={"answers": a}).json()
    for bad in ("astronaut", "mechanical", ""):
        r = client.post("/roadmap/preview", json={"answers": {**a, "trade": bad}})
        assert r.status_code == 200 and r.json() == plain


def test_api_accepts_exact_budget_amounts(client):
    r = client.post("/roadmap/preview", json={"answers": base_answers(qualification="graduate", subject="commerce", budget="3500"), "roleId": "accounts_assistant"})
    assert r.status_code == 200
    bad = client.post("/roadmap/preview", json={"answers": base_answers(qualification="graduate", subject="commerce", budget="35.5"), "roleId": "accounts_assistant"})
    assert bad.status_code in (400, 422)
