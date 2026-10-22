"""All user-facing bilingual text the recommender generates. Simple spoken Hindi."""
from __future__ import annotations

from .snapshot import Bi

INTEREST = {
    "computers": Bi("computers", "कंप्यूटर"),
    "people": Bi("working with people", "लोगों से मिलना-जुलना"),
    "numbers": Bi("numbers and accounts", "हिसाब-किताब"),
    "teaching": Bi("teaching", "पढ़ाना"),
    "field": Bi("field work", "बाहर घूमकर काम"),
}
SUBJECT = {
    "commerce": Bi("commerce", "कॉमर्स"),
    "arts": Bi("arts", "आर्ट्स"),
    "science": Bi("science", "साइंस"),
    "computer": Bi("computer", "कंप्यूटर"),
    "education": Bi("education", "शिक्षा (एजुकेशन)"),
    "engineering": Bi("engineering", "इंजीनियरिंग"),
}
# ITI trades and diploma branches (web `Trade`, shared/CONTRACT.md §2), as used in reasons.
TRADE = {
    # ITI
    "electrician": Bi("electrician", "इलेक्ट्रीशियन"),
    "wireman": Bi("wireman", "वायरमैन"),
    "fitter": Bi("fitter", "फ़िटर"),
    "turner": Bi("turner", "टर्नर"),
    "machinist": Bi("machinist", "मशीनिस्ट"),
    "welder": Bi("welder", "वेल्डर"),
    "mechanic_motor_vehicle": Bi("motor vehicle mechanic", "मोटर मैकेनिक"),
    "mechanic_diesel": Bi("diesel mechanic", "डीज़ल मैकेनिक"),
    "mechanic_two_wheeler": Bi("two-wheeler mechanic", "टू-व्हीलर मैकेनिक"),
    "electronics_mechanic": Bi("electronics mechanic", "इलेक्ट्रॉनिक्स मैकेनिक"),
    "refrigeration_ac": Bi("fridge & AC mechanic", "फ़्रिज और AC मैकेनिक"),
    "copa": Bi("COPA (computer operator)", "COPA (कंप्यूटर ऑपरेटर)"),
    "plumber": Bi("plumber", "प्लंबर"),
    "carpenter": Bi("carpenter", "बढ़ई (कारपेंटर)"),
    "draughtsman_civil": Bi("civil draughtsman", "ड्राफ़्ट्समैन सिविल"),
    "draughtsman_mechanical": Bi("mechanical draughtsman", "ड्राफ़्ट्समैन मैकेनिकल"),
    "sewing_technology": Bi("sewing technology", "सिलाई (सुइंग टेक्नोलॉजी)"),
    "cosmetology": Bi("beauty (cosmetology)", "ब्यूटी (कॉस्मेटोलॉजी)"),
    # diploma branches
    "mechanical": Bi("mechanical", "मैकेनिकल"),
    "civil": Bi("civil", "सिविल"),
    "electrical": Bi("electrical", "इलेक्ट्रिकल"),
    "electronics": Bi("electronics", "इलेक्ट्रॉनिक्स"),
    "computer_it": Bi("computer / IT", "कंप्यूटर / IT"),
    "automobile": Bi("automobile", "ऑटोमोबाइल"),
    "chemical": Bi("chemical", "केमिकल"),
    "pharmacy": Bi("pharmacy (D.Pharm)", "फ़ार्मेसी (D.Pharm)"),
    "textile": Bi("textile", "टेक्सटाइल"),
}
TEACHING_QUAL = {"bed": "B.Ed", "deled": "D.El.Ed", "ctet": "CTET", "stet": "STET"}
RECOGNITION = {
    "government": Bi("government-recognised", "सरकारी मान्यता वाला"),
    "industry": Bi("industry-recognised", "इंडस्ट्री में माना जाने वाला"),
    "university": Bi("university", "यूनिवर्सिटी का"),
    "completion": Bi("completion", "कोर्स पूरा करने का"),
}
GENERIC_CREDENTIAL = Bi("See the course website for certificate details", "सर्टिफ़िकेट की जानकारी कोर्स की वेबसाइट पर देखें")


