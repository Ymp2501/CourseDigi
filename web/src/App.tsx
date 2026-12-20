import { Suspense, useEffect, useRef, type ComponentType, type LazyExoticComponent } from 'react';
import { useLocation, matchPath, hasViewTransitions } from './lib/router';
import { useFlash } from './store/flash';
import { useI18n } from './i18n';
import { Header } from './components/Header';
import { Footer } from './components/Footer';
import { FlashBanner, GuestBanner, HelpingBanner, OfflineBanner } from './components/Banners';
import { ErrorBoundary } from './components/ErrorBoundary';
import { lazyRetry } from './lib/lazyRetry';
import { StateView } from './components/StateView';
import { useScrub } from './lib/scrub';
import Landing from './screens/Landing';

// Every screen except Landing is its own chunk, so first load stays small on slow data.
type Screen = LazyExoticComponent<ComponentType<{ params: Record<string, string> }>> | ComponentType<{ params: Record<string, string> }>;

const Roadmap = lazyRetry(() => import('./screens/Roadmap')); // #/roadmap (the plan used last) and #/plans/:planId

const ROUTES: Array<[string, Screen, { footer?: boolean }?]> = [
  ['/', Landing, { footer: true }],
  ['/start', lazyRetry(() => import('./screens/Entry')), { footer: true }],
  ['/education', lazyRetry(() => import('./screens/EducationLater')), { footer: true }],
  ['/birth-year', lazyRetry(() => import('./screens/start/BirthYear'))],
  ['/privacy', lazyRetry(() => import('./screens/start/Privacy')), { footer: true }],
  ['/guest', lazyRetry(() => import('./screens/start/GuestNotice'))],
  ['/start-over', lazyRetry(() => import('./screens/start/StartOver'))],
  ['/onboarding/:qid', lazyRetry(() => import('./screens/Onboarding'))],
  ['/roadmap', Roadmap],
  ['/plans', lazyRetry(() => import('./screens/Plans'))],
  ['/plans/:planId', Roadmap],
  ['/skills', lazyRetry(() => import('./screens/Skills')), { footer: true }],
  ['/skills/:skillId/start', lazyRetry(() => import('./screens/SkillStart'))],
  ['/progress', lazyRetry(() => import('./screens/Progress'))],
  ['/outcome', lazyRetry(() => import('./screens/Outcome'))],
  ['/settings', lazyRetry(() => import('./screens/Settings'))],
  ['/fields', lazyRetry(() => import('./screens/Fields')), { footer: true }],
  ['/fields/:fieldId', lazyRetry(() => import('./screens/FieldCourses')), { footer: true }],
  ['/jobs', lazyRetry(() => import('./screens/Jobs')), { footer: true }],
  ['/founder', lazyRetry(() => import('./screens/Founder')), { footer: true }],
  ['/account', lazyRetry(() => import('./screens/Account')), { footer: true }],
  ['/card', lazyRetry(() => import('./screens/Card')), { footer: true }],
  ['/card/new', lazyRetry(() => import('./screens/CardNew')), { footer: true }],
  ['/org', lazyRetry(() => import('./screens/Org')), { footer: true }],
];
const NotFound = lazyRetry(() => import('./screens/NotFound'));

function Loading() {
  const { t } = useI18n();
  return <StateView kind="loading" title={t('state.loading.title')} page={false} />;
}

export default function App() {
  const { path } = useLocation();
  const { onRouteChange } = useFlash();
  const { t } = useI18n();
  useScrub(); // one scroll engine for reveals + parallax on every page
  // After the first page: new screens fade in (CSS) unless the browser cross-fades them itself (View Transitions).
  const first = useRef(path);
  const moved = useRef(false);
  if (path !== first.current) moved.current = true;
  const fade = moved.current && !hasViewTransitions;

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
      <div className="banners">
        <FlashBanner />
        <OfflineBanner />
        <GuestBanner />
        <HelpingBanner />
      </div>
      <main id="main" tabIndex={-1} className="main">
        {/* key=path: a fresh boundary + fresh screen state on every route. */}
        <ErrorBoundary key={path}>
          <div className={fade ? 'route' : undefined}>
            <Suspense fallback={<Loading />}>
              <Screen params={params} />
            </Suspense>
          </div>
        </ErrorBoundary>
      </main>
      {match.footer && <Footer full={path === '/'} />}
    </>
  );
}
