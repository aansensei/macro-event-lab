import { useEffect, useRef, type ReactNode } from "react";

import type { useNavigation } from "../hooks/useNavigation";
import { useScrollReveal } from "../hooks/useScrollReveal";
import { inEdition } from "../lib/edition";
import { LEARN, PRIMARY } from "../lib/navigation";
import { BackToTop } from "./BackToTop";
import { Footer } from "./Footer";
import { Header } from "./Header";

export type AppNavigation = ReturnType<typeof useNavigation>;

export function AppShell({ route, navigate, navigationKey, children, eventTitle, noteTitle, dataThrough = null }:
  AppNavigation & { children: ReactNode; eventTitle?: string; noteTitle?: string; dataThrough?: string | null }) {
  const mainRef = useRef<HTMLElement>(null);
  const label = !inEdition(route.page) ? "Not published yet"
    : route.page === "notes" ? "Economist's notes"
    : [...PRIMARY, ...LEARN].find(([page]) => page === route.page)?.[1] ?? (route.page === "journal" ? "Build journal" : "Overview");
  const title = route.page === "events" ? eventTitle ?? label
    : route.page === "notes" ? noteTitle ?? label
    : route.page === "reactions" ? "Do surprises move interest rates?"
    : label;

  useScrollReveal(mainRef);
  useEffect(() => { document.title = `${title} | Macro Event Lab`; }, [title]);
  useEffect(() => {
    if (navigationKey > 0) mainRef.current?.focus({ preventScroll: true });
  }, [navigationKey]);
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (!id) return;
    const scrollToHash = () => {
      const target = document.getElementById(id);
      if (!target) return false;
      target.scrollIntoView({ block: "start", behavior: "auto" });
      return true;
    };
    if (scrollToHash()) return;
    const element = mainRef.current;
    if (!element) return;
    const observer = new MutationObserver(() => {
      if (scrollToHash()) observer.disconnect();
    });
    observer.observe(element, { childList: true, subtree: true });
    return () => observer.disconnect();
  }, [route.page, route.note]);

  return <>
    <a className="skip-link" href="#app-main" onClick={() => mainRef.current?.focus()}>Skip to content</a>
    <Header page={route.page} onNavigate={navigate} />
    <main className="main-container" id="app-main" ref={mainRef} tabIndex={-1} aria-label={`${label} content`}>
      {children}
    </main>
    <Footer dataThrough={dataThrough} onNavigate={navigate} />
    <BackToTop />
  </>;
}
