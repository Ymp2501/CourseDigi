// #/jobs?city=&field=&role= — job posts in the last 30 days, the honest way: we count posts on public job sites
// for a city (and optional field or job) and link to searches on those sites; we don't copy their ads. Only
// official / employer listings are shown in full. Choices live in the URL so the page can be shared or reloaded.
// The safety warning is always visible.
import { useI18n } from '../i18n';
import { navigate, useLocation } from '../lib/router';
import { useAsync } from '../lib/useAsync';
import { useSession } from '../store/session';
import * as api from '../api';
import { PageHero } from '../components/PageHero';
import { Spinner } from '../components/Bits';
import { Shield } from '../components/Icons';
import { JobCard, JobCount, SafetyNote, SearchLinks } from '../components/Jobs';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';
import { FieldError } from '../components/Form';
import { Skeleton } from '../components/Skeleton';
import { RoadmapCta } from '../components/RoadmapCta';

const LIMIT = 50; // official / employer listings are few; no paging needed

export default function Jobs() {
  const { t } = useI18n();
  return (
    <>
      <PageHero eyebrow={t('jobs.eyebrow')} title={t('jobs.title')} lead={t('jobs.lead')}>
        <RoadmapCta />
      </PageHero>
      <div className="shell page">
        <SafetyNote />
        <JobsBody />
      </div>
    </>
  );
}

function JobsBody() {
  const { t } = useI18n();
  const { answers } = useSession();
  const cities = useAsync(() => api.getJobCities(), []);
  // Pickers for field and job are optional: if they fail to load, the page still works without them.
  const fields = useAsync(() => api.getFields().catch(() => []), []);
  const roles = useAsync(() => api.listRoles().catch(() => []), []);
  if (!cities.data)
    return cities.status === 'error'
      ? <ErrorState error={cities.error} onRetry={cities.retry} page={false} />
      : <Skeleton label={t('jobs.loading')} kind="box" n={2} />;
  if (!cities.data.length) return <StateView kind="empty" page={false} title={t('jobs.none.title')} body={t('jobs.noCities')} />;
  return <JobsList cities={cities.data} fields={fields.data ?? []} roles={roles.data ?? []} myCity={answers.cityId} />;
}

function JobsList({ cities, fields, roles, myCity }: { cities: api.JobCity[]; fields: api.FieldSummary[]; roles: api.RoleSummary[]; myCity?: string }) {
  const { t, date, pick } = useI18n();
  const { path, query } = useLocation();
  const has = (id?: string | null) => !!id && cities.some((c) => c.cityId === id);
  const city = has(query.get('city')) ? query.get('city')! : has(myCity) ? myCity! : cities[0].cityId;
  const field = query.get('field') || undefined;
  const role = query.get('role') || undefined;
  const res = useAsync(() => api.getJobs({ city, field, role, limit: LIMIT, offset: 0 }), [city, field, role]);
  const cityName = pick(cities.find((c) => c.cityId === city)!.name);
  const sortedRoles = [...roles].sort((a, b) => pick(a.title).localeCompare(pick(b.title)));

  // Field and job narrow the same list, so choosing one clears the other.
  const set = (k: 'city' | 'field' | 'role', v?: string) => {
    const q = new URLSearchParams(query);
    q.set('city', city);
    if (v) q.set(k, v);
    else q.delete(k);
    if (k === 'field') q.delete('role');
    if (k === 'role') q.delete('field');
    navigate(`${path}?${q.toString()}`, { replace: true });
  };

  const p = res.data;
  return (
    <>
      <form className="filters filters--jobs" onSubmit={(e) => e.preventDefault()} aria-label={t('jobs.filters')} data-rv="">
        <div className="field">
          <label className="field__label" htmlFor="job-city">{t('jobs.city')}</label>
          <select id="job-city" className="input select" value={city} onChange={(e) => set('city', e.target.value)}>
            {cities.map((c) => <option key={c.cityId} value={c.cityId}>{pick(c.name)}</option>)}
          </select>
        </div>
        {fields.length > 0 && (
          <div className="field">
            <label className="field__label" htmlFor="job-field">{t('jobs.field')}</label>
            <select id="job-field" className="input select" value={field ?? ''} onChange={(e) => set('field', e.target.value || undefined)}>
              <option value="">{t('jobs.allFields')}</option>
              {fields.map((f) => <option key={f.id} value={f.id}>{pick(f.title)}</option>)}
            </select>
          </div>
        )}
        {sortedRoles.length > 0 && (
          <div className="field">
            <label className="field__label" htmlFor="job-role">{t('jobs.roleLabel')}</label>
            <select id="job-role" className="input select" value={role ?? ''} onChange={(e) => set('role', e.target.value || undefined)}>
              <option value="">{t('jobs.allRoles')}</option>
              {sortedRoles.map((r) => <option key={r.id} value={r.id}>{pick(r.title)}</option>)}
            </select>
          </div>
        )}
      </form>

      <p role="status" className="muted list-status">{res.status === 'loading' && p && <><Spinner /> {t('roadmap.updating')}</>}</p>
      {!p ? (
        res.status === 'error'
          ? <ErrorState error={res.error} onRetry={res.retry} page={false} />
          : <Skeleton label={t('jobs.loading')} kind="box" n={2} />
      ) : (
        <>
          {res.status === 'error' && <div role="alert"><FieldError>{t(errorMessageKey(res.error))}</FieldError></div>}
          <section className="jobbox jobbox--page" aria-labelledby="jobs-count" data-rv="">
            <JobCount id="jobs-count" n={p.total} city={cityName} days={p.windowDays} />
            <p className="muted jobbox__sample">{t('jobs.asOf', { date: date(p.asOf), days: p.windowDays })}</p>
            {p.searchLinks?.length ? <SearchLinks links={p.searchLinks} /> : <p className="jobbox__hint">{t('jobs.pickForLinks')}</p>}
          </section>

          {p.jobs.length > 0 ? (
            <section aria-labelledby="jobs-listed">
              <h2 id="jobs-listed" className="list-head">{t('jobs.listedTitle')}</h2>
              <p className="muted">{t('jobs.listedHelp')}</p>
              <ul className="card-grid">
                {p.jobs.map((j) => <li key={j.id}><JobCard job={j} /></li>)}
              </ul>
            </section>
          ) : (
            <section className="why-links" aria-labelledby="why-links" data-rv="">
              <Shield className="why-links__icon" aria-hidden="true" />
              <div>
                <h2 id="why-links" className="h3">{t('jobs.why.title')}</h2>
                <p>{t('jobs.why.body')}</p>
              </div>
            </section>
          )}
        </>
      )}
    </>
  );
}
