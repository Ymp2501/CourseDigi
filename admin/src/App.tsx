import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, ApiError, setSessionExpiredHandler } from './api';
import { Book, Chart, Flask, Grid, LogOut, People, Shield, Spark } from './components/Icons';
import { ErrorBox, Loading, PageHead, ToastProvider, useToast } from './components/ui';
import { useAsync } from './hooks';
import { useLoc } from './router';
import { Audit } from './screens/Audit';
import { Courses } from './screens/Courses';
import { Dashboard } from './screens/Dashboard';
import { Demand } from './screens/Demand';
import { Login } from './screens/Login';
import { Recommender } from './screens/Recommender';
import { Users } from './screens/Users';
import type { Me, Meta } from './types';

const MetaCtx = createContext<Meta | null>(null);
export const useMeta = (): Meta => {
  const m = useContext(MetaCtx);
  if (!m) throw new Error('meta not loaded');
  return m;
};

const NAV = [
  { path: '/', label: 'Dashboard', Icon: Grid },
  { path: '/courses', label: 'Courses', Icon: Book },
  { path: '/recommender', label: 'Recommender tester', Icon: Flask },
  { path: '/demand', label: 'Demand', Icon: Chart },
  { path: '/users', label: 'Users & outcomes', Icon: People },
  { path: '/audit', label: 'Audit log', Icon: Shield },
];

export function App() {
  return (
    <ToastProvider>
      <Root />
    </ToastProvider>
  );
}

function Root() {
  const [me, setMe] = useState<Me | null>(null);
  const [status, setStatus] = useState<'checking' | 'out' | 'in' | 'error'>('checking');
  const [notice, setNotice] = useState<string | null>(null);
  const [checkError, setCheckError] = useState<Error | null>(null);

  const check = useCallback(() => {
    setStatus('checking');
    api.me().then(
      (m) => { setMe(m); setStatus('in'); },
      (e: Error) => {
        if (e instanceof ApiError && e.status === 401) setStatus('out');
        else { setCheckError(e); setStatus('error'); }
      },
    );
  }, []);

  useEffect(check, [check]);
  useEffect(() => {
    setSessionExpiredHandler(() => {
      setMe(null);
      setStatus((s) => {
        if (s === 'in') setNotice('Your session expired. Please sign in again.');
        return 'out';
      });
    });
    return () => setSessionExpiredHandler(null);
  }, []);

  if (status === 'checking') return <div className="boot"><Loading label="Checking your session…" /></div>;
  if (status === 'error' && checkError) return <div className="boot"><ErrorBox error={checkError} onRetry={check} /></div>;
  if (status === 'out' || !me) {
    return <Login notice={notice} onSignedIn={(m) => { setNotice(null); setMe(m); setStatus('in'); }} />;
  }
  return <Shell me={me} onSignedOut={() => { setMe(null); setStatus('out'); setNotice('You are signed out.'); }} />;
}

function Shell({ me, onSignedOut }: { me: Me; onSignedOut: () => void }) {
  const loc = useLoc();
  const toast = useToast();
  const meta = useAsync(() => api.meta(), []);
  const main = useRef<HTMLElement>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    main.current?.querySelector('h1')?.focus();
    const item = NAV.find((n) => n.path === loc.path);
    document.title = `${item ? item.label : 'Not found'} · CourseDigi Admin`;
  }, [loc.path]);

  const logout = async () => {
    setBusy(true);
    try {
      await api.logout();
    } catch {
      toast('Sign-out request failed; the session cookie was still cleared locally if possible.', 'error');
    }
    onSignedOut();
  };

  let page;
  switch (loc.path) {
    case '/': page = <Dashboard />; break;
    case '/courses': page = <Courses />; break;
    case '/recommender': page = <Recommender />; break;
    case '/demand': page = <Demand />; break;
    case '/users': page = <Users />; break;
    case '/audit': page = <Audit />; break;
    default: page = <><PageHead eyebrow="Error 404" title="Page not found" /><p><a href="#/">Go to the dashboard</a></p></>;
  }

  return (
    <div className="app">
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); main.current?.focus(); }}>Skip to content</a>
      <header className="side">
        <a className="brand" href="#/">
          <span className="brand__mark" aria-hidden="true"><Spark /></span>
          <span className="brand__name">CourseDigi</span> <span className="brand__tag">Admin</span>
        </a>
        <nav className="nav" aria-label="Admin sections">
          <ul>
            {NAV.map(({ path, label, Icon }) => (
              <li key={path}>
                <a href={`#${path}`} aria-current={loc.path === path ? 'page' : undefined}>
                  <span className="nav__icon"><Icon /></span>{label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="side__user">
          <span className="side__avatar" aria-hidden="true">{me.username.slice(0, 1).toUpperCase()}</span>
          <span className="side__who">Signed in as <strong>{me.username}</strong></span>
          <button type="button" className="pill pill--outline pill--sm side__out" onClick={logout} disabled={busy}>
            <LogOut className="pill__icon" />{busy ? 'Signing out…' : 'Sign out'}
          </button>
        </div>
      </header>
      <main className="content" id="main" ref={main} tabIndex={-1} style={{ outline: 'none' }}>
        <div className="content__inner">
          {meta.loading && !meta.data ? <Loading /> : meta.error ? <ErrorBox error={meta.error} onRetry={meta.reload} /> : meta.data && (
            <MetaCtx.Provider value={meta.data}>{page}</MetaCtx.Provider>
          )}
        </div>
        <p className="content__mark" aria-hidden="true">CourseDigi</p>
      </main>
    </div>
  );
}
