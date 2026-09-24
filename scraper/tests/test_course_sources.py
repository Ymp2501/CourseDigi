"""Every course adapter's parser against its hand-made fixture, plus plan/follow and idempotent re-parse.

Fixtures are hand-made from knowledge of each API/page; none was captured live (see DATA_NOTES.md).
"""
import pytest

from coursedigi_scraper.config import SourceConfig
from coursedigi_scraper.courses.extract import extract_course_jsonld
from coursedigi_scraper.courses.pipeline import RAW_TABLE, parse_courses
from coursedigi_scraper.courses.registry import COURSE_REGISTRY
from coursedigi_scraper.db import Database

from .conftest import make_course_raw


def parse(cfg, source, fixture, url, query=None):
    return {r.id: r for r in COURSE_REGISTRY[source](cfg).parse(make_course_raw(source, fixture, url, query))}


def test_registry_and_default_enablement(cfg):
    assert set(COURSE_REGISTRY) == {
        "microsoft_learn", "swayam", "nptel", "skill_india_digital", "nielit", "ibm_skillsbuild",
        "google_skillshop", "great_learning", "tcs_ion", "infosys_springboard", "coursera", "edx", "udemy", "firecrawl"}
    for name, cls in COURSE_REGISTRY.items():
        enabled = cfg.courses.sources[name].enabled
        # compliant sources on; opt-in and the paid Firecrawl API off
        assert enabled is (not cls.opt_in and name != "firecrawl"), name


def test_microsoft_learn(cfg):
    recs = parse(cfg, "microsoft_learn", "microsoft_learn_catalog.json",
                 "https://learn.microsoft.com/api/learn/catalog/?locale=en-us&type=modules%2ClearningPaths&level=beginner")
    assert len(recs) == 3  # the "unit" item is ignored
    excel = recs["microsoft_learn_learn_excel_get_started_with_excel"]
    assert excel.title.en == excel.title.hi == "Get started with Excel"
    assert excel.url == "https://learn.microsoft.com/en-us/training/modules/get-started-with-excel/"  # tracking stripped
    assert excel.cost_inr == 0 and excel.cost_note.en == "Free"
    assert excel.total_hours == 0.8 and excel.languages == ["en"] and excel.level == 1
    assert excel.recognition == "industry" and excel.device is None
    assert "badge" in excel.credential.en and excel.credential.hi
    hindi = recs["microsoft_learn_learn_windows_windows_basics"]
    assert hindi.title.en == "विंडोज़ की बुनियादी बातें" and hindi.languages == ["hi"]
    path = recs["microsoft_learn_learn_m365_computer_fundamentals_path"]
    assert path.total_hours == 3.2 and "trophy" in path.credential.en and path.level == 1


def test_microsoft_learn_plan_uses_filters_not_whole_catalogue(cfg):
    reqs = COURSE_REGISTRY["microsoft_learn"](cfg).plan()
    filters = cfg.courses.sources["microsoft_learn"].get("filters")
    locales = cfg.courses.sources["microsoft_learn"].get("locales")
    assert len(reqs) == len(filters) * len(locales)
    for r in reqs:
        assert r.params["level"] == "beginner"
        assert {"product", "role", "subject"} & set(r.params)


def test_swayam_cards(cfg):
    recs = parse(cfg, "swayam", "swayam_explorer.html", "https://swayam.gov.in/explorer?searchText=excel", "excel")
    assert set(recs) == {"swayam_cec26_cs05", "swayam_nou26_ge12"}
    ex = recs["swayam_cec26_cs05"]
    assert ex.provider == "SWAYAM (CEC)" and ex.recognition == "government"
    assert ex.cost_inr == 0 and "exam" in ex.cost_note.en        # platform policy note
    assert ex.total_hours is None                                  # "12 Weeks" -> not hours
    assert ex.search_term == "excel" and ex.source_url.startswith("https://swayam.gov.in/")
    hi = recs["swayam_nou26_ge12"]
    assert hi.title.en == "कंप्यूटर बेसिक्स और टाइपिंग" and hi.languages == ["hi"] and hi.total_hours == 30.0


def test_nptel_cards(cfg):
    recs = parse(cfg, "nptel", "nptel_courses.html", "https://nptel.ac.in/courses?searchText=testing")
    st = recs["nptel_106105171"]
    assert st.url == "https://nptel.ac.in/courses/106105171"
    assert st.provider == "NPTEL (IIT Kharagpur)" and st.recognition == "university"
    assert st.total_hours == 24.0                                  # 8 weeks x 3 h/week
    c = recs["nptel_106106182"]
    assert c.total_hours is None                                   # 2-3 hrs/week -> null
    assert c.languages == ["en", "hi"]


