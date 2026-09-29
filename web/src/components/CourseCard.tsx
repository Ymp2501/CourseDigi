import { useI18n } from '../i18n';
import type { FieldCourse } from '../api';
import { CourseChips, CourseMore, OpenCourse } from './CourseMeta';

/** A course in a field's list: title, provider, three chips, "More details", and "Open course ↗". */
export function CourseCard({ course: c, headingRef }: { course: FieldCourse; headingRef?: (el: HTMLHeadingElement | null) => void }) {
  const { t, pick, num } = useI18n();
  return (
    <article className="ccard">
      <h3 className="ccard__title" tabIndex={-1} ref={headingRef}>{pick(c.title)}</h3>
      <p className="ccard__provider">{c.provider}</p>
      <CourseChips course={c} duration={t('fields.hours', { n: num(c.totalHours) })} />
      <div className="cfoot">
      <CourseMore course={c}>
        {c.skills.length > 0 && <div><dt>{t('fields.skills')}</dt><dd>{c.skills.slice(0, 4).map(pick).join(' · ')}</dd></div>}
      </CourseMore>
      <OpenCourse url={c.url} provider={c.provider} className="ccard__link" />
      </div>
    </article>
  );
}
