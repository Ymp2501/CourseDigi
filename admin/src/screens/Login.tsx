import { useEffect, useRef, useState, type FormEvent } from 'react';
import { api, API_BASE, ApiError } from '../api';
import type { Me } from '../types';

export function Login({ onSignedIn, notice }: { onSignedIn: (m: Me) => void; notice: string | null }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const userRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    document.title = 'Sign in · CourseDigi Admin';
    userRef.current?.focus();
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password) {
      setError('Enter your username and password.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const me = await api.login(username.trim(), password);
      setPassword('');
      onSignedIn(me);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === 'locked' || err.code === 'rate_limited') setError(err.message);
        else if (err.status === 401) setError('Invalid username or password.');
        else if (err.status === 0) setError(err.message);
        else if (err.code === 'csrf') setError('The request was blocked (missing admin header). Reload the page.');
        else setError(`Sign-in failed: ${err.message}`);
      } else setError('Sign-in failed. Check your connection.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="login">
      <div className="login__card">
        <span className="eyebrow"><span className="eyebrow__dot" aria-hidden="true" />CourseDigi Admin</span>
        <h1>Sign in</h1>
        {notice && !error && <p className="alert alert--info" role="status">{notice}</p>}
        {error && <p className="alert alert--error" role="alert" id="login-error">{error}</p>}
        <form onSubmit={submit} noValidate className="stack">
          <div className="field">
            <label className="field__label" htmlFor="u">Username</label>
            <input
              ref={userRef} id="u" className="input" autoComplete="username" autoCapitalize="none" spellCheck={false}
              value={username} onChange={(e) => setUsername(e.target.value)} aria-describedby={error ? 'login-error' : undefined}
              aria-invalid={error ? true : undefined}
            />
          </div>
          <div className="field">
            <label className="field__label" htmlFor="p">Password</label>
            <div className="pw">
              <input
                id="p" className="input" type={show ? 'text' : 'password'} autoComplete="current-password"
                value={password} onChange={(e) => setPassword(e.target.value)} aria-invalid={error ? true : undefined}
              />
              <button type="button" className="pill pill--outline" aria-pressed={show} aria-controls="p" onClick={() => setShow((s) => !s)}>
                {show ? 'Hide' : 'Show'}
              </button>
            </div>
          </div>
          <button type="submit" className="pill pill--dark pill--block" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        </form>
        <p className="muted" style={{ fontSize: '0.875rem', marginTop: '1rem' }}>
          API: <span className="mono">{API_BASE}</span>. After 5 wrong passwords the account is locked for 15 minutes.
        </p>
      </div>
    </main>
  );
}