def test_skill_india_digital_embedded_json(cfg):
    recs = parse(cfg, "skill_india_digital", "skill_india_digital.html",
                 "https://www.skillindiadigital.gov.in/courses?searchText=data+entry")
    assert len(recs) == 3  # the nested instructor dict is not a course
    deo = recs["skill_india_digital_sid_deo_0042"]
    assert deo.url == "https://www.skillindiadigital.gov.in/courses/detail/SID-DEO-0042"
    assert deo.cost_inr == 0 and deo.total_hours == 60.0 and deo.languages == ["en", "hi"] and deo.level == 1
    assert deo.provider.startswith("Skill India Digital Hub") and deo.recognition == "government"
    crm = recs["skill_india_digital_sid_crm_0107"]
    assert crm.cost_inr == 1180 and crm.total_hours is None and crm.languages == ["hi"]
    tally = recs["skill_india_digital_sid_tly_0200"]
    assert tally.cost_inr is None and "USD" in tally.cost_note.en and tally.total_hours == 40.0


def test_nielit_table(cfg):
    recs = parse(cfg, "nielit", "nielit_courses.html", "https://www.nielit.gov.in/content/short-term-courses")
    assert len(recs) == 4  # header row skipped
    ccc = recs["nielit_course_computer_concepts_ccc"]
    assert ccc.cost_inr == 590 and ccc.total_hours == 80.0 and ccc.recognition == "government"
    assert ccc.url == "https://www.nielit.gov.in/content/course-computer-concepts-ccc"
    tally = recs["nielit_tally_prime_with_gst"]
    assert tally.cost_inr is None and "+ GST" in tally.cost_note.en and tally.total_hours == 120.0
    hw = recs["nielit_certificate_in_hardware_and_networking"]
    assert hw.cost_inr is None and hw.total_hours is None          # fee range, "3 Months"
    assert recs["nielit_digital_marketing_basics"].cost_inr == 0
    assert all(r.languages is None for r in recs.values())         # not stated -> unknown


def test_ibm_skillsbuild_jsonld(cfg):
    recs = parse(cfg, "ibm_skillsbuild", "ibm_skillsbuild.html",
                 "https://skillsbuild.org/adult-learners/explore-learning?search=customer")
    cs = recs["ibm_skillsbuild_sb_csf_01"]
    assert cs.cost_inr == 0 and cs.total_hours == 2.5 and cs.languages == ["en"] and cs.level == 1
    assert cs.credential.en == "IBM SkillsBuild digital badge" and cs.recognition == "industry"
    it = recs["ibm_skillsbuild_sb_its_02"]
    assert it.total_hours == 6.0 and it.languages == ["en", "hi"]
    assert it.cost_inr == 0 and it.cost_note.en == "Free"          # platform policy (no price in data)


def test_google_skillshop_cards(cfg):
    recs = parse(cfg, "google_skillshop", "google_skillshop.html",
                 "https://skillshop.exceedlms.com/student/catalog/list?search=digital+marketing")
    assert set(recs) == {"google_skillshop_18212", "google_skillshop_99017"}
    assert recs["google_skillshop_18212"].total_hours == 3.0
    dm = recs["google_skillshop_99017"]
    assert dm.total_hours == 40.0 and dm.languages == ["en", "hi"] and dm.recognition == "industry"


def test_great_learning_next_data(cfg):
    recs = parse(cfg, "great_learning", "great_learning_search.html",
                 "https://www.mygreatlearning.com/academy/search?keyword=excel")
    assert set(recs) == {"great_learning_1234", "great_learning_1301", "great_learning_9001"}  # no category
    ex = recs["great_learning_1234"]
    assert ex.cost_inr == 0 and ex.total_hours == 2.5 and ex.level == 1 and ex.recognition == "completion"
    assert ex.url.endswith("/excel-for-beginners")
    assert recs["great_learning_1301"].total_hours == 1.5
    assert recs["great_learning_9001"].cost_inr == 250000          # "₹ 2,50,000" (Indian grouping)


def test_tcs_ion_jsonld_and_search_follow(cfg):
    recs = parse(cfg, "tcs_ion", "tcs_ion_career_edge.html",
                 "https://learning.tcsionhub.in/courses/career-edge-young-professional/")
    ce = recs["tcs_ion_career_edge_young_professional"]
    assert ce.cost_inr == 0 and ce.total_hours == 15.0 and ce.languages == ["en"]
    assert ce.credential.en == "TCS iON digital certificate" and ce.recognition == "industry"

    adapter = COURSE_REGISTRY["tcs_ion"](cfg)
    search = make_course_raw("tcs_ion", "tcs_ion_search.html", "https://learning.tcsionhub.in/?s=tally&post_type=courses")
    cards = {r.id: r for r in adapter.parse(search)}
    assert cards["tcs_ion_tally_prime_with_gst"].cost_inr == 1499
    assert cards["tcs_ion_business_accounting_basics"].cost_inr is None  # $19
    from coursedigi_scraper.courses.models import CourseRequest
    follow = adapter.follow(search, CourseRequest(url=search.url, query="tally"))
    urls = [f.url for f in follow]
    assert len(urls) <= int(cfg.courses.sources["tcs_ion"].get("max_links_per_page"))
    assert urls[0] == "https://learning.tcsionhub.in/courses/tally-prime-with-gst/"
    assert all(u.startswith("https://learning.tcsionhub.in/courses/") for u in urls)  # same host only
    assert all(f.kind == "detail" for f in follow)


