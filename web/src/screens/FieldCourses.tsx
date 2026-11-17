// #/fields/:fieldId — "Courses for <field>": filters (free / Hindi / phone, kept in the URL), a paged list of
// course cards that link out to each course, and a call to make a personal roadmap.
import { useRef, type ReactNode } from 'react';
import { useI18n } from '../i18n';
import { Link, navigate, useLocation } from '../lib/router';
import { usePaged } from '../lib/usePaged';
import { useMedia } from '../lib/useMedia';
import * as api from '../api';
import { ApiError, type FieldCourseFilters, type FieldCourses as Page } from '../api';
import { PageHero } from '../components/PageHero';
import { Pill, PillLink } from '../components/PillButton';
import { Spinner } from '../components/Bits';
import { ArrowLeft, ArrowRight } from '../components/Icons';
import { CourseCard } from '../components/CourseCard';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';
import { FieldError } from '../components/Form';
import { RoadmapCta } from '../components/RoadmapCta';
import { Skeleton } from '../components/Skeleton';
import { NightArt, fieldMotif } from '../components/NightArt';
import { FieldVideos } from '../components/SkillVideo';

const PAGE = 20;
const FILTERS = [['free', 'fields.filter.free'], ['hi', 'fields.filter.hindi'], ['phone', 'fields.filter.phone']] as const;
type FilterKey = (typeof FILTERS)[number][0];

export default function FieldCourses({ params }: { params: Record<string, string> }) {
  const { t, pick, num } = useI18n();
  const { path, query } = useLocation();
  const fieldId = params.fieldId;
  const wide = useMedia('(min-width: 64rem)');
  const on = (k: FilterKey) => query.get(k) === '1';
  const filters: FieldCourseFilters = { free: on('free') || undefined, lang: on('hi') ? 'hi' : undefined, device: on('phone') ? 'phone' : undefined, limit: PAGE };
  const heads = useRef<Array<HTMLHeadingElement | null>>([]);
  const list = usePaged<Page, Page['courses'][number]>(
    (offset) => api.getFieldCourses(fieldId, { ...filters, offset }),
    (p) => p.courses,
    [fieldId, filters.free, filters.lang, filters.device],
    (i) => heads.current[i]?.focus(),
  );
  const { first } = list;

  const setFilter = (k: FilterKey, v: boolean) => {
    const q = new URLSearchParams(query);
    if (v) q.set(k, '1');
    else q.delete(k);
    const s = q.toString();
    navigate(`${path}${s ? `?${s}` : ''}`, { replace: true });
  };
  const anyFilter = FILTERS.some(([k]) => on(k));
  const back = <Link to="/fields" className="back back--dark"><ArrowLeft /><span>{t('fields.back')}</span></Link>;

  if (first.status === 'error' && first.error instanceof ApiError && first.error.code === 'not_found')
    return (
      <>
        <PageHero top={back} title={t('notFound.title')} lead={t('fields.notFound')} art={<NightArt motif="lost" />} />
        <div className="shell page">
          <PillLink to="/fields" arrow>{t('fields.seeAll')}</PillLink>
        </div>
      </>
    );

  const data = first.data;
  let body: ReactNode;
  if (!data) {
    body = first.status === 'error'
      ? <ErrorState error={first.error} onRetry={first.retry} page={false} />
      : <Skeleton label={t('fields.loadingCourses')} kind="cards" />;
  } else {
    body = (
      <>
        <p role="status" className="muted list-status">
          {first.status === 'loading' ? <><Spinner /> {t('roadmap.updating')}</> : t('fields.shown', { shown: num(list.items.length), total: num(list.total) })}
        </p>
        {first.status === 'error' && <div role="alert"><FieldError>{t(errorMessageKey(first.error))}</FieldError></div>}
        {list.items.length ? (
          <ul className="card-grid">
            {list.items.map((c, i) => (
              <li key={c.id}><CourseCard course={c} headingRef={(el) => (heads.current[i] = el)} /></li>
            ))}
          </ul>
        ) : (
          <StateView
            kind="empty" page={false} showHome={false}
            title={t('fields.none.title')} body={t('fields.none.body')}
            actions={anyFilter && <Pill variant="light" onClick={() => navigate(path, { replace: true })}>{t('fields.clear')}</Pill>}
          />
        )}
        {list.items.length < list.total && (
          <div className="actions">
            <Pill variant="outline" onClick={list.more} disabled={list.moreState.status === 'loading'} aria-busy={list.moreState.status === 'loading' || undefined}>
              {list.moreState.status === 'loading' ? t('common.loading') : t('fields.more', { n: num(list.total - list.items.length) })}
            </Pill>
          </div>
        )}
        {list.moreState.status === 'error' && <div role="alert"><FieldError>{t(errorMessageKey(list.moreState.error))}</FieldError></div>}
      </>
    );
  }

  return (
    <>
      <PageHero
        top={back}
        eyebrow={t('fields.coursesEyebrow')}
        title={data ? t('fields.coursesTitle', { field: pick(data.field.title) }) : t('fields.loadingCourses')}
        lead={t('fields.coursesLead')}
        art={<NightArt motif={fieldMotif(fieldId)} />}
      >
        <RoadmapCta />
      </PageHero>
      <div className="shell page">
        <fieldset className="filters" data-rv="">
          <legend className="filters__legend">{t('fields.filter.legend')}</legend>
          <div className="filters__row">
            {FILTERS.map(([k, label]) => (
              <label key={k} className={`toggle${on(k) ? ' is-on' : ''}`}>
                <input type="checkbox" checked={on(k)} onChange={(e) => setFilter(k, e.target.checked)} />
                <span>{t(label)}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <p className="skill-link" data-rv="">
          <Link className="text-link" to={`/skills?group=${encodeURIComponent(fieldId)}`}>{t('skills.fromField')} <ArrowRight /></Link>
        </p>
        {wide ? (
          <div className="fc">
            <div className="fc__main">{body}</div>
            <aside className="fc__side" aria-label={t('videos.addonTitle')}>
              <FieldVideos fieldId={fieldId} />
            </aside>
          </div>
        ) : (
          <>
            <FieldVideos fieldId={fieldId} folded />
            {body}
          </>
        )}
      </div>
    </>
  );
}
