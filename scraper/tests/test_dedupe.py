from datetime import datetime

from coursedigi_scraper.dedupe import assign_canonicals, jaccard, normalise_company, shingles, tokens

DESC = ("Urgent opening for Data Entry Operator at our Aliganj office. Enter customer orders into ERP, "
        "maintain Excel MIS reports, verify documents. Good typing speed required.")


def row(id, title="data entry operator", company="Shree Ram Enterprises", city="Lucknow", desc=DESC,
        first_seen=datetime(2026, 9, 1), **extra):
    return {"id": id, "title_normalised": title, "company": company, "city": city, "description_text": desc,
            "first_seen_at": first_seen, **extra}


def test_normalise_company():
    assert normalise_company("Shree Ram Enterprises Pvt. Ltd.") == normalise_company("SHREE RAM ENTERPRISES")
    assert normalise_company(None) == ""


def test_tokens_keep_devanagari_words_whole():
    assert tokens("ग्राहकों की सहायता, कंप्यूटर!") == ["ग्राहकों", "की", "सहायता", "कंप्यूटर"]


def test_jaccard():
    assert jaccard(shingles(DESC), shingles(DESC)) == 1.0
    assert jaccard(shingles(DESC), shingles("totally different text about cooking pasta")) == 0.0
    assert jaccard(set(), set()) == 0.0


def test_cross_source_near_duplicates_are_linked():
    rows = [
        row("naukri1", company="Shree Ram Enterprises Pvt. Ltd."),
        row("shine1", desc=DESC + " Apply now.", first_seen=datetime(2026, 9, 2), salary_min=12000),
        row("other", desc="Completely different job description for a data entry role in a hospital billing team."),
        row("jaipur", city="Jaipur"),  # different city -> different block
    ]
    m = assign_canonicals(rows, threshold=0.6)
    # shine1 is richer (has salary) so it becomes canonical even though it was seen later.
    assert m["shine1"] == "shine1" and m["naukri1"] == "shine1"
    assert m["other"] == "other" and m["jaipur"] == "jaipur"


def test_threshold_controls_linking():
    rows = [row("a"), row("b", desc=DESC.replace("Excel MIS reports", "Tally vouchers").replace("ERP", "SAP"))]
    assert assign_canonicals(rows, threshold=0.3)["b"] == "a"
    assert assign_canonicals(rows, threshold=0.95)["b"] == "b"


def test_ties_go_to_earliest_seen_and_empty_descriptions_match():
    rows = [row("late", desc=None, first_seen=datetime(2026, 9, 5)), row("early", desc=None, first_seen=datetime(2026, 9, 1))]
    m = assign_canonicals(rows)
    assert m == {"early": "early", "late": "early"}
