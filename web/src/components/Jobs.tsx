// Job pieces shared by the Jobs page and the roadmap: the safety note, the one-line search links, the count
// headline and the card. We don't republish job-board ads: we say how many posts we found and link to searches on
// the job sites; only official / employer listings are shown in full. Never phone numbers or emails (the API sends
// none), and every outside link says plainly (to screen readers too) that it leaves CourseDigi.
import { useI18n } from '../i18n';
import type { JobListing, SearchLink } from '../api';
import { Shield } from './Icons';

/** Required, visible safety warning wherever job posts are shown — once per page. */
export function SafetyNote() {
  const { t } = useI18n();
  return (
    <p className="safety" role="note">
      <Shield className="safety__icon" />
      <span><strong>{t('jobs.safety.title')}</strong> {t('jobs.safety.body')}</span>
    </p>
  );
}

/** Short visible names; the full name is still spoken. */
const SHORT: Record<string, string> = { ncs: 'NCS' };

/** "Search: NCS ↗ · Indeed ↗ · Naukri ↗ · Google ↗" — one compact line of links to searches on job sites.
 *  The dots are CSS (a dot that would start a wrapped line is clipped away). */
export function SearchLinks({ links }: { links: SearchLink[] }) {
  const { t, pick } = useI18n();
  if (!links.length) return null;
  return (
    <p className="search-line">
      <span className="search-line__head">{t('jobs.searchHead')}</span>{' '}
      <span className="search-line__links">
      {links.map((l) => {
        const full = pick(l.label);
        const short = SHORT[l.site];
        return (
          <span key={l.site + l.url} className="search-line__item">
            <a href={l.url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
              {short ? <><span aria-hidden="true">{short}</span><span className="visually-hidden">{full}</span></> : full}
              <span aria-hidden="true" className="ext">↗</span>
              <span className="visually-hidden"> {t('jobs.leaves')} {t('common.newTab')}</span>
            </a>
          </span>
        );
      })}
      </span>
    </p>
  );
}

/**
 * "14 job posts found in Jaipur in the 30 days up to 3 Oct" with the number drawn large — the number appears once.
 * `asOf` (YYYY-MM-DD) is the window's last day: today, or the last job-collection date when that is earlier, so the
 * sentence stays true as the data ages. (The sentence is translated as a whole; we only wrap the {n} part.)
 */
export function JobCount({ n, city, days, asOf, as: H = 'h2', id }: { n: number; city: string; days: number; asOf: string; as?: 'h2' | 'h3'; id?: string }) {
  const { t, num, date } = useI18n();
  if (!n) return <H id={id} className="jobbox__head">{t('jobs.none.body', { city, date: date(asOf) })}</H>;
  const [a, b = ''] = t('jobs.found', { n: '\u0001', city, days, date: date(asOf) }).split('\u0001');
  return <H id={id} className="jobbox__head">{a}<span className="jobbox__n">{num(n)}</span>{b}</H>;
}

function source(j: JobListing): [string, Record<string, string>] {
  if (j.sourceKind === 'official') return ['jobs.source.official', { name: j.sourceName || j.sourceDomain }];
  if (j.sourceKind === 'employer') return ['jobs.source.employer', { domain: j.sourceDomain }];
  return ['jobs.source.site', { domain: j.sourceDomain }];
}

function when(j: JobListing): [string, { n: number }] {
  const k = j.dateKind === 'posted' ? 'posted' : 'seen';
  return [`jobs.${k}${j.daysAgo <= 0 ? 'Today' : j.daysAgo === 1 ? 'One' : 'Many'}`, { n: j.daysAgo }];
}

/** Title, employer · area, salary chip, when, source, and "View post ↗" (stretched over the card). */
export function JobCard({ job, headingRef }: { job: JobListing; headingRef?: (el: HTMLHeadingElement | null) => void }) {
  const { t, pick } = useI18n();
  const [key, vars] = when(job);
  const [srcKey, srcVars] = source(job);
  const place = [job.locality, pick(job.cityName)].filter(Boolean).join(', ');
  const extra = [job.experienceText, job.employmentType].filter(Boolean).join(' · ');
  return (
    <article className="jcard">
      <h3 className="jcard__title" tabIndex={-1} ref={headingRef}>{job.title}</h3>
      <p className="jcard__co">
        {job.company ?? <span className="muted">{t('jobs.employerHidden')}</span>}
        {place && <span className="jcard__place"> · {place}</span>}
      </p>
      <p className="jcard__facts">
        {job.salaryText ? <span className="chip chip--pay">{job.salaryText}</span> : <span className="chip">{t('jobs.salaryHidden')}</span>}
        {extra && <span className="muted"> {extra}</span>}
      </p>
      <p className="jcard__when">
        {t(key, vars)} · <span className={job.sourceKind === 'official' ? 'jcard__src is-official' : 'jcard__src'}>{t(srcKey, srcVars)}</span>
      </p>
      <a className="text-link jcard__link" href={job.url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
        {t('jobs.view')}
        <span className="visually-hidden"> {t('jobs.viewSr', { domain: job.sourceDomain })} {t('common.newTab')}</span>
        <span aria-hidden="true" className="ext">↗</span>
      </a>
    </article>
  );
}
