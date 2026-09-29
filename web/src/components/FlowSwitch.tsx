// A quiet way to switch between the two flows (to recover from a misclick): "Looking for a job instead?" on the
// skill pages, "Just want to learn one skill?" on the first job question.
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { Link } from '../lib/router';
import { ArrowRight } from './Icons';

export function JobSwitch() {
  const { t } = useI18n();
  const { status, jobPlan } = useSession();
  const to = status === 'none' ? '/start' : jobPlan ? `/plans/${encodeURIComponent(jobPlan.id)}` : '/onboarding/qualification?new=1';
  return (
    <p className="switch">
      <span>{t('switch.job')}</span>{' '}
      <Link className="text-link" to={to}>{t(jobPlan ? 'switch.openJob' : 'switch.makeJob')} <ArrowRight /></Link>
    </p>
  );
}

export function SkillSwitch() {
  const { t } = useI18n();
  return (
    <p className="switch">
      <span>{t('switch.skill')}</span>{' '}
      <Link className="text-link" to="/skills">{t('switch.pickSkill')} <ArrowRight /></Link>
    </p>
  );
}