def rupees(n: float) -> str:
    """Indian digit grouping: 125000 -> 1,25,000."""
    s = str(int(round(n)))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def join_en(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def join_hi(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " और " + items[-1]


def join_bi(items: list[Bi]) -> Bi:
    return Bi(join_en([i.en for i in items]), join_hi([i.hi for i in items]))


def concat(*parts: Bi | None) -> Bi:
    ps = [p for p in parts if p is not None and (p.en or p.hi)]
    return Bi(" ".join(p.en for p in ps if p.en), " ".join(p.hi for p in ps if p.hi))


# ---- reasons


def _all(n: int) -> Bi:
    if n == 1:
        return Bi("the skill", "ज़रूरी हुनर")
    if n == 2:
        return Bi("both skills", "दोनों ज़रूरी हुनर")
    return Bi(f"all {n} skills", f"सभी {n} ज़रूरी हुनर")


def have_skills(k: int, n: int) -> Bi:
    if k == 0:
        a = _all(n)
        return Bi(f"You will learn {a.en} it needs on this path.", f"इसके लिए {a.hi} आप इस रास्ते में सीखेंगे।")
    if k >= n:
        a = _all(n)
        return Bi(f"You already have {a.en} it needs.", f"इसके लिए {a.hi} आपके पास पहले से हैं।")
    return Bi(f"You already have {k} of the {n} skills it needs.", f"इसके लिए ज़रूरी {n} में से {k} हुनर आपके पास पहले से हैं।")


def interest_match(items: list[Bi]) -> Bi:
    j = join_bi(items)
    return Bi(f"Matches your interest in {j.en}.", f"यह {j.hi} में आपकी रुचि से मेल खाता है।")


def teaching_qual_used(names: list[str]) -> Bi:
    j = ", ".join(names)
    return Bi(f"Your {j} counts for this job.", f"आपका {j} इस नौकरी के लिए काम आएगा।")


def subject_used(subject: Bi) -> Bi:
    return Bi(f"It uses your {subject.en} degree.", f"इसमें आपकी {subject.hi} की पढ़ाई काम आएगी।")


def trade_used(qualification: str, trade: Bi) -> Bi:
    if qualification == "iti":
        return Bi(f"It uses your ITI {trade.en} training.", f"इसमें आपकी ITI {trade.hi} की ट्रेनिंग काम आएगी।")
    return Bi(f"It uses your {trade.en} diploma.", f"इसमें आपका {trade.hi} डिप्लोमा काम आएगा।")


def blocked_fulltime_reason(hours_per_week: float) -> Bi:
    h = int(round(hours_per_week))
    return Bi(
        f"Training for this is usually full-time at a centre - possible if you can give about {h} hours a week.",
        f"इसकी ट्रेनिंग आम तौर पर सेंटर में फ़ुल-टाइम होती है - अगर आप हफ़्ते में लगभग {h} घंटे दे सकें तो संभव है।",
    )


def blocked_constraints_reason(skills: Bi) -> Bi:
    return Bi(
        f"We couldn't find training for {skills.en} that fits your phone/computer, language and budget yet.",
        f"{skills.hi} की ट्रेनिंग आपके फ़ोन/कंप्यूटर, भाषा और बजट के हिसाब से अभी नहीं मिली।",
    )


STRETCH_REASON = Bi("It needs a little more English than you have now.", "इसके लिए अभी से थोड़ी ज़्यादा अंग्रेज़ी चाहिए।")


# ---- demand


def demand_count(place: Bi, n: int, days: int) -> Bi:
    word_en = "job post" if n == 1 else "job posts"
    return Bi(f"{place.en}: {n} {word_en} in the last {days} days", f"{place.hi}: पिछले {days} दिनों में {n} नौकरियाँ")


def demand_wider(place: Bi, n: int, local: Bi, local_n: int, days: int) -> Bi:
    return Bi(
        f"{local.en}: {local_n}, {place.en}: {n} job posts in the last {days} days",
        f"{local.hi}: {local_n}, {place.hi}: पिछले {days} दिनों में {n} नौकरियाँ",
    )


def demand_breakdown(parts: list[tuple[Bi, int]], days: int) -> Bi:
    return Bi(
        ", ".join(f"{p.en}: {n}" for p, n in parts) + f" job posts in the last {days} days",
        ", ".join(f"{p.hi}: {n}" for p, n in parts) + f" - पिछले {days} दिनों में नौकरियाँ",
    )


def demand_thin(place: Bi, n: int, days: int) -> Bi:
    word = "job post" if n == 1 else "job posts"
    return Bi(
        f"{place.en}: we found {n} {word} from the last {days} days - a small sample, so not enough to be sure",
        f"{place.hi}: पिछले {days} दिनों की {n} नौकरियाँ मिलीं - हमारा सैंपल छोटा है, इसलिए पक्का नहीं कह सकते",
    )


def demand_none_for_role(place: Bi, days: int) -> Bi:
    return Bi(
        f"{place.en}: no job posts found for this in the last {days} days",
        f"{place.hi}: पिछले {days} दिनों में इसकी कोई नौकरी नहीं मिली",
    )


def demand_not_collected(place: Bi) -> Bi:
    return Bi(
        f"{place.en}: we haven't collected job posts for this role yet",
        f"{place.hi}: इस नौकरी के विज्ञापन हमने अभी तक इकट्ठा नहीं किए हैं",
    )


def note_role_not_collected(role: Bi, place: Bi) -> Bi:
    return Bi(
        f"We haven't collected job posts for \"{role.en}\" in {place.en} yet, so its place in the list doesn't use local job numbers.",
        f"{place.hi} में \"{role.hi}\" के नौकरी विज्ञापन हमने अभी तक इकट्ठा नहीं किए हैं, इसलिए सूची में इसकी जगह स्थानीय नौकरियों की गिनती पर आधारित नहीं है।",
    )


def demand_no_data(place: Bi) -> Bi:
    return Bi(f"{place.en}: no job data collected yet", f"{place.hi}: अभी नौकरियों का डेटा नहीं है")


ALL_INDIA = Bi("all of India", "पूरे भारत")

# ---- notes

def note_no_local_data(place: Bi) -> Bi:
    return Bi(
        f"We don't have job-post data for {place.en} yet, so jobs are ranked on your answers only.",
        f"{place.hi} के लिए अभी नौकरियों का डेटा नहीं है, इसलिए नौकरियाँ सिर्फ़ आपके जवाबों के आधार पर दिखाई गई हैं।",
    )


def note_widened(place: Bi) -> Bi:
    return Bi(
        f"You are willing to move, so job numbers include {place.en}.",
        f"आप दूसरी जगह जाने को तैयार हैं, इसलिए नौकरियों की गिनती में {place.hi} भी शामिल है।",
    )


def note_uncovered(skills: Bi, reason_constraints: bool) -> Bi:
    if reason_constraints:
        return Bi(
            f"We couldn't find a course for {skills.en} that fits your device, language and budget yet.",
            f"{skills.hi} के लिए आपके फ़ोन/कंप्यूटर, भाषा और बजट के हिसाब से अभी कोई कोर्स नहीं मिला।",
        )
    return Bi(
        f"We couldn't find a course for {skills.en} yet.",
        f"{skills.hi} के लिए अभी कोई कोर्स नहीं मिला।",
    )


def note_prereq_skipped(course: Bi, prereq: Bi) -> Bi:
    return Bi(
        f"\"{course.en}\" expects you to know \"{prereq.en}\" first; that course doesn't fit your device, language or budget.",
        f"\"{course.hi}\" से पहले \"{prereq.hi}\" आना चाहिए; वह कोर्स आपके फ़ोन/कंप्यूटर, भाषा या बजट में फ़िट नहीं है।",
    )


def note_in_person(titles: Bi, hours_per_week: int) -> Bi:
    return Bi(
        f"Classes for {titles.en} are held at a nearby training centre, usually full-time (about {hours_per_week} hours a week) - check availability in your district.",
        f"{titles.hi} की कक्षाएँ पास के ट्रेनिंग सेंटर में होती हैं, आम तौर पर फ़ुल-टाइम (हफ़्ते में लगभग {hours_per_week} घंटे) - अपने ज़िले में उपलब्धता पता कर लें।",
    )


def note_fulltime_centre(skills: Bi, hours_per_week: float, weeks: int) -> Bi:
    h = int(round(hours_per_week))
    return Bi(
        f"Training for {skills.en} is usually full-time at a training centre: you'd need about {h} hours a week for about {weeks} weeks. "
        f"If you can make that time, change your weekly hours answer to see it.",
        f"{skills.hi} की ट्रेनिंग आम तौर पर ट्रेनिंग सेंटर में फ़ुल-टाइम होती है: लगभग {weeks} हफ़्ते तक हर हफ़्ते करीब {h} घंटे चाहिए। "
        f"अगर आप इतना समय दे सकते हैं, तो हफ़्ते के घंटों वाला जवाब बदलकर देखें।",
    )


def note_trimmed(skills: Bi) -> Bi:
    return Bi(
        f"To keep the path short we left out {skills.en} (asked for in some local job posts, but not essential). You can learn it later.",
        f"रास्ता छोटा रखने के लिए हमने {skills.hi} छोड़ दिया है (कुछ स्थानीय नौकरियों में माँगा गया, पर ज़रूरी नहीं)। इसे बाद में सीख सकते हैं।",
    )


def note_long_path(total: float, usual: float, course: Bi, skills: Bi) -> Bi:
    t, u = int(round(total)), int(round(usual))
    return Bi(
        f"This path is longer than usual for this job (about {t} hours; up to {u} is typical) because \"{course.en}\" is the only course we found for {skills.en} that fits your answers.",
        f"यह रास्ता इस नौकरी के लिए आम से लंबा है (लगभग {t} घंटे; आम तौर पर {u} तक) क्योंकि आपके जवाबों के हिसाब से {skills.hi} के लिए सिर्फ़ \"{course.hi}\" ही मिला।",
    )


def note_blended(titles: Bi) -> Bi:
    return Bi(
        f"Part of {titles.en} is taught at a training centre - check availability in your district.",
        f"{titles.hi} का कुछ हिस्सा ट्रेनिंग सेंटर में पढ़ाया जाता है - अपने ज़िले में उपलब्धता पता कर लें।",
    )


def note_topup(titles: Bi, hours: float) -> Bi:
    h = int(round(hours))
    return Bi(
        f"Employers usually expect about {h} hours of training for this job, so we added {titles.en} to go deeper.",
        f"इस नौकरी के लिए कंपनियाँ आम तौर पर लगभग {h} घंटे की ट्रेनिंग चाहती हैं, इसलिए गहराई से सीखने के लिए {titles.hi} भी जोड़ा है।",
    )


NOTE_ALL_FREE = Bi("Every course on your path is free.", "आपके रास्ते के सभी कोर्स मुफ़्त हैं।")
NOTE_HINDI = Bi("Where possible, we picked courses taught in Hindi.", "जहाँ हो सका, हमने हिन्दी में पढ़ाए जाने वाले कोर्स चुने हैं।")
NOTE_STRETCH = Bi(
    "This job asks for a bit more English than you have now. Practise English alongside the courses.",
    "इस नौकरी के लिए अभी से थोड़ी ज़्यादा अंग्रेज़ी चाहिए। कोर्स के साथ अंग्रेज़ी का अभ्यास भी करते रहें।",
)
NOTE_NO_ROLES = Bi(
    "No job matched your answers yet. Try changing your answers (for example device or English), or check back later as we add more jobs.",
    "अभी आपके जवाबों से कोई नौकरी मेल नहीं खाई। अपने जवाब बदलकर देखें (जैसे फ़ोन/कंप्यूटर या अंग्रेज़ी), या बाद में फिर देखें - हम और नौकरियाँ जोड़ रहे हैं।",
)
NOTE_NOTHING_TO_LEARN = Bi(
    "You already have the skills employers ask for in this job. Start applying!",
    "इस नौकरी के लिए ज़रूरी हुनर आपके पास पहले से हैं। आवेदन करना शुरू करें!",
)


def why_paid_recognition(cost: int, recognition: str | None, free_title: Bi) -> Bi:
    r = RECOGNITION.get(recognition or "completion", RECOGNITION["completion"])
    return Bi(
        f"Costs ₹{rupees(cost)}, but its {r.en} certificate is trusted more by employers than the free option (\"{free_title.en}\").",
        f"इसकी फ़ीस ₹{rupees(cost)} है, लेकिन इसका {r.hi} सर्टिफ़िकेट मुफ़्त विकल्प (\"{free_title.hi}\") से ज़्यादा भरोसेमंद माना जाता है।",
    )


def why_paid_choice(cost: int, recognition: str | None, free_title: Bi) -> Bi:
    r = RECOGNITION.get(recognition or "completion", RECOGNITION["completion"])
    return Bi(
        f"Costs ₹{rupees(cost)} and fits your budget. It is a structured course with {_a(r.en)} {r.en} certificate. "
        f"If you would rather not pay, the free option is \"{free_title.en}\".",
        f"इसकी फ़ीस ₹{rupees(cost)} है और यह आपके बजट में है। यह {r.hi} सर्टिफ़िकेट वाला व्यवस्थित कोर्स है। "
        f"अगर पैसे नहीं लगाने हैं, तो मुफ़्त विकल्प \"{free_title.hi}\" है।",
    )


def why_paid_adds_certificate(cost: int, recognition: str | None, free_title: Bi) -> Bi:
    r = RECOGNITION.get(recognition or "completion", RECOGNITION["completion"])
    return Bi(
        f"Costs ₹{rupees(cost)}. It gives {_a(r.en)} {r.en} certificate you can show employers; the free option "
        f"(\"{free_title.en}\") gives none.",
        f"इसकी फ़ीस ₹{rupees(cost)} है। इससे {r.hi} सर्टिफ़िकेट मिलता है जो आप नौकरी देने वालों को दिखा सकते हैं; "
        f"मुफ़्त विकल्प (\"{free_title.hi}\") से कोई सर्टिफ़िकेट नहीं मिलता।",
    )


def why_paid_hindi(cost: int, free_title: Bi) -> Bi:
    return Bi(
        f"Costs ₹{rupees(cost)}. It is taught in Hindi; the free option (\"{free_title.en}\") is only in English.",
        f"इसकी फ़ीस ₹{rupees(cost)} है। यह हिन्दी में पढ़ाया जाता है; मुफ़्त विकल्प (\"{free_title.hi}\") सिर्फ़ अंग्रेज़ी में है।",
    )


def why_paid_no_free(cost: int, skills: Bi) -> Bi:
    return Bi(
        f"No free course for {skills.en} fits your device and language, so this ₹{rupees(cost)} course is the best option within your budget.",
        f"{skills.hi} के लिए आपके फ़ोन/कंप्यूटर और भाषा के हिसाब से कोई मुफ़्त कोर्स नहीं मिला, इसलिए ₹{rupees(cost)} वाला यह कोर्स आपके बजट में सबसे अच्छा विकल्प है।",
    )


def why_paid_prerequisite(cost: int, course: Bi) -> Bi:
    return Bi(
        f"Costs ₹{rupees(cost)}; \"{course.en}\" requires it first.",
        f"इसकी फ़ीस ₹{rupees(cost)} है; \"{course.hi}\" से पहले यह ज़रूरी है।",
    )


def why_paid_topup(cost: int, recognition: str | None) -> Bi:
    r = RECOGNITION.get(recognition or "completion", RECOGNITION["completion"])
    return Bi(
        f"Costs ₹{rupees(cost)}; it adds {_a(r.en)} {r.en} certificate and deeper practice for this job, and fits your budget.",
        f"इसकी फ़ीस ₹{rupees(cost)} है; इससे {r.hi} सर्टिफ़िकेट और इस नौकरी की गहरी प्रैक्टिस मिलती है, और यह आपके बजट में है।",
    )


# ---- "learn a skill" mode (recommender/skill_path.py)

DEPTH = {
    "basic": Bi("basic", "शुरुआती"),
    "intermediate": Bi("intermediate", "बीच का (इंटरमीडिएट)"),
    "advanced": Bi("advanced", "एडवांस"),
}


def _a(word: str) -> str:
    return ("an " if word[:1].lower() in "aeiou" else "a ") + word


def skill_note_knows_basics(skill: Bi, start: str) -> Bi:
    d = DEPTH[start]
    return Bi(
        f"You already know some {skill.en}, so the path skips the basics and starts at the {d.en} level.",
        f"आपको {skill.hi} पहले से कुछ आता है, इसलिए रास्ता शुरुआती हिस्सा छोड़कर {d.hi} स्तर से शुरू होता है।",
    )


def skill_note_already_there(skill: Bi, start: str) -> Bi:
    d = DEPTH[start]
    return Bi(
        f"You already know more {skill.en} than the goal you chose, so we suggest {_a(d.en)} course to go further.",
        f"आपको {skill.hi} आपके चुने लक्ष्य से ज़्यादा आता है, इसलिए आगे बढ़ने के लिए एक {d.hi} कोर्स सुझाया है।",
    )


def skill_note_no_depth(skill: Bi, depth: str, constraints: bool) -> Bi:
    d = DEPTH[depth]
    if constraints:
        return Bi(
            f"We couldn't find {_a(d.en)} course for {skill.en} that fits your device, hours and budget yet.",
            f"{skill.hi} का {d.hi} कोर्स आपके फ़ोन/कंप्यूटर, समय और बजट के हिसाब से अभी नहीं मिला।",
        )
    return Bi(
        f"We don't have {_a(d.en)} course for {skill.en} yet.",
        f"{skill.hi} का {d.hi} कोर्स अभी हमारे पास नहीं है।",
    )


def skill_note_budget(skill: Bi, depth: str, cost: int) -> Bi:
    d = DEPTH[depth]
    return Bi(
        f"There is {_a(d.en)} {skill.en} course for ₹{rupees(cost)}, but it is above your budget.",
        f"{skill.hi} का {d.hi} कोर्स ₹{rupees(cost)} का है, जो आपके बजट से ज़्यादा है।",
    )


def skill_note_computer_fallback(titles: Bi) -> Bi:
    return Bi(
        f"No phone course was found for every step, so {titles.en} needs a computer. You can use one at a nearby CSC centre, cyber café or library.",
        f"हर कदम के लिए फ़ोन वाला कोर्स नहीं मिला, इसलिए {titles.hi} के लिए कंप्यूटर चाहिए। आप पास के CSC केंद्र, साइबर कैफ़े या लाइब्रेरी में कंप्यूटर इस्तेमाल कर सकते हैं।",
    )


def skill_note_device(skill: Bi) -> Bi:
    return Bi(
        f"Some {skill.en} courses need a computer. We picked only ones you can do on a phone - with a computer you would have more choice.",
        f"{skill.hi} के कुछ कोर्स के लिए कंप्यूटर चाहिए। हमने सिर्फ़ फ़ोन पर होने वाले कोर्स चुने हैं - कंप्यूटर हो तो ज़्यादा विकल्प मिलेंगे।",
    )


def skill_note_language(titles: Bi, lang: str) -> Bi:
    if lang == "hi":
        return Bi(
            f"We couldn't find a Hindi course at every level, so {titles.en} is in English.",
            f"हर स्तर के लिए हिन्दी कोर्स नहीं मिला, इसलिए {titles.hi} अंग्रेज़ी में है।",
        )
    return Bi(
        f"We couldn't find an English course at every level, so {titles.en} is in Hindi.",
        f"हर स्तर के लिए अंग्रेज़ी कोर्स नहीं मिला, इसलिए {titles.hi} हिन्दी में है।",
    )


def skill_note_no_certificate(skill: Bi) -> Bi:
    return Bi(
        f"We couldn't find a course with a certificate for {skill.en} that fits your answers, so this path ends without one.",
        f"{skill.hi} का सर्टिफ़िकेट वाला कोर्स आपके जवाबों के हिसाब से नहीं मिला, इसलिए इस रास्ते के अंत में सर्टिफ़िकेट नहीं है।",
    )


def skill_note_certificate(course: Bi) -> Bi:
    return Bi(
        f"You get a certificate at the end of \"{course.en}\".",
        f"\"{course.hi}\" पूरा करने पर सर्टिफ़िकेट मिलता है।",
    )


def skill_note_prereqs(skill: Bi, prereqs: Bi, n: int = 1) -> Bi:
    what = "a basic course for it" if n == 1 else "a basic course for each"
    return Bi(
        f"Before {skill.en} you need {prereqs.en}, so we added {what} first.",
        f"{skill.hi} से पहले {prereqs.hi} आना चाहिए, इसलिए पहले उसका एक शुरुआती कोर्स जोड़ा है।",
    )


def skill_note_prereq_missing(prereqs: Bi) -> Bi:
    return Bi(
        f"It helps to know {prereqs.en} first; we couldn't find a course for it that fits your answers.",
        f"पहले {prereqs.hi} आना अच्छा रहेगा; उसका कोई कोर्स आपके जवाबों के हिसाब से नहीं मिला।",
    )


def why_paid_skill_level(cost: int, skill: Bi, depth: str) -> Bi:
    d = DEPTH[depth]
    return Bi(
        f"No free {d.en} course for {skill.en} fits your device, so this ₹{rupees(cost)} course is the best option within your budget.",
        f"{skill.hi} का कोई मुफ़्त {d.hi} कोर्स आपके फ़ोन/कंप्यूटर के हिसाब से नहीं मिला, इसलिए ₹{rupees(cost)} वाला यह कोर्स आपके बजट में सबसे अच्छा विकल्प है।",
    )


def why_paid_skill_certificate(cost: int, recognition: str | None) -> Bi:
    r = RECOGNITION.get(recognition or "completion", RECOGNITION["completion"])
    return Bi(
        f"Costs ₹{rupees(cost)}; you wanted a certificate and no free course with one fits your answers. It gives {_a(r.en)} {r.en} certificate.",
        f"इसकी फ़ीस ₹{rupees(cost)} है; आपको सर्टिफ़िकेट चाहिए था और सर्टिफ़िकेट वाला कोई मुफ़्त कोर्स आपके जवाबों के हिसाब से नहीं मिला। इससे {r.hi} सर्टिफ़िकेट मिलता है।",
    )
