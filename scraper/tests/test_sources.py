"""One test (at least) per source parser, driven by saved fixtures."""
from coursedigi_scraper.sources import REGISTRY
from coursedigi_scraper.pipeline import filter_reason

from .conftest import ASHBY_URL, GREENHOUSE_URL, LEVER_URL, SCHEMA_URL, make_raw


def by_title(postings):
    return {p.title_raw: p for p in postings}


def test_registry_has_all_sources():
    assert set(REGISTRY) == {"greenhouse", "lever", "ashby", "ncs", "schema_org", "naukri", "indeed", "shine", "apna",
                             "firecrawl_jobs", "parallel_jobs", "apify_jobs"}
    assert all(REGISTRY[n].tos_restricted for n in ("naukri", "indeed", "shine", "apna", "firecrawl_jobs", "parallel_jobs",
                                                    "apify_jobs"))
    assert not any(REGISTRY[n].tos_restricted for n in ("greenhouse", "lever", "ashby", "ncs", "schema_org"))


def test_disabled_by_default_in_config(cfg):
    for name in ("naukri", "indeed", "shine", "apna", "firecrawl_jobs"):
        assert cfg.sources[name].enabled is False


def test_greenhouse(cfg):
    raw = make_raw("greenhouse", "greenhouse_board.json", GREENHOUSE_URL)
    posts = by_title(REGISTRY["greenhouse"](cfg).parse(raw))
    # The malformed 5th record (location is a string) is skipped, the rest survive.
    assert set(posts) == {"IT Support Executive", "Senior Software Engineer", "Customer Support Associate (Hindi)",
                          "Manual QA Tester"}
    it = posts["IT Support Executive"]
    assert it.city == "Jaipur" and it.state == "Rajasthan"
    assert it.company == "ExampleCorp India Pvt Ltd"
    assert it.role_family_guess == "it_support"
    assert (it.experience_min, it.experience_max) == (0, 2)
    assert it.experience_raw == "0-2 years of experience"
    assert "Any Graduate" in it.education_raw
    assert it.description_text.startswith("About the role")
    assert it.source_job_id == "4012345001"
    assert it.raw_id == raw.id and it.raw_hash == raw.content_hash

    hindi = posts["Customer Support Associate (Hindi)"]
    assert hindi.city == "Lucknow" and hindi.locality == "Gomti Nagar"
    assert "ग्राहकों की कॉल पर सहायता" in hindi.description_text
    assert hindi.language_detected == "mixed"
    assert hindi.experience_min == 0 and hindi.role_family_guess == "customer_support"

    assert filter_reason(posts["Senior Software Engineer"], cfg) == "not_target_city"
    assert filter_reason(posts["Manual QA Tester"], cfg) == "too_experienced"
    assert filter_reason(it, cfg) is None


def test_lever(cfg):
    posts = by_title(REGISTRY["lever"](cfg).parse(make_raw("lever", "lever_postings.json", LEVER_URL)))
    de = posts["Data Entry Operator"]
    assert de.company == "Sample Lever Co" and de.city == "Lucknow"
    assert (de.salary_min, de.salary_max, de.salary_period) == (12000, 15000, "month")
    assert de.employment_type == "Full-time"
    assert de.experience_min == 0.5  # "6 months experience" in the requirements list
    assert "Typing speed" in de.description_text
    ts = posts["Technical Support Engineer - L1"]
    assert ts.remote_flag and ts.city is None
    assert filter_reason(ts, cfg) is None  # remote is kept (include_remote: true)
    assert filter_reason(posts["Customer Care Executive"], cfg) == "not_target_city"


def test_ashby(cfg):
    posts = by_title(REGISTRY["ashby"](cfg).parse(make_raw("ashby", "ashby_board.json", ASHBY_URL)))
    assert "QA Engineer - Manual" not in posts  # isListed: false
    cs = posts["Customer Support Specialist"]
    assert (cs.salary_min, cs.salary_max, cs.salary_period) == (300000, 450000, "year")
    assert cs.salary_raw == "₹3L - ₹4.5L"
    assert cs.city == "Jaipur" and cs.experience_max == 2
    st = posts["Software Tester"]
    assert st.role_family_guess == "qa_manual" and st.city == "Lucknow"
    assert st.experience_min == 0 and st.salary_min is None


def test_ncs(cfg):
    raw = make_raw("ncs", "ncs_search.html", "https://www.ncs.gov.in/job-seeker/Pages/Search.aspx?Keyword=x",
                   city="Jaipur", query="data entry")
    posts = by_title(REGISTRY["ncs"](cfg).parse(raw))
    assert len(posts) == 3  # the card without a title is skipped
    hi = posts["डाटा एंट्री ऑपरेटर"]
    assert hi.city == "Lucknow" and hi.company == "अवध सहकारी बैंक लिमिटेड"
    assert hi.role_family_guess == "data_entry"
    assert (hi.salary_min, hi.salary_max, hi.salary_period) == (10000, 12000, "month")
    assert (hi.experience_min, hi.experience_max) == (0, 1)
    assert hi.language_detected == "mixed"  # card text mixes Hindi with "Rs.", "Years", "12th Pass"
    assert hi.source_url == "https://www.ncs.gov.in/job-seeker/Pages/ViewJobDetails.aspx?JID=3321"
    assert hi.posted_at.day == 17
    co = posts["Computer Operator"]
    assert co.experience_max == 0 and co.salary_raw == "Not Disclosed" and co.salary_min is None
    assert co.education_raw == "ITI (COPA)"
    cc = posts["Call Centre Executive"]
    assert cc.city == "Jaipur"  # no location on card -> the searched city
    assert (cc.salary_min, cc.salary_period) == (120000, "year")


