// "Keep going" pieces for the progress page: the study streak (with freezes), how job-ready the learner is,
// badges, a calendar-based daily reminder, and the celebration that pops up for milestones.
// The rules live in lib/streak.ts; everything is saved on this device only (api/local-store.ts).
import { useEffect, useRef, useState } from 'react';
import { useI18n } from '../i18n';
import { reducedMotion } from '../lib/useReveal';
import { BADGES, MAX_FREEZES, type StreakInfo } from '../lib/streak';
import { downloadIcs, googleCalendarUrl } from '../lib/reminder';
import type { BadgeId, StudyLog } from '../api';
import { Pill } from './PillButton';

export const BADGE_ICON: Record<BadgeId, string> = {
  first_start: '🚀', first_finish: '🎓', streak_3: '🔥', streak_7: '⚡', streak_30: '🏆', halfway: '🧭', plan_done: '🎯', certificate: '📜',
};

export function StreakCard({ info, busy, onStudied }: { info: StreakInfo; busy: boolean; onStudied(): void }) {
  const { t, lang, num } = useI18n();
  const wd = new Intl.DateTimeFormat(lang === 'hi' ? 'hi-IN' : 'en-IN', { weekday: 'narrow' });
  const dayName = new Intl.DateTimeFormat(lang === 'hi' ? 'hi-IN' : 'en-IN', { weekday: 'long' });
  const asDate = (k: string) => {
    const [y, m, d] = k.split('-').map(Number);
    return new Date(y, m - 1, d);
  };
  const status =
    info.status === 'saved' ? t(info.willUse === 1 ? 'gamify.status.savedOne' : 'gamify.status.savedMany', { n: info.willUse }) : t(`gamify.status.${info.status}`);
  const done = info.status === 'done';
  const goal = nextGoal(info.current);
  const ringPct = Math.round(((info.current - goal.prev) / (goal.next - goal.prev)) * 100);
  return (
    <section className={`streak card${done ? ' is-done' : ''}`} aria-labelledby="streak-title">
      <div className="streak__top">
        <span className="streak__ring" aria-hidden="true">
          <svg viewBox="0 0 64 64">
            <circle cx="32" cy="32" r="28" className="streak__ringbg" />
            <circle cx="32" cy="32" r="28" className="streak__ringfg" pathLength={100} strokeDasharray={`${ringPct} 100`} />
          </svg>
          <span className={`streak__flame${info.current ? ' is-lit' : ''}`}>🔥</span>
        </span>
        <div>
          <h2 id="streak-title" className="streak__title">{t('gamify.streakTitle')}</h2>
          <p className="streak__count">
            <b>{num(info.current)}</b> {t(info.current === 1 ? 'gamify.dayOne' : 'gamify.dayMany')}
          </p>
        </div>
      </div>
      <p className="streak__status">{status}</p>
      <p className="streak__goal">🎯 {t('gamify.nextGoal', { m: goal.next, n: goal.next - info.current })}</p>
      <ol className="streak__week" aria-label={t('gamify.weekLabel')}>
        {info.week.map((d) => (
          <li key={d.key} className={`streak__day is-${d.state}`}>
            <span className="streak__dot" aria-hidden="true">{d.state === 'studied' ? '✓' : d.state === 'frozen' ? '❄' : ''}</span>
            <span className="streak__wd" aria-hidden="true">{wd.format(asDate(d.key))}</span>
            <span className="visually-hidden">{`${dayName.format(asDate(d.key))}: ${t(`gamify.day.${d.state}`)}`}</span>
          </li>
        ))}
      </ol>
      <Pill onClick={onStudied} disabled={done || busy} block arrow={!done}>{t(done ? 'gamify.studiedDone' : 'gamify.studied')}</Pill>
      <div className="streak__meta">
        <span title={t('gamify.freezesHelp')}>
          <span className="streak__ice" aria-hidden="true">
            {Array.from({ length: MAX_FREEZES }, (_, i) => <span key={i} className={i < info.freezes ? 'is-on' : ''}>❄</span>)}
          </span>
          {t('gamify.freezes', { n: info.freezes, max: MAX_FREEZES })}
        </span>
        <span>{t('gamify.best', { n: num(info.best) })}</span>
      </div>
      <p className="muted streak__help">{t('gamify.freezesHelp')}</p>
    </section>
  );
}

