import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { I18nProvider, initialLang, loadLang } from './i18n';
import { SessionProvider } from './store/session';
import { AccountProvider } from './store/account';
import { FlashProvider } from './store/flash';
import { isMockApi } from './api';
import { applyDebugFlags } from './api/mock/debug';
import { startPointerGlow } from './lib/pointerGlow';
import { watchPreloadErrors } from './lib/lazyRetry';
import './styles/global.css';

if (isMockApi) applyDebugFlags();
startPointerGlow();
watchPreloadErrors();

async function start() {
  let lang = initialLang();
  try {
    await loadLang(lang);
  } catch {
    lang = 'en'; // Hindi chunk failed (offline) — English is bundled, so fall back to it
  }
  document.documentElement.lang = lang;
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <I18nProvider initial={lang}>
        <FlashProvider>
          <SessionProvider>
            <AccountProvider>
              <App />
            </AccountProvider>
          </SessionProvider>
        </FlashProvider>
      </I18nProvider>
    </StrictMode>,
  );
}
start();
