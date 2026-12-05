// @vitest-environment happy-dom
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { REVEAL_SELECTOR, armReveal, revealDelay } from "./scrollReveal";

type Callback = (entries: { target: Element; isIntersecting: boolean }[]) => void;

let callback: Callback = () => {};
let observed: Element[] = [];
let disconnected = false;

class FakeObserver {
  constructor(cb: Callback) {
    callback = cb;
    observed = [];
    disconnected = false;
  }
  observe(target: Element) { observed.push(target); }
  unobserve(target: Element) { observed = observed.filter((item) => item !== target); }
  disconnect() { disconnected = true; }
}

const Observer = FakeObserver as unknown as typeof IntersectionObserver;

function page() {
  const root = document.createElement("main");
  root.innerHTML = `<section class="about-section" id="a"></section><section class="arena-section" id="b"></section><div class="other" id="c"></div>`;
  document.body.append(root);
  return root;
}

function block(root: HTMLElement, id: string): HTMLElement {
  const found = root.querySelector<HTMLElement>(id);
  if (!found) throw new Error(`missing ${id}`);
  return found;
}

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); document.body.innerHTML = ""; });

it("delays blocks that appear together by 70 ms each and at most 280 ms", () => {
  expect([0, 1, 2, 3, 4, 5, 9].map(revealDelay)).toEqual([0, 70, 140, 210, 280, 280, 280]);
  expect(revealDelay(-3)).toBe(0);
});

it("marks only the matching blocks as waiting and observes them", () => {
  const root = page();
  armReveal(root, Observer);
  expect(root.querySelector("#a")?.getAttribute("data-reveal")).toBe("pending");
  expect(root.querySelector("#b")?.getAttribute("data-reveal")).toBe("pending");
  expect(root.querySelector("#c")?.hasAttribute("data-reveal")).toBe(false);
  expect(observed).toHaveLength(2);
});

it("never hides an article hero behind the scroll reveal observer", () => {
  const root = page();
  const hero = document.createElement("figure");
  hero.className = "note-art note-hero";
  root.append(hero);
  const stop = armReveal(root, Observer);
  expect(hero.hasAttribute("data-reveal")).toBe(false);
  expect(observed).not.toContain(hero);
  stop();
});

it("shows a block when it enters the screen and clears the mark a second later", () => {
  const root = page();
  armReveal(root, Observer);
  const first = block(root, "#a");
  const second = block(root, "#b");
  callback([{ target: first, isIntersecting: true }, { target: second, isIntersecting: true }]);
  expect(first.dataset.reveal).toBe("in");
  expect(first.style.getPropertyValue("--reveal-delay")).toBe("0ms");
  expect(second.style.getPropertyValue("--reveal-delay")).toBe("70ms");
  expect(observed).toHaveLength(0);
  vi.advanceTimersByTime(1000);
  expect(first.hasAttribute("data-reveal")).toBe(false);
  expect(first.style.getPropertyValue("--reveal-delay")).toBe("");
});

it("keeps a block waiting while it is off screen", () => {
  const root = page();
  armReveal(root, Observer);
  const first = block(root, "#a");
  callback([{ target: first, isIntersecting: false }]);
  expect(first.dataset.reveal).toBe("pending");
});

it("hides nothing without an IntersectionObserver", () => {
  const root = page();
  armReveal(root, undefined);
  expect(root.querySelectorAll("[data-reveal]")).toHaveLength(0);
});

it("picks up blocks that are added later and does not mark a revealed block again", async () => {
  const root = page();
  armReveal(root, Observer);
  const first = block(root, "#a");
  callback([{ target: first, isIntersecting: true }]);
  vi.advanceTimersByTime(1000);
  const late = document.createElement("section");
  late.className = "status-section";
  root.append(late);
  await vi.advanceTimersByTimeAsync(0);
  await Promise.resolve();
  expect(late.dataset.reveal).toBe("pending");
  expect(first.hasAttribute("data-reveal")).toBe(false);
});

it("stops observing when it is switched off", () => {
  const root = page();
  const stop = armReveal(root, Observer);
  stop();
  expect(disconnected).toBe(true);
});

it("leaves every block visible when stopped and ignores a queued observer callback", () => {
  const root = page();
  const stop = armReveal(root, Observer);
  const first = block(root, "#a");
  const second = block(root, "#b");
  callback([{ target: first, isIntersecting: true }]);
  expect(first.style.getPropertyValue("--reveal-delay")).toBe("0ms");
  stop();
  expect(root.querySelectorAll("[data-reveal]")).toHaveLength(0);
  expect(first.style.getPropertyValue("--reveal-delay")).toBe("");
  callback([{ target: second, isIntersecting: true }]);
  expect(second.hasAttribute("data-reveal")).toBe(false);
});

it("lists the blocks to reveal without any dash", () => {
  expect(REVEAL_SELECTOR).toContain(".about-section");
  expect(REVEAL_SELECTOR).not.toContain(".built-card");
  expect(REVEAL_SELECTOR).not.toMatch(new RegExp(`[${String.fromCharCode(0x2013)}${String.fromCharCode(0x2014)}]`));
});

it("reveals blocks scrolled past above the screen on hash jump or scroll", () => {
  const root = page();
  const first = block(root, "#a");
  const second = block(root, "#b");
  first.getBoundingClientRect = () => ({ top: -300, bottom: -50, left: 0, right: 100, width: 100, height: 250, x: 0, y: -300, toJSON() {} });
  second.getBoundingClientRect = () => ({ top: 1200, bottom: 1500, left: 0, right: 100, width: 100, height: 300, x: 0, y: 1200, toJSON() {} });
  const stop = armReveal(root, Observer);
  expect(first.hasAttribute("data-reveal")).toBe(false);
  expect(second.dataset.reveal).toBe("pending");
  expect(observed).toEqual([second]);
  second.getBoundingClientRect = () => ({ top: -400, bottom: -100, left: 0, right: 100, width: 100, height: 300, x: 0, y: -400, toJSON() {} });
  window.dispatchEvent(new Event("hashchange"));
  expect(second.hasAttribute("data-reveal")).toBe(false);
  expect(observed).toHaveLength(0);
  stop();
});

it("reveals all pending blocks before printing", () => {
  const root = page();
  const stop = armReveal(root, Observer);
  const first = block(root, "#a");
  expect(first.dataset.reveal).toBe("pending");
  window.dispatchEvent(new Event("beforeprint"));
  expect(first.hasAttribute("data-reveal")).toBe(false);
  expect(observed).toHaveLength(0);
  stop();
});
