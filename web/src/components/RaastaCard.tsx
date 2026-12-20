// The Raasta card: name, card code and organisation, big and clear, with a "Print" button that prints only the card
// (twice, so one copy can stay with the organisation or family). The PIN is never shown or printed.
import { createPortal } from 'react-dom';
import { useI18n } from '../i18n';
import { prettyCode } from '../lib/orgs';
import { Pill } from './PillButton';
import { RaastaHand } from './Icons';

interface Props {
  firstName: string;
  cardCode: string;
  orgName?: string | null;
  orgCity?: string | null;
}

function CardFace({ firstName, cardCode, orgName, orgCity }: Props) {
  const { t } = useI18n();
  return (
    <div className="rcard">
      <div className="rcard__top">
        <span className="rcard__brand"><RaastaHand /> Raasta</span>
        <span className="rcard__kind">{t('card.face.title')}</span>
      </div>
      <p className="rcard__name">{firstName}</p>
      <p className="rcard__label">{t('card.face.code')}</p>
      <p className="rcard__code" aria-label={prettyCode(cardCode).split('').join(' ')}>{prettyCode(cardCode)}</p>
      {orgName && <p className="rcard__org">{orgCity ? `${orgName}, ${orgCity}` : orgName}</p>}
      <p className="rcard__how">{t('card.face.how')}</p>
    </div>
  );
}

export function RaastaCard(p: Props) {
  const { t } = useI18n();
  const print = () => {
    document.body.classList.add('print-card');
    const done = () => {
      document.body.classList.remove('print-card');
      window.removeEventListener('afterprint', done);
    };
    window.addEventListener('afterprint', done);
    window.print();
    window.setTimeout(done, 1000);
  };
  return (
    <div className="stack">
      <CardFace {...p} />
      <div className="actions">
        <Pill variant="outline" onClick={print}>{t('card.print')}</Pill>
      </div>
      {createPortal(
        <div className="print-root" aria-hidden="true">
          <CardFace {...p} />
          <CardFace {...p} />
        </div>,
        document.body,
      )}
    </div>
  );
}
