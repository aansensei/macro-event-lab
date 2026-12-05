import { PUBLIC_EDITION } from "../lib/edition";
import { useEffect, useRef } from "react";
import { PRIMARY } from "../lib/navigation";
import type { Page } from "../lib/url";
import { LearnMenu } from "./LearnMenu";
import { Logo } from "./Logo";
import { MobileMenu } from "./MobileMenu";
import { ThemeSwitch } from "./ThemeSwitch";

export function showsLearnMenu(isPublic: boolean = PUBLIC_EDITION): boolean {
  return !isPublic;
}

export function Header({ page, onNavigate }: { page: Page; onNavigate: (p: Page) => void }) {
  const headerRef = useRef<HTMLElement>(null);
  useEffect(() => {
    const header = headerRef.current;
    if (!header) return;
    const measure = () => document.documentElement.style.setProperty("--site-header-height", `${Math.ceil(header.getBoundingClientRect().height)}px`);
    measure();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    observer?.observe(header);
    window.addEventListener("resize", measure);
    return () => { observer?.disconnect(); window.removeEventListener("resize", measure); document.documentElement.style.removeProperty("--site-header-height"); };
  }, []);
  return (
    <header className="site-header" ref={headerRef}>
      <div className="header-inner">
        <a className="logo-slot" href="./" aria-label="Macro Event Lab home">
          <Logo />
        </a>
        <nav className="header-nav" aria-label="Primary navigation">
          {PRIMARY.map(([p, label]) => (
            <button
              key={p}
              type="button"
              className="nav-btn"
              aria-current={page === p ? "page" : undefined}
              onClick={() => onNavigate(p)}
            >
              {label}
            </button>
          ))}
          {showsLearnMenu() && <LearnMenu page={page} onNavigate={onNavigate} />}
        </nav>
        <ThemeSwitch />
        <MobileMenu page={page} onNavigate={onNavigate} />
      </div>
      <div id="page-reading-tools" className="header-reading-tools" />
    </header>
  );
}
