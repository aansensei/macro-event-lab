// @vitest-environment happy-dom
import { act, createElement, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { useScrollReveal } from "./useScrollReveal";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
let host: HTMLDivElement;
let root: Root;
let reduced: boolean;
let media: EventTarget & { readonly matches: boolean };
let disconnected: number;

function Probe() {
  const ref = useRef<HTMLDivElement>(null);
  useScrollReveal(ref);
  return createElement("div", { ref }, createElement("section", { className: "about-section" }, "Content"));
}

beforeEach(() => {
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  reduced = false;
  disconnected = 0;
  media = Object.assign(new EventTarget(), { get matches() { return reduced; } });
  Object.defineProperty(media, "matches", { get: () => reduced });
  vi.stubGlobal("matchMedia", () => media);
  vi.stubGlobal("IntersectionObserver", class {
    observe() {}
    unobserve() {}
    disconnect() { disconnected += 1; }
  });
});

afterEach(async () => {
  await act(async () => root.unmount());
  host.remove();
  vi.unstubAllGlobals();
});

it("leaves every block visible when reduced motion is already enabled", async () => {
  reduced = true;
  await act(async () => root.render(createElement(Probe)));
  expect(host.querySelectorAll("[data-reveal]")).toHaveLength(0);
});

it("reveals pending blocks immediately when reduced motion changes and removes the subscription on unmount", async () => {
  const remove = vi.spyOn(media, "removeEventListener");
  await act(async () => root.render(createElement(Probe)));
  const section = host.querySelector<HTMLElement>("section")!;
  expect(section.dataset.reveal).toBe("pending");
  reduced = true;
  await act(async () => media.dispatchEvent(new Event("change")));
  expect(section.hasAttribute("data-reveal")).toBe(false);
  expect(disconnected).toBe(1);
  reduced = false;
  await act(async () => media.dispatchEvent(new Event("change")));
  expect(section.dataset.reveal).toBe("pending");
  await act(async () => root.render(null));
  expect(section.hasAttribute("data-reveal")).toBe(false);
  expect(remove).toHaveBeenCalledWith("change", expect.any(Function));
});
