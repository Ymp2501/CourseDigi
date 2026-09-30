import { useI18n } from '../i18n';
import { PageTitle } from '../components/PageTitle';
import { PillLink } from '../components/PillButton';
import { ArrowUpRight } from '../components/Icons';

const LINKS = [
  ['swayam', 'https://swayam.gov.in/'],
  ['ncs', 'https://www.ncs.gov.in/'],
  ['sid', 'https://www.skillindiadigital.gov.in/'],
  ['nsp', 'https://scholarships.gov.in/'],
] as const;

/** For people not job-hunting in the next 12 months: learn a skill alongside studies. No profile needed. */
export default function EducationLater() {
  const { t } = useI18n();
  return (
    <section className="shell narrow page">
      <PageTitle>{t('education.title')}</PageTitle>
      <p className="lead">{t('education.lead')}</p>
      <PillLink to="/skills" arrow block>{t('education.skillCta')}</PillLink>
      <h2>{t('education.linksTitle')}</h2>
      <p>{t('education.linksLead')}</p>
      <ul className="rows">
        {LINKS.map(([k, href]) => (
          <li key={k}>
            <a className="row-link row-link--stack" href={href} target="_blank" rel="noopener noreferrer">
              <span>
                <strong>{t(`education.link.${k}.name`)}</strong>
                <span className="muted block">{t(`education.link.${k}.desc`)}</span>
              </span>
              <ArrowUpRight />
              <span className="visually-hidden">{t('common.newTab')}</span>
            </a>
          </li>
        ))}
      </ul>
      <p>{t('education.changedMind')}</p>
      <PillLink to="/birth-year" variant="light" arrow>{t('education.startAnyway')}</PillLink>
    </section>
  );
}