def test_infosys_springboard_js_shell_gives_nothing(cfg):
    assert parse(cfg, "infosys_springboard", "infosys_springboard.html",
                 "https://infyspringboard.onwingspan.com/web/en/page/home") == {}


def test_coursera(cfg):
    recs = parse(cfg, "coursera", "coursera_search.json", "https://api.coursera.org/api/courses.v1?q=search&query=excel")
    ex = recs["coursera_excel_basics_data_analysis_ibm"]
    assert ex.url == "https://www.coursera.org/learn/excel-basics-data-analysis-ibm"
    assert ex.provider == "IBM (Coursera)" and ex.recognition == "industry"
    assert ex.total_hours == 12.0 and ex.languages == ["en"]       # primary language only
    assert ex.cost_inr is None                                     # price not in API: never guessed
    assert "subtitles: hi,es" in ex.notes
    assert recs["coursera_customer_service_fundamentals"].total_hours is None  # 2-3 hours/week


def test_edx(cfg):
    recs = parse(cfg, "edx", "edx_courses.json", "https://discovery.edx.org/api/v1/courses/?q=it")
    it = recs["edx_iitbombayx_it101x"]
    assert it.cost_inr == 0 and "audit" in it.cost_note.en and "USD 49.00" in it.notes
    assert it.total_hours == 18.0 and it.languages == ["en"] and it.level == 1
    assert it.description == "Basic troubleshooting and desktop support."
    tally = recs["edx_somex_acc1"]
    assert tally.cost_inr is None and "USD" in tally.cost_note.en  # USD never converted
    assert tally.total_hours is None and tally.languages == ["hi"]  # effort 2-4 -> null


def test_udemy(cfg):
    recs = parse(cfg, "udemy", "udemy_courses.json", "https://www.udemy.com/api-2.0/courses/?search=tally")
    t = recs["udemy_567890"]
    assert t.cost_inr == 0 and t.total_hours == 2.5 and t.languages == ["hi"] and t.level == 1
    assert t.url == "https://www.udemy.com/course/tally-prime-hindi/"
    ex = recs["udemy_567891"]
    assert ex.cost_inr == 449 and ex.total_hours == 3.0 and ex.languages == ["en"] and ex.level is None


def test_selector_override_from_config(cfg):
    html = '<div class="x"><span class="t">Retail Sales Basics</span><a href="/c/1">go</a><i class="d">10 hours</i></div>'
    cfg.courses.sources["swayam"] = SourceConfig(enabled=True, selectors={"card": "div.x", "title": ".t", "duration": ".d"})
    from coursedigi_scraper.models import RawResponse
    raw = RawResponse(source="swayam", url="https://swayam.gov.in/explorer", status=200, content_type="text/html", body=html)
    (rec,) = COURSE_REGISTRY["swayam"](cfg).parse(raw)
    assert rec.title.en == "Retail Sales Basics" and rec.total_hours == 10.0 and rec.url == "https://swayam.gov.in/c/1"


def test_generic_jsonld_handles_graph_and_itemlist():
    from .conftest import COURSE_FIXTURES
    assert len(extract_course_jsonld((COURSE_FIXTURES / "ibm_skillsbuild.html").read_text())) == 2
    assert len(extract_course_jsonld((COURSE_FIXTURES / "tcs_ion_career_edge.html").read_text())) == 1


def test_non_200_parses_to_nothing(cfg):
    raw = make_course_raw("swayam", "swayam_explorer.html", "https://swayam.gov.in/explorer", status=503)
    assert COURSE_REGISTRY["swayam"](cfg).parse(raw) == []


def test_parse_courses_idempotent_and_raw_first(cfg, tmp_path):
    db = Database(tmp_path / "c.duckdb")
    try:
        db.insert_raw(make_course_raw("nptel", "nptel_courses.html", "https://nptel.ac.in/courses?searchText=testing"),
                      table=RAW_TABLE)
        db.insert_raw(make_course_raw("nielit", "nielit_courses.html", "https://www.nielit.gov.in/content/short-term-courses"),
                      table=RAW_TABLE)
        db.insert_raw(make_course_raw("nielit", "nielit_courses.html", "https://www.nielit.gov.in/x", status=200)
                      .model_copy(update={"body": "{not html", "id": "broken"}), table=RAW_TABLE)
        s1 = parse_courses(cfg, db)
        rows1 = [c.model_dump() for c in db.iter_courses()]
        s2 = parse_courses(cfg, db)
        rows2 = [c.model_dump() for c in db.iter_courses()]
        assert s1.courses_kept == s2.courses_kept == 6 and rows1 == rows2
        assert db.count("raw_responses") == 0  # course raws never mix with job raws
        # round-trip of JSON columns
        tally = next(c for c in db.iter_courses() if c.id == "nielit_tally_prime_with_gst")
        assert tally.cost_note.hi and tally.title.en == "Tally Prime with GST"
        parse_courses(cfg, db, source="nptel", rebuild=True)
        assert db.con.execute("SELECT COUNT(*) FROM courses WHERE source='nptel'").fetchone()[0] == 2
    finally:
        db.close()
