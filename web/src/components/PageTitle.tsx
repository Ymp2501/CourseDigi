// The screen's h1. On route change, focus moves here so screen-reader users hear where
// they are (skipped on the very first page load). Also keeps document.title in sync.
import { useEffect, useRef, type ReactNode } from 'react';

let isFirstPage = true;

export function PageTitle({ children, className }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (!isFirstPage) ref.current?.focus({ preventScroll: true });
    isFirstPage = false;
  }, []);

  useEffect(() => {
    const text = ref.current?.textContent?.trim();
    if (text) document.title = `${text} · CourseDigi`;
  });

  return (
    <h1 ref={ref} tabIndex={-1} className={className}>
      {children}
    </h1>
  );
}
