import { useI18n } from '../i18n';
import type { Course } from '../api';
import { Chip } from './Bits';

/** Cost / duration / language / device chips for a course. FREE is green and unmistakable. */
export function CourseMeta({ course, weeks }: { course: Course; weeks: number }) {
  const { t, num } = useI18n();
  return (
    <ul className="chips" aria-label={t('roadmap.courseFacts')}>
      <li>{course.costInr === 0 ? <Chip tone="free">{t('roadmap.free')}</Chip> : <Chip tone="paid">₹{num(course.costInr)}</Chip>}</li>
      <li><Chip>{t(weeks === 1 ? 'roadmap.weeksOne' : 'roadmap.weeksMany', { n: weeks })}</Chip></li>
      <li><Chip>{course.languages.map((l) => t(`lang.${l}`)).join(' / ')}</Chip></li>
      <li><Chip>{t(`roadmap.device.${course.device}`)}</Chip></li>
    </ul>
  );
}
