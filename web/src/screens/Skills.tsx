// #/skills?group= — "Learn a skill": every skill we can make a learning path for, grouped by area (popular first),
// searchable in Hindi or English. Each skill shows "N courses · M free" (+ a Hindi badge) and opens its questions.
// ?group=<id> (from a field's course page) shows that area only, with a way to see all. No profile needed to browse.
// When no skill matches what was typed ("pandas", "vlookup"), the same text is searched as a smaller topic: free
// lessons and our courses that mention it (components/TopicBox).
import { useEffect, useState } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import { Link, useLocation } from '../lib/router';
import { loadSkillCatalog, normText } from '../lib/skillCatalog';
import type { SkillGroup } from '../api';
import { PageHero } from '../components/PageHero';
import { Pill } from '../components/PillButton';
import { ArrowLeft, ArrowRight } from '../components/Icons';
import { TextField } from '../components/Form';
import { ErrorState, StateView } from '../components/StateView';
import { Skeleton } from '../components/Skeleton';
import { JobSwitch } from '../components/FlowSwitch';
import { TopicResults } from '../components/TopicBox';

export default function Skills() {
  const { t, pick, num } = useI18n();
  const { query } = useLocation();
  const cat = useAsync(loadSkillCatalog, []);
  const [q, setQ] = useState('');
  const topicQ = useDebounced(q.trim(), 350);
  const all = cat.data?.groups ?? [];
  const only = all.find((g) => g.id === query.get('group'));
  const needle = normText(q);
  const hit = (g: SkillGroup) => (text: { en: string; hi: string }) =>
    !needle || [text.en, text.hi, g.title.en, g.title.hi].some((x) => normText(x).includes(needle));
  const groups = (only ? [only] : all)
    .map((g) => ({ ...g, skills: g.skills.filter((s) => hit(g)(s.label)) }))
    .filter((g) => g.skills.length);
  const found = groups.reduce((n, g) => n + g.skills.length, 0);

  let body;
  if (cat.status === 'error' && !cat.data) body = <ErrorState error={cat.error} onRetry={cat.retry} page={false} />;
  else if (!cat.data) body = <Skeleton label={t('skills.loading')} kind="rows" n={6} />;
  else
    body = (
      <>
        <div className="panel searchbox">
          <TextField label={t('skills.search')} hint={t('skills.searchHint')} type="search" autoComplete="off" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <p role="status" className="muted list-status">{needle ? t('skills.found', { n: num(found) }) : ''}</p>
        {only && (
          <p className="skills-area">
            {t('skills.onlyArea', { area: pick(only.title) })}{' '}
            <Link className="text-link" to="/skills">{t('skills.showAll')} <ArrowRight /></Link>
          </p>
        )}
        {groups.length ? (
          groups.map((g) => (
            <section key={g.id} className="sgroup" aria-labelledby={`g-${g.id}`}>
              <h2 id={`g-${g.id}`} className="sgroup__title">{pick(g.title)}</h2>
              <ul className="stiles">
                {g.skills.map((s) => (
                  <li key={s.id}>
                    <Link className="stile" to={`/skills/${encodeURIComponent(s.id)}/start`}>
                      <span className="stile__title">{pick(s.label)}</span>
                      <span className="stile__meta">
                        {t('skills.counts', { n: num(s.courseCount), free: num(s.freeCount) })}
                        {s.hindiCount > 0 && <span className="chip chip--accent stile__hi">{t('skills.hindi')}</span>}
                      </span>
                      <span className="stile__go" aria-hidden="true"><ArrowRight /></span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))
        ) : (
          <>
            <StateView
              kind="empty" page={false} showHome={false}
              title={t('skills.none.title', { q })} body={t('skills.none.body')}
              actions={<Pill variant="light" onClick={() => setQ('')}>{t('skills.clear')}</Pill>}
            />
            {topicQ.length >= 2 && normText(topicQ) === needle && (
              <section className="topic topic--fallback" aria-labelledby="topic-fallback">
                <p className="addon__eyebrow">{t('topic.eyebrow')}</p>
                <h2 className="topic__title" id="topic-fallback">{t('topic.skillsFallback', { q: topicQ })}</h2>
                <TopicResults text={topicQ} />
              </section>
            )}
          </>
        )}
      </>
    );

  return (
    <>
      <PageHero eyebrow={t('skills.eyebrow')} title={t('skills.title')} lead={t('skills.lead')} top={<BackToWant />} />
      <div className="shell page">
        {body}
        <JobSwitch />
      </div>
    </>
  );
}

/** While making a new plan (from "What do you want?"), a way back to that choice. */
function BackToWant() {
  const { t } = useI18n();
  const { status } = useSession();
  const { query } = useLocation();
  if (status === 'none' || query.get('from') !== 'want') return null;
  return <Link to={`/onboarding/want${query.get('new') ? '?new=1' : ''}`} className="back back--dark"><ArrowLeft /><span>{t('common.back')}</span></Link>;
}

/** `value`, once it has stopped changing for `ms` (so the topic search doesn't run on every key press). */
function useDebounced(value: string, ms: number): string {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(id);
  }, [value, ms]);
  return v;
}
