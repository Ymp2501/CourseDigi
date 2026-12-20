// "Learn one topic": a box on a skill's learning path where a learner types (or taps) one smaller thing they want —
// "Pandas" in Python, "VLOOKUP" in Excel, "blouse cutting" in tailoring — and gets free YouTube lessons for it plus
// our own courses that mention it. The skills search shows the same results when no skill matches what was typed.
// YouTube lessons are extra help only: free, no certificate, never part of a plan. Logic: lib/topicSearch.ts.
import { useEffect, useId, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useAsync } from '../lib/useAsync';
import { Link } from '../lib/router';
import { findSkill, loadSkillCatalog } from '../lib/skillCatalog';
import { sharedSkillId } from '../lib/skillAliases';
import {
  exactTopic, loadCourseIndex, loadSubskills, parentSkills, searchCourses, skillWords, topicSkills, topicsFor,
  youtubeQuery, youtubeSearchUrl, type SubskillData, type Topic,
} from '../lib/topicSearch';
import type { Bilingual } from '../api';
import { TextField } from './Form';
import { Pill } from './PillButton';
import { Spinner } from './Bits';
import { ArrowRight } from './Icons';
import { CourseCard } from './CourseCard';

/** Topics shown on the skills list (no skill chosen yet): one from each of a few popular areas. */
const POPULAR: Array<[string, number]> = [
  ['python_basics', 0], ['excel_advanced', 0], ['spoken_english', 0], ['tailoring', 0], ['electrical_wiring', 0], ['canva_design', 0],
];
const FIRST = 4; // courses shown before "Show more"

function popular(data: SubskillData): Topic[] {
  return POPULAR.flatMap(([sid, i]) => topicsFor(data, sid).slice(i, i + 1));
}

