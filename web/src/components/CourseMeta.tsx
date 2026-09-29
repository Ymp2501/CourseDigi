import { useI18n } from '../i18n';
import type { Course } from '../api';
import { Chip } from './Bits';
import { CostHow, PriceChip } from './CoursePrice';

/**
 * Cost / duration / language / device chips for a course. FREE is green and unmistakable; a paid course shows its
 * TOTAL cost and a small "How is this worked out?" disclosure under the chips.
 */
export function CourseMeta({ course, weeks }: { course: Course; weeks: number }) {
  const { t } = useI18n();
  return (
    <>
      <ul className="chips" aria-label={t('roadmap.courseFacts')}>
        <li><PriceChip course={course} /></li>
        <li><Chip>{t(weeks === 1 ? 'roadmap.weeksOne' : 'roadmap.weeksMany', { n: weeks })}</Chip></li>
        <li><Chip>{course.languages.map((l) => t(`lang.${l}`)).join(' / ')}</Chip></li>
        <li><Chip>{t(`roadmap.device.${course.device}`)}</Chip></li>
      </ul>
      <CostHow course={course} />
    </>
  );
}
