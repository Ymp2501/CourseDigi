// #/fields — every field of work we find courses for, with counts. Each row opens that field's course list.
import { useI18n } from '../i18n';
import { useAsync } from '../lib/useAsync';
import { Link } from '../lib/router';
import * as api from '../api';
import { PageHero } from '../components/PageHero';
import { ArrowRight } from '../components/Icons';
import { ErrorState, StateView } from '../components/StateView';
import { Skeleton } from '../components/Skeleton';
import { RoadmapCta } from '../components/RoadmapCta';

export default function Fields() {
  const { t, pick, num } = useI18n();
  const fields = useAsync(() => api.getFields(), []);
  return (
    <>
      <PageHero eyebrow={t('fields.eyebrow')} title={t('fields.title')} lead={t('fields.lead')}>
        <RoadmapCta />
      </PageHero>
      <div className="shell page">
        {fields.status === 'error' && !fields.data ? (
          <ErrorState error={fields.error} onRetry={fields.retry} page={false} />
        ) : !fields.data ? (
          <Skeleton label={t('fields.loading')} kind="rows" n={6} />
        ) : !fields.data.length ? (
          <StateView kind="empty" page={false} title={t('fields.empty.title')} body={t('fields.empty.body')} />
        ) : (
          <ol className="frows">
            {fields.data.map((f, i) => (
              <li key={f.id} data-rv="">
                <Link to={`/fields/${encodeURIComponent(f.id)}`} className="frow">
                  <span className="frow__num" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
                  <span className="frow__title">{pick(f.title)}</span>
                  <span className="frow__desc frow__desc--show">
                    {t('fields.counts', { n: num(f.courseCount), free: num(f.freeCount), roles: num(f.roleCount) })}
                  </span>
                  <span className="frow__badge" aria-hidden="true"><ArrowRight /></span>
                </Link>
              </li>
            ))}
          </ol>
        )}
      </div>
    </>
  );
}