/** The box on a skill's learning path (or anywhere, with no skill). */
export function TopicBox({ skill }: { skill?: { id: string; name: Bilingual } }) {
  const { t, pick } = useI18n();
  const id = useId();
  const skillId = skill ? sharedSkillId(skill.id) : undefined;
  const subs = useAsync(loadSubskills, []);
  const [text, setText] = useState('');
  const [error, setError] = useState<string>();
  const [asked, setAsked] = useState<{ text: string; topic?: Topic }>();
  const own = subs.data && skillId ? topicsFor(subs.data, skillId) : [];
  const chips = own.length ? own : subs.data ? popular(subs.data) : [];
  const example = chips[0] ? pick(chips[0].label) : 'Pandas';

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const v = text.trim();
    if (!v) return setError(t('topic.empty'));
    setError(undefined);
    setAsked({ text: v });
  };
  const choose = (tp: Topic) => {
    setText(pick(tp.label));
    setError(undefined);
    setAsked({ text: pick(tp.label), topic: tp });
  };

  return (
    <section className="topic" aria-labelledby={`${id}-t`}>
      <p className="addon__eyebrow">{t('topic.eyebrow')}</p>
      <h2 className="topic__title" id={`${id}-t`}>
        {skill ? t('topic.title', { skill: pick(skill.name) }) : t('topic.titleAny')}
      </h2>
      <p className="muted topic__help">{t('topic.help', { example })}</p>
      <form className="topic__form" role="search" aria-labelledby={`${id}-t`} onSubmit={submit} noValidate>
        <TextField
          label={t('topic.label')} hint={t('topic.hint')} type="search" autoComplete="off" enterKeyHint="search"
          value={text} error={error}
          onChange={(e) => {
            setText(e.target.value);
            if (error) setError(undefined);
          }}
        />
        <Pill type="submit">{t('topic.search')}</Pill>
      </form>
      {chips.length > 0 && (
        <div className="topic__try">
          <p id={`${id}-try`}>{t('topic.try')}</p>
          <ul className="topic__chips" aria-labelledby={`${id}-try`}>
            {chips.map((tp) => (
              <li key={`${tp.skillId}:${tp.en}`}>
                <button
                  type="button" className="tchip" onClick={() => choose(tp)}
                  aria-pressed={asked?.topic?.en === tp.en && asked.topic.skillId === tp.skillId}
                >
                  {pick(tp.label)}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
      {asked && (
        <TopicResults
          key={`${asked.topic?.skillId ?? ''}|${asked.text}`} text={asked.text} topic={asked.topic}
          skillId={skillId} skillName={skill ? pick(skill.name) : undefined}
        />
      )}
    </section>
  );
}

/**
 * Free lessons + our courses for one topic. `topic`: a tapped chip (searches its English name); otherwise the text
 * is matched to a topic when it is one, so "लूप" on the Python page searches "Loops Python".
 */
export function TopicResults({ text, topic, skillId, skillName }: { text: string; topic?: Topic; skillId?: string; skillName?: string }) {
  const { t, pick, lang, num } = useI18n();
  const data = useAsync(() => Promise.all([loadSubskills(), loadCourseIndex()]), []);
  const cat = useAsync(() => loadSkillCatalog().catch(() => undefined), []);
  const [all, setAll] = useState(false);
  useEffect(() => setAll(false), [text]);

  if (!data.data) {
    if (data.status === 'error')
      return (
        <div className="topic__results">
          <p className="callout callout--warn">{t('topic.error')}</p>
          <Pill variant="light" onClick={data.retry}>{t('common.retry')}</Pill>
        </div>
      );
    return (
      <p className="topic__results muted" role="status">
        <Spinner /> {t('topic.loading', { q: text })}
      </p>
    );
  }

  const [subs, index] = data.data;
  const found = topic ?? exactTopic(subs, text, skillId);
  const search = found?.en ?? text;
  const shown = found ? pick(found.label) : text;
  const parents = parentSkills(subs, search);
  if (found && !parents.includes(found.skillId)) parents.unshift(found.skillId);
  // The skill the topic is about: the tapped chip's or matching topic's, the page's, or the only one it belongs to.
  const about = found?.skillId ?? skillId ?? (parents.length === 1 ? parents[0] : undefined);
  const near = [...new Set([about, skillId, ...parents, ...topicSkills(subs, search)].filter((s): s is string => !!s))];
  const { courses, exact } = searchCourses(index, search, { skillId: about, lang, generic: skillWords(subs, near), skills: near });
  const word = about ? subs.searchWords[about] : undefined;
  const lessons = (['hi', 'en'] as const).map((l) => ({ l, q: youtubeQuery(search, l, word) }));
  // "Make a full learning path": other skills it belongs to (none when it is a topic of the page's own skill).
  const others = (found && found.skillId === skillId ? [] : parents)
    .filter((s) => s !== skillId)
    .map((s) => findSkill(cat.data, s)?.skill)
    .filter((s): s is NonNullable<typeof s> => !!s)
    .slice(0, 3);
  const list = all ? courses.slice(0, 20) : courses.slice(0, FIRST);

  return (
    <div className="topic__results">
      <p role="status" className="visually-hidden">{t('topic.found', { n: num(courses.length), q: shown })}</p>
      <h3 className="topic__h">{t('topic.lessonsTitle', { q: shown })}</h3>
      <p className="muted topic__note">{t('topic.lessonsHelp')}</p>
      <ul className="topic__yt">
        {lessons.map(({ l, q }) => (
          <li key={l}>
            <a className="ytlink" href={youtubeSearchUrl(q)} target="_blank" rel="noopener noreferrer">
              <span className="ytlink__play" aria-hidden="true">▶</span>
              <span className="ytlink__text">
                <span className="ytlink__label">{t(l === 'hi' ? 'topic.watchHi' : 'topic.watchEn')}</span>
                <span className="ytlink__q" aria-hidden="true">{q}</span>
                <span className="visually-hidden"> {t('topic.watchSr', { q })} {t('common.newTab')}</span>
              </span>
              <span className="ext" aria-hidden="true">↗</span>
            </a>
          </li>
        ))}
      </ul>

      <h3 className="topic__h">{t(exact ? 'topic.coursesTitle' : 'topic.closeTitle', { q: shown })}</h3>
      {courses.length ? (
        <>
          <p className="muted topic__note">{t(exact ? 'topic.coursesHelp' : 'topic.closeHelp', { q: shown })}</p>
          <ul className="card-grid topic__grid">
            {list.map((c) => <li key={c.id}><CourseCard course={c} /></li>)}
          </ul>
          {courses.length > FIRST && (
            <button type="button" className="text-link topic__more" aria-expanded={all} onClick={() => setAll((x) => !x)}>
              {all ? t('topic.fewer') : t('topic.more', { n: num(Math.min(courses.length, 20) - FIRST) })}
            </button>
          )}
        </>
      ) : (
        <p className="muted topic__note">{skillName ? t('topic.noCoursesPath', { q: shown, skill: skillName }) : t('topic.noCourses', { q: shown })}</p>
      )}

      {others.length > 0 && (
        <>
          <h3 className="topic__h">{t('topic.partOfTitle')}</h3>
          <p className="muted topic__note">{t('topic.partOfHelp', { q: shown })}</p>
          <ul className="linklist">
            {others.map((s) => (
              <li key={s.id}>
                <Link className="text-link" to={`/skills/${encodeURIComponent(s.id)}/start`}>{pick(s.label)} <ArrowRight /></Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
