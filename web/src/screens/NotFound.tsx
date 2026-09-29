import { useI18n } from '../i18n';
import { StateView } from '../components/StateView';

export default function NotFound() {
  const { t } = useI18n();
  return (
    <div className="shell narrow page">
      <StateView kind="empty" art="lost" title={t('notFound.title')} body={t('notFound.body')} />
    </div>
  );
}
