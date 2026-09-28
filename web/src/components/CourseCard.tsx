import { useI18n } from '../i18n';
import type { FieldCourse } from '../api';
import { Chip } from './Bits';
import { ArrowUpRight } from './Icons';

/** A course in a field's list. Links out to the course, like the roadmap's course steps. */
export function CourseCard({ course: c, headingRef }: { course: FieldCourse; headingRef?: (el: HTMLHeadingElement | null) => void }) {
  const { t, pick, num } = useI18n();
  return (
    <article className="ccard">
      <h3 className="ccard__title" tabIndex={-1} ref={headingRef}>{pick(c.title)}</h3>
      <p className="ccard__provider">{c.provider}</p>
      <ul className="chips" aria-label={t('roadmap.courseFacts')}>
        <li>{c.costInr === 0 ? <Chip tone="free">{t('roadmap.free')}</Chip> : <Chip tone="paid">₹{num(c.costInr)}</Chip>}</li>
        <li><Chip>{t('fields.hours', { n: num(c.totalHours) })}</Chip></li>
        <li><Chip>{c.languages.map((l) => t(`lang.${l}`)).join(' / ')}</Chip></li>
        <li><Chip>{t(`roadmap.device.${c.device}`)}</Chip></li>
      </ul>
      {c.skills.length > 0 && (
        <p className="ccard__skills">
          <span className="ccard__label">{t('fields.skills')}</span> {c.skills.slice(0, 4).map(pick).join(' · ')}
        </p>
      )}
      <a className="text-link ccard__link" href={c.url} target="_blank" rel="noopener noreferrer">
        {t('roadmap.open', { provider: c.provider })} <ArrowUpRight />
        <span className="visually-hidden">{t('common.newTab')}</span>
      </a>
    </article>
  );
}