export function ReadyMeters({ rows }: { rows: { id: string; job: string; pct: number }[] }) {
  const { t } = useI18n();
  if (!rows.length) return null;
  return (
    <section className="ready card" aria-labelledby="ready-title">
      <h2 id="ready-title" className="h3">{t('gamify.readyTitle')}</h2>
      <ul className="plain-list ready__list">
        {rows.map((r) => (
          <li key={r.id}>
            <p className="ready__label"><b>{r.pct}%</b> {t('gamify.readyFor', { job: r.job })}</p>
            <div className="ready__trail" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={r.pct} aria-label={r.job}>
              <ReadyTrail pct={r.pct} />
            </div>
          </li>
        ))}
      </ul>
      <p className="muted">{t('gamify.readyHelp')}</p>
    </section>
  );
}

export function BadgeGrid({ log }: { log: StudyLog | undefined }) {
  const { t, date } = useI18n();
  const earned = new Map((log?.badges ?? []).map((b) => [b.id, b.at]));
  return (
    <section className="badges" aria-labelledby="badges-title">
      <div className="badges__head">
        <h2 id="badges-title" className="h3">{t('gamify.badgesTitle')}</h2>
        <span className="muted">{t('gamify.badgesCount', { n: earned.size, total: BADGES.length })}</span>
      </div>
      <ul className="plain-list badges__grid">
        {BADGES.map((id) => {
          const at = earned.get(id);
          return (
            <li key={id} className={`badge${at ? ' is-earned' : ''}`}>
              <span className="badge__icon" aria-hidden="true">{BADGE_ICON[id]}</span>
              <span className="badge__name">{t(`gamify.badge.${id}.name`)}</span>
              <span className="badge__how">{at ? t('gamify.earnedOn', { date: date(at) }) : t(`gamify.badge.${id}.how`)}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export function ReminderCard() {
  const { t } = useI18n();
  const [time, setTime] = useState('19:00');
  const title = t('gamify.remindEvent'), body = t('gamify.remindEventBody');
  return (
    <section className="card card--soft stack remind" aria-labelledby="remind-title">
      <h2 id="remind-title" className="h3">⏰ {t('gamify.remindTitle')}</h2>
      <p>{t('gamify.remindBody')}</p>
      <div className="field">
        <label htmlFor="remind-time" className="field__label">{t('gamify.remindTime')}</label>
        <input id="remind-time" className="input remind__time" type="time" value={time} onChange={(e) => setTime(e.target.value || '19:00')} />
      </div>
      <div className="actions">
        <Pill onClick={() => downloadIcs(time, title, body)}>{t('gamify.remindIcs')}</Pill>
        <a className="pill pill--light" href={googleCalendarUrl(time, title, body)} target="_blank" rel="noopener noreferrer">
          <span className="pill__label">{t('gamify.remindGoogle')}</span>
        </a>
      </div>
      <p className="muted">{t('gamify.remindNote')}</p>
    </section>
  );
}

export type Celebration = { icon: string; title: string; body: string };

/** A pop-up with confetti for a milestone. Closes on the button, Escape, or by itself after a few seconds. */
export function CelebrationPop({ c, onClose }: { c: Celebration; onClose(): void }) {
  const { t } = useI18n();
  const btn = useRef<HTMLButtonElement>(null);
  const motion = !reducedMotion();
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    btn.current?.focus();
    const key = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', key);
    const timer = window.setTimeout(onClose, 7000);
    return () => {
      window.removeEventListener('keydown', key);
      window.clearTimeout(timer);
      before?.focus?.();
    };
  }, [c, onClose]);
  return (
    <div className="celebrate" role="dialog" aria-modal="true" aria-labelledby="celebrate-title" onClick={onClose}>
      {motion && (
        <div className="celebrate__confetti" aria-hidden="true">
          {Array.from({ length: 36 }, (_, i) => <i key={i} style={{ ['--i' as string]: i, ['--d' as string]: `${18 + ((i * 37) % 23)}vh`, ['--c' as string]: ['#ffb020', '#2f6bff', '#22d3ee', '#ef6f8b', '#16a34a', '#a855f7'][i % 6] }} />)}
        </div>
      )}
      <div className="celebrate__card" onClick={(e) => e.stopPropagation()}>
        <span className="celebrate__icon" aria-hidden="true">{c.icon}</span>
        <h2 id="celebrate-title" className="celebrate__title">{c.title}</h2>
        <p>{c.body}</p>
        <button ref={btn} type="button" className="pill pill--dark" onClick={onClose}>
          <span className="pill__label">{t('gamify.nice')}</span>
        </button>
      </div>
    </div>
  );
}

/** Progress page hero art: a mountain trail with a climber heading for the flag (decorative). */
export function ClimbArt() {
  return (
    <svg className="climb-art" viewBox="0 0 200 160" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="ca-front" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#5b8cff" /><stop offset="1" stopColor="#2f4fd6" /></linearGradient>
        <linearGradient id="ca-back" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#bcd0ff" /><stop offset="1" stopColor="#8fb0ff" /></linearGradient>
        <radialGradient id="ca-sun"><stop offset="0" stopColor="#fff3c4" /><stop offset="0.55" stopColor="#ffc24d" /><stop offset="1" stopColor="#ffb020" stopOpacity="0" /></radialGradient>
      </defs>
      <circle className="climb-art__sun" cx="160" cy="34" r="30" fill="url(#ca-sun)" />
      <path d="M0 150 L58 62 L92 108 L128 70 L200 150 Z" fill="url(#ca-back)" />
      <path d="M0 150 L42 116 L70 128 L112 40 L200 150 Z" fill="url(#ca-front)" />
      <path d="M112 40 L100 66 L108 62 L113 70 L120 60 L126 64 Z" fill="#ffffff" opacity="0.9" />
      <path className="climb-art__trail" d="M20 150 C 60 140, 52 120, 82 112 S 96 80, 112 44" fill="none" stroke="#ffffff" strokeWidth="2.5" strokeDasharray="4 5" strokeLinecap="round" opacity="0.85" />
      <g className="climb-art__flag">
        <line x1="112" y1="44" x2="112" y2="18" stroke="#ffffff" strokeWidth="2" />
        <path d="M112 18 L134 24 L112 31 Z" fill="#ffb020" />
      </g>
      <circle className="climb-art__me" r="5" fill="#ffb020" stroke="#ffffff" strokeWidth="2" />
      {[[30, 30], [62, 18], [186, 82], [14, 74]].map(([x, y], i) => (
        <path key={i} className="climb-art__spark" style={{ animationDelay: `${i * 0.6}s` }} d={`M${x} ${y - 5} L${x + 1.5} ${y - 1.5} L${x + 5} ${y} L${x + 1.5} ${y + 1.5} L${x} ${y + 5} L${x - 1.5} ${y + 1.5} L${x - 5} ${y} L${x - 1.5} ${y - 1.5} Z`} fill="#ffffff" />
      ))}
    </svg>
  );
}

/** The next streak goal after `current` (3, 7, 30, then every 30). */
export function nextGoal(current: number): { prev: number; next: number } {
  const goals = [3, 7, 30];
  const next = goals.find((g) => g > current) ?? (Math.floor(current / 30) + 1) * 30;
  const prev = [0, ...goals].filter((g) => g < next && g <= current).pop() ?? 0;
  return { prev: next > 30 ? next - 30 : prev, next };
}

/** A point on the readiness trail's curve (cubic Bézier) at t ∈ [0, 1]. */
const TRAIL = [[8, 52], [70, 56], [120, 6], [192, 8]] as const;
function trailPoint(t: number) {
  const u = 1 - t, [a, b, c, d] = TRAIL;
  const f = (i: 0 | 1) => u * u * u * a[i] + 3 * u * u * t * b[i] + 3 * u * t * t * c[i] + t * t * t * d[i];
  return [f(0), f(1)];
}
export function ReadyTrail({ pct }: { pct: number }) {
  const [x, y] = trailPoint(Math.min(1, Math.max(0, pct / 100)));
  const d = `M${TRAIL[0].join(' ')} C ${TRAIL[1].join(' ')}, ${TRAIL[2].join(' ')}, ${TRAIL[3].join(' ')}`;
  return (
    <svg className="trail" viewBox="0 0 200 62" aria-hidden="true" focusable="false">
      <defs><linearGradient id="tr-g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#2f6bff" /><stop offset="0.6" stopColor="#22d3ee" /><stop offset="1" stopColor="#16a34a" /></linearGradient></defs>
      <path d={d} fill="none" stroke="#dfe6f3" strokeWidth="7" strokeLinecap="round" />
      <path className="trail__done" d={d} fill="none" stroke="url(#tr-g)" strokeWidth="7" strokeLinecap="round" pathLength={100} strokeDasharray={`${pct} 100`} />
      <line x1="192" y1="8" x2="192" y2="-12" stroke="#475569" strokeWidth="1.6" />
      <path d="M192 -12 L206 -7 L192 -2 Z" fill={pct >= 100 ? '#16a34a' : '#ffb020'} />
      <circle cx={x} cy={y} r="7.5" fill="#ffffff" stroke="#2f6bff" strokeWidth="3" />
      <circle cx={x} cy={y} r="2.6" fill="#2f6bff" />
    </svg>
  );
}
