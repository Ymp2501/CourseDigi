// A daily study reminder without a server: a repeating event added to the phone's own calendar app, which then
// rings at the chosen time every day. (Real push notifications need a server that remembers each phone; the free
// API host restarts often and keeps no data, so that waits for accounts.)
const SITE = 'https://coursedigi.vercel.app/#/progress';

const pad = (n: number) => String(n).padStart(2, '0');
/** The next occurrence of hh:mm as a floating local time, e.g. 20261009T190000 (the calendar's own time zone). */
function nextAt(hhmm: string): { start: string; end: string } {
  const [h, m] = hhmm.split(':').map(Number);
  const d = new Date();
  d.setHours(h, m, 0, 0);
  if (d.getTime() < Date.now()) d.setDate(d.getDate() + 1);
  const fmt = (x: Date) => `${x.getFullYear()}${pad(x.getMonth() + 1)}${pad(x.getDate())}T${pad(x.getHours())}${pad(x.getMinutes())}00`;
  return { start: fmt(d), end: fmt(new Date(d.getTime() + 20 * 60000)) };
}

const icsText = (s: string) => s.replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\n/g, '\\n');

/** Downloads an .ics file: opening it adds a daily, repeating study event with a reminder at its start. */
export function downloadIcs(hhmm: string, title: string, body: string): void {
  const { start, end } = nextAt(hhmm);
  const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
  const ics = [
    'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//CourseDigi//Study reminder//EN', 'CALSCALE:GREGORIAN', 'BEGIN:VEVENT',
    `UID:study-${stamp}@coursedigi`, `DTSTAMP:${stamp}`, `DTSTART:${start}`, `DTEND:${end}`, 'RRULE:FREQ=DAILY',
    `SUMMARY:${icsText(title)}`, `DESCRIPTION:${icsText(`${body}\n${SITE}`)}`, `URL:${SITE}`,
    'BEGIN:VALARM', 'TRIGGER:PT0M', 'ACTION:DISPLAY', `DESCRIPTION:${icsText(title)}`, 'END:VALARM',
    'END:VEVENT', 'END:VCALENDAR',
  ].join('\r\n');
  const url = URL.createObjectURL(new Blob([ics], { type: 'text/calendar;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'coursedigi-study-reminder.ics';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** The same event as a Google Calendar "add event" link (opens in the browser or the Calendar app). */
export function googleCalendarUrl(hhmm: string, title: string, body: string): string {
  const { start, end } = nextAt(hhmm);
  const q = new URLSearchParams({ action: 'TEMPLATE', text: title, details: `${body}\n${SITE}`, dates: `${start}/${end}`, recur: 'RRULE:FREQ=DAILY' });
  return `https://calendar.google.com/calendar/render?${q.toString()}`;
}