def test_schema_org(cfg):
    posts = by_title(REGISTRY["schema_org"](cfg).parse(make_raw("schema_org", "schema_org_page.html", SCHEMA_URL)))
    assert len(posts) == 3  # invalid JSON-LD block is ignored
    cce = posts["Customer Care Executive"]
    assert cce.source_job_id == "ERI-CCE-2026-14" and cce.city == "Jaipur"
    assert (cce.salary_min, cce.salary_max, cce.salary_period) == (14000, 18000, "month")
    assert cce.experience_min == 0.5 and cce.education_raw == "high school"
    assert cce.description_text.startswith("Handle customer calls")
    hi = posts["कस्टमर केयर एक्जीक्यूटिव (नॉन-वॉयस)"]
    assert hi.city == "Lucknow" and hi.role_family_guess == "customer_support"
    assert hi.language_detected == "hi" and (hi.salary_min, hi.salary_max) == (13000, 13000)
    assert (hi.experience_min, hi.experience_max) == (0, None)
    assert "ईमेल और चैट" in hi.description_text
    mgr = posts["Store Manager"]
    assert mgr.salary_min is None  # USD is not converted
    assert filter_reason(mgr, cfg) in ("no_role_family", "excluded_title")


def test_naukri(cfg):
    raw = make_raw("naukri", "naukri_search.json", "https://www.naukri.com/jobapi/v3/search?keyword=data+entry",
                   city="Lucknow")
    posts = by_title(REGISTRY["naukri"](cfg).parse(raw))
    de = posts["Data Entry Operator"]
    assert de.city == "Lucknow" and de.locality == "Lucknow( Aliganj )" or de.city == "Lucknow"
    assert (de.salary_min, de.salary_max, de.salary_period) == (150000, 200000, "year")
    assert (de.experience_min, de.experience_max) == (0, 1)
    assert de.source_url.startswith("https://www.naukri.com/job-listings-data-entry")
    cse = posts["Customer Service Executive (Voice)"]
    assert cse.salary_raw == "Not disclosed" and cse.salary_min is None
    assert filter_reason(cse, cfg) == "too_experienced"


def test_indeed(cfg):
    raw = make_raw("indeed", "indeed_search.html", "https://in.indeed.com/jobs?q=customer+care&l=Jaipur")
    posts = by_title(REGISTRY["indeed"](cfg).parse(raw))
    cce = posts["Customer Care Executive"]
    assert cce.city == "Jaipur" and cce.locality == "Vaishali Nagar"
    assert (cce.salary_min, cce.salary_max, cce.salary_period) == (15000, 20000, "month")
    assert cce.experience_min == 0
    it = posts["IT Helpdesk Technician"]
    assert it.city == "Lucknow" and it.salary_period == "month" and it.posted_at is None
    assert it.role_family_guess == "it_support"


def test_shine(cfg):
    raw = make_raw("shine", "shine_search.html", "https://www.shine.com/job-search/data-entry-jobs-in-lucknow")
    posts = by_title(REGISTRY["shine"](cfg).parse(raw))
    de = posts["Data Entry Operator"]
    assert de.company == "Shree Ram Enterprises" and de.city == "Lucknow"
    assert (de.experience_min, de.experience_max) == (0, 1)
    assert (de.salary_min, de.salary_max, de.salary_period) == (12000, 16000, "month")
    assert de.education_raw == "Graduate, 12th Pass"
    tc = posts["Telecaller"]
    assert tc.city == "Jaipur" and tc.salary_period is None and tc.salary_min == 15000
    assert tc.language_detected in ("hi", "mixed")


def test_apna(cfg):
    raw = make_raw("apna", "apna_search.html", "https://apna.co/jobs/jobs-in-lucknow?text=customer+care")
    posts = by_title(REGISTRY["apna"](cfg).parse(raw))
    hi = posts["कस्टमर केयर एक्जीक्यूटिव"]
    assert hi.company == "Awadh Telecom Solutions" and hi.city == "Lucknow" and hi.locality == "Gomti Nagar"
    assert (hi.salary_min, hi.salary_max, hi.salary_period) == (11000, 16000, "month")
    assert hi.education_raw == "12th Pass" and hi.experience_min == 0
    bo = posts["Back Office Executive"]
    assert bo.salary_period is None  # no salary_type in the data -> period not guessed
    assert (bo.experience_min, bo.experience_max) == (0.5, 2)


def test_non_200_raw_parses_to_nothing(cfg):
    raw = make_raw("greenhouse", "greenhouse_board.json", GREENHOUSE_URL, status=404)
    assert REGISTRY["greenhouse"](cfg).parse(raw) == []
