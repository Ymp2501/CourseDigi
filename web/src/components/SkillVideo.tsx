// One free YouTube video per skill (shared/videos/skill_videos.yaml → src/data/skill-videos.json).
// Extra help only: a video is never a course, gives no certificate and never counts in a plan.
import { useState } from 'react';
import { useI18n } from '../i18n';
import type { Bilingual, SkillRef } from '../api';
import data from '../data/skill-videos.json';

export interface SkillVideoData {
  skillName: Bilingual;
  youtubeId: string;
  title: string;
  channel: string;
  language: string;
  minutes: number;
  views: number;
}

const VIDEOS = data.videos as Record<string, SkillVideoData>;
/** fieldId → skill ids its jobs need, most-needed first (only skills with a video). */
const FIELD_SKILLS = data.fields as Record<string, string[]>;

/** The built-in mock data (src/api/mock) still uses a few older, broader skill ids; point them at the
 *  matching shared skill so the mock site shows the same videos as the real back end. */
const MOCK_ALIASES: Record<string, string> = {
  digital_payments_safety: 'digital_payments',
  excel: 'excel_basic',
  typing: 'typing_english',
  tally: 'tally_prime',
  tally_gst: 'tally_prime',
  wiring: 'electrical_wiring',
  solar: 'solar_installation',
  ms_office: 'ms_word',
  testing_basics: 'manual_testing',
};

export function videoForSkill(skillId: string): SkillVideoData | undefined {
  return VIDEOS[skillId] ?? VIDEOS[MOCK_ALIASES[skillId] ?? ''];
}

export const youtubeUrl = (v: SkillVideoData) => `https://www.youtube.com/watch?v=${encodeURIComponent(v.youtubeId)}`;

/** "15 lakh+ views" / "1.5 crore+ views" / "45,000+ views" (Indian units, rounded down). */
function useViewsText() {
  const { t, num } = useI18n();
  return (views: number) => {
    if (views >= 1e7) return t('videos.viewsCrore', { n: num(Math.floor(views / 1e6) / 10) });
    if (views >= 1e5) return t('videos.viewsLakh', { n: num(Math.floor(views / 1e5)) });
    if (views >= 1e3) return t('videos.views', { n: num(Math.floor(views / 1e3) * 1e3) });
    return t('videos.views', { n: num(views) });
  };
}

/** "14 min" / "about 4 hours" (long courses read better in hours). */
function useLengthText() {
  const { t, num } = useI18n();
  return (minutes: number) => (minutes >= 90 ? t('videos.hours', { n: num(Math.round(minutes / 60)) }) : t('videos.minutes', { n: num(minutes) }));
}

function WatchLink({ video, className }: { video: SkillVideoData; className?: string }) {
  const { t } = useI18n();
  return (
    <a className={`text-link${className ? ` ${className}` : ''}`} href={youtubeUrl(video)} target="_blank" rel="noopener noreferrer">
      {t('videos.watch')}
      <span className="visually-hidden"> {t('videos.watchSr', { channel: video.channel })} {t('common.newTab')}</span>
      <span aria-hidden="true" className="ext">↗</span>
    </a>
  );
}

/** The "free video" box on a skill's page. Renders nothing if the skill has no video. */
export function SkillVideo({ skillId }: { skillId: string }) {
  const { t } = useI18n();
  const viewsText = useViewsText();
  const lengthText = useLengthText();
  const v = videoForSkill(skillId);
  if (!v) return null;
  return (
    <section className="vbox" aria-labelledby={`video-${skillId}`}>
      <h3 className="h4" id={`video-${skillId}`}>{t('videos.title')}</h3>
      <p className="muted">{t('videos.help')}</p>
      <article className="vcard">
        <ul className="chips vcard__chips">
          <li className="chip chip--free">{t('videos.free')}</li>
          <li className="chip">{t('videos.noCert')}</li>
        </ul>
        <p className="vcard__title">{v.title}</p>
        <p className="vcard__meta">{v.channel} · {lengthText(v.minutes)} · {viewsText(v.views)}</p>
        <WatchLink video={v} />
      </article>
    </section>
  );
}

/** Free videos for several skills (the skills a job plan still needs). Renders nothing if none have one. */
export function SkillVideoList({ skills }: { skills: SkillRef[] }) {
  const { t, pick } = useI18n();
  const viewsText = useViewsText();
  const lengthText = useLengthText();
  const items = skills.map((s) => ({ s, v: videoForSkill(s.id) })).filter((x): x is { s: SkillRef; v: SkillVideoData } => !!x.v);
  if (!items.length) return null;
  return (
    <details className="more more--block">
      <summary>{t('videos.listTitle')}</summary>
      <p className="muted">{t('videos.listHelp')}</p>
      <ul className="vlist">
        {items.map(({ s, v }) => (
          <li key={s.id} className="vlist__item">
            <strong>{pick(s.name)}</strong>
            <span className="vlist__title">{v.title}</span>
            <span className="vcard__meta">{v.channel} · {lengthText(v.minutes)} · {viewsText(v.views)}</span>
            <WatchLink video={v} />
          </li>
        ))}
      </ul>
    </details>
  );
}

const FIELD_FIRST = 5;

/** The "add-on" panel beside a field's course list: one free video per skill the field's jobs need.
 *  Kept apart from the courses on purpose — videos are extra information, not courses. */
export function FieldVideos({ fieldId, folded = false }: { fieldId: string; folded?: boolean }) {
  const { t, pick, num } = useI18n();
  const viewsText = useViewsText();
  const lengthText = useLengthText();
  const [all, setAll] = useState(false);
  const ids = FIELD_SKILLS[fieldId] ?? [];
  const items = ids.map((id) => ({ id, v: VIDEOS[id] })).filter((x): x is { id: string; v: SkillVideoData } => !!x.v);
  if (!items.length) return null;
  const shown = all ? items : items.slice(0, FIELD_FIRST);
  const content = (
    <>
      <p className="muted addon__help">{t('videos.addonHelp')}</p>
      <ul className="vlist">
        {shown.map(({ id, v }) => (
          <li key={id} className="vlist__item">
            <strong>{pick(v.skillName)}</strong>
            <span className="vlist__title">{v.title}</span>
            <span className="vcard__meta">{v.channel} · {lengthText(v.minutes)} · {viewsText(v.views)}</span>
            <WatchLink video={v} />
          </li>
        ))}
      </ul>
      {items.length > FIELD_FIRST && (
        <button type="button" className="text-link addon__more" aria-expanded={all} onClick={() => setAll((x) => !x)}>
          {all ? t('videos.addonFewer') : t('videos.addonMore', { n: num(items.length - FIELD_FIRST) })}
        </button>
      )}
    </>
  );
  // Phones: a closed bar above the course list, so the courses stay first. Wide screens: a column beside them.
  if (folded)
    return (
      <details className="more more--block addon addon--folded">
        <summary>
          <span className="addon__sum">
            <span className="addon__eyebrow">{t('videos.addonEyebrow')}</span>
            <span>{t('videos.addonTitle')} ({num(items.length)})</span>
          </span>
        </summary>
        {content}
      </details>
    );
  return (
    <section className="addon" aria-labelledby="addon-title">
      <p className="addon__eyebrow">{t('videos.addonEyebrow')}</p>
      <h2 className="h4 addon__title" id="addon-title">{t('videos.addonTitle')}</h2>
      {content}
    </section>
  );
}
