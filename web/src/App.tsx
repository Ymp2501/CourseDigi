import { lazy, Suspense, useEffect, type ComponentType, type LazyExoticComponent } from 'react';
import { useLocation, matchPath } from './lib/router';
import { useFlash } from './store/flash';
import { useI18n } from './i18n';
import { Header } from './components/Header';
import { Footer } from './components/Footer';
import { FlashBanner, GuestBanner, OfflineBanner } from './components/Banners';
import { ErrorBoundary } from './components/ErrorBoundary';
import { StateView } from './components/StateView';
import Landing from './screens/Landing';

// Every screen except Landing is its own chunk, so first load stays small on slow data.
type Screen = LazyExoticComponent<ComponentType<{ params: Record<string, string> }>> | ComponentType<{ params: Record<string, string> }>;

const ROUTES: Array<[string, Screen, { footer?: boolean }?]> = [
  ['/', Landing, { footer: true }],
  ['/start', lazy(() => import('./screens/Entry')), { footer: true }],
  ['/education', lazy(() => import('./screens/EducationLater')), { footer: true }],
  ['/signup', lazy(() => import('./screens/auth/ContactStep'))],
  ['/login', lazy(() => import('./screens/auth/ContactStep'))],
  ['/verify', lazy(() => import('./screens/auth/OtpStep'))],
  ['/birth-year', lazy(() => import('./screens/auth/BirthYearStep'))],
  ['/privacy', lazy(() => import('./screens/auth/PrivacyStep')), { footer: true }],
  ['/consent', lazy(() => import('./screens/Consent'))],
  ['/onboarding/:qid', lazy(() => import('./screens/Onboarding'))],
  ['/roadmap', lazy(() => import('./screens/Roadmap'))],
  ['/progress', lazy(() => import('./screens/Progress'))],
  ['/outcome', lazy(() => import('./screens/Outcome'))],
  ['/settings', lazy(() => import('./screens/Settings'))],
];
const NotFound = lazy(() => import('./screens/NotFound'));

function Loading() {
  const { t } = useI18n();
  return <StateView kind="loading" title={t('state.loading.title')} page={false} />;
}

export default function App() {
  const { path } = useLocation();
  const { onRouteChange } = useFlash();
  const { t } = useI18n();

  let match: { Screen: Screen; params: Record<string, string>; footer?: boolean } = { Screen: NotFound, params: {}, footer: true };
  for (const [pattern, Screen, opts] of ROUTES) {
    const params = matchPath(pattern, path);
    if (params) {
      match = { Screen, params, footer: opts?.footer };
      break;
    }
  }

  useEffect(() => {
    window.scrollTo(0, 0);
    onRouteChange();
  }, [path, onRouteChange]);

  const { Screen, params } = match;
  return (
    <>
      <a className="skip" href="#main" onClick={(e) => {
        e.preventDefault();
        document.getElementById('main')?.focus();
      }}>
        {t('common.skipToContent')}
      </a>
      <Header />
      <FlashBanner />
      <OfflineBanner />
      <GuestBanner />
      <main id="main" tabIndex={-1} className="main">
        {/* key=path: a fresh boundary + fresh screen state on every route. */}
        <ErrorBoundary key={path}>
          <Suspense fallback={<Loading />}>
            <Screen params={params} />
          </Suspense>
        </ErrorBoundary>
      </main>
      {match.footer && <Footer />}
    </>
  );
}
