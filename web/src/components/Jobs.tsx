// Job pieces shared by the Jobs page and the roadmap: the safety note, the search-links row and the card.
// We don't republish job-board ads: we say how many posts we found and link to searches on the job sites;
// only official / employer listings are shown in full. Never phone numbers or emails (the API sends none), and
// every outside link says plainly that it leaves CourseDigi.
import { useI18n } from '../i18n';
import type { JobListing, SearchLink } from '../api';
import { ArrowUpRight, Shield } from './Icons';

/** Required, visible safety warning wherever job posts are shown. */
export function SafetyNote({ compact }: { compact?: boolean }) {
  const { t } = useI18n();
  return (
    <p className={`safety${compact ? ' safety--compact' : ''}`} role="note">
      <Shield className="safety__icon" />
      <span><strong>{t('jobs.safety.title')}</strong> {t('jobs.safety.body')}</span>
    </p>
  );
}

/** "Search on <site> ↗" pill buttons: the main way to see the posts we counted. */
export function SearchLinks({ links, compact }: { links: SearchLink[]; compact?: boolean }) {
  const { t, pick } = useI18n();
  if (!links.length) return null;
  return (
    <div className={`search-links${compact ? ' search-links--compact' : ''}`}>
      <p className="search-links__head">{t('jobs.searchHead')}</p>
      <ul className="search-links__row">
        {links.map((l) => (
          <li key={l.site + l.url}>
            <a className="pill pill--light search-links__a" href={l.url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
              <span className="pill__label">{t('jobs.searchOn', { site: pick(l.label) })}</span> <ArrowUpRight />
              <span className="visually-hidden">{t('jobs.leaves')} {t('common.newTab')}</span>
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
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

export function JobCard({ job, headingRef }: { job: JobListing; headingRef?: (el: HTMLHeadingElement | null) => void }) {
  const { t, pick } = useI18n();
  const [key, vars] = when(job);
  const [srcKey, srcVars] = source(job);
  const place = [job.locality, pick(job.cityName)].filter(Boolean).join(', ');
  return (
    <article className="jcard">
      <p className={`jcard__src${job.sourceKind === 'official' ? ' is-official' : ''}`}>{t(srcKey, srcVars)}</p>
      <h3 className="jcard__title" tabIndex={-1} ref={headingRef}>{job.title}</h3>
      <p className="jcard__co">
        {job.company ?? <span className="muted">{t('jobs.employerHidden')}</span>}
        {place && <span className="jcard__place"> · {place}</span>}
      </p>
      <ul className="chips" aria-label={t('jobs.facts')}>
        <li>{job.salaryText ? <span className="chip chip--pay">{job.salaryText}</span> : <span className="chip">{t('jobs.salaryHidden')}</span>}</li>
        {job.experienceText && <li><span className="chip">{job.experienceText}</span></li>}
        {job.employmentType && <li><span className="chip">{job.employmentType}</span></li>}
      </ul>
      <p className="jcard__when">{t(key, vars)}</p>
      <a className="text-link jcard__link" href={job.url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
        {t('jobs.view', { domain: job.sourceDomain })} <ArrowUpRight />
        <span className="visually-hidden">{t('common.newTab')}</span>
      </a>
    </article>
  );
}
