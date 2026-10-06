import type { ReactNode } from 'react';
import { useI18n } from '../i18n';
import type { Course } from '../api';
import { Chip } from './Bits';
import { PriceChip, useCostText } from './CoursePrice';
import { Monitor, Phone } from './Icons';

type Facts = Pick<Course, 'costInr' | 'costType' | 'costEstimate' | 'monthlyInr' | 'months' | 'yearlyInr' | 'years' | 'freeTrialDays'
  | 'financialAid' | 'auditFree' | 'costNote' | 'languages' | 'device' | 'credential' | 'recognition'>;

/**
 * At most three chips — price (FREE is green; a paid course shows its TOTAL) · duration · language — and the
 * device as a small icon with a spoken label ("Works on a phone" / "Needs a computer").
 */
export function CourseChips({ course, duration }: { course: Facts; duration: string }) {
  const { t } = useI18n();
  const dev = t(`roadmap.device.${course.device}`);
  return (
    <ul className="chips" aria-label={t('roadmap.courseFacts')}>
      <li><PriceChip course={course} /></li>
      <li><Chip>{duration}</Chip></li>
      <li><Chip>{course.languages.map((l) => t(`lang.${l}`)).join(' / ')}</Chip></li>
      <li className="dev" title={dev}>
        {course.device === 'phone' ? <Phone /> : <Monitor />}
        <span className="visually-hidden">{dev}</span>
      </li>
    </ul>
  );
}

/**
 * "More details": one closed disclosure holding the certificate, how a paid total is worked out, and any extra
 * rows the caller adds (skills, "do this after", why a paid course …). Keeps course cards short.
 */
export function CourseMore({ course, children }: { course: Facts; children?: ReactNode }) {
  const { t, pick } = useI18n();
  const cost = useCostText(course);
  return (
    <details className="more">
      <summary>{t('course.more')}</summary>
      <dl className="facts">
        <div><dt>{t('roadmap.certificate')}</dt><dd>{pick(course.credential)} <span className="muted">({t(`roadmap.recognition.${course.recognition}`)})</span></dd></div>
        {cost && <div><dt>{t('cost.how')}</dt><dd>{cost}</dd></div>}
        {course.costNote && course.costInr === 0 && <div><dt>{t('roadmap.costNote')}</dt><dd>{pick(course.costNote)}</dd></div>}
        {children}
      </dl>
    </details>
  );
}

/** "Open course ↗" — the spoken name says whose site it opens and that it leaves CourseDigi.
 * Portal links (no page for this one course, e.g. Skill India) say "Go to the website" plus what to do there. */
export function OpenCourse({ course, className }: { course: Pick<Course, 'url' | 'provider' | 'linkKind' | 'linkHint'>; className?: string }) {
  const { t, pick } = useI18n();
  const portal = course.linkKind === 'portal';
  const link = (
    <a className={`text-link${className ? ` ${className}` : ''}`} href={course.url} target="_blank" rel="noopener noreferrer">
      {t(portal ? 'course.openPortal' : 'course.open')}
      <span className="visually-hidden"> {t('course.openSr', { provider: course.provider })} {t('common.newTab')}</span>
      <span aria-hidden="true" className="ext">↗</span>
    </a>
  );
  if (!portal || !course.linkHint) return link;
  return (
    <span className="open-portal">
      {link}
      <span className="open-portal__hint">{pick(course.linkHint)}</span>
    </span>
  );
}
