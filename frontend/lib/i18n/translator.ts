/** Shows the app in Urdu by swapping on-screen English text for its Urdu
 * version (lib/i18n/ur.ts) — text nodes, placeholders, titles, and the
 * browser's alert/confirm boxes. It only touches text, never page structure,
 * so React keeps working; switching back to English restores the originals.
 * Anything inside [data-no-translate] (names, codes, numbers typed by users)
 * is left alone. */
import { UR, UR_PATTERNS } from "./ur";

const ATTRS = ["placeholder", "title", "aria-label"] as const;
const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "TEXTAREA", "CODE", "NOSCRIPT"]);

const originals = new WeakMap<Text, string>();
const attrOriginals = new WeakMap<Element, Record<string, string>>();
let observer: MutationObserver | null = null;
let origAlert: typeof window.alert | null = null;
let origConfirm: typeof window.confirm | null = null;
let origPrompt: typeof window.prompt | null = null;

export function translate(text: string): string | null {
  const key = text.replace(/\s+/g, " ").trim();
  if (!key || !/[A-Za-z]/.test(key)) return null;
  const hit = UR[key];
  if (hit) return hit;
  for (const [re, out] of UR_PATTERNS) {
    const m = key.match(re);
    if (m) return out.replace(/\$(\d)/g, (_, i) => UR[m[Number(i)]] ?? m[Number(i)]);
  }
  return null;
}

function skipped(el: Element | null, forAttr = false): boolean {
  for (let e = el; e; e = e.parentElement) {
    if (forAttr && e === el && e.tagName === "TEXTAREA") continue;  // its placeholder is UI text
    if (SKIP_TAGS.has(e.tagName) || e.hasAttribute("data-no-translate")) return true;
  }
  return false;
}

function doText(node: Text) {
  const current = node.nodeValue ?? "";
  const known = originals.get(node);
  // React may have replaced our Urdu with new English — re-translate that.
  if (known !== undefined && UR_VALUES.has(current.trim())) return;
  if (skipped(node.parentElement)) return;
  const ur = translate(current);
  if (ur === null) return;
  originals.set(node, current);
  const lead = current.match(/^\s*/)?.[0] ?? "";
  const trail = current.match(/\s*$/)?.[0] ?? "";
  node.nodeValue = lead + ur + trail;
}

function doAttrs(el: Element) {
  if (skipped(el, true)) return;
  for (const a of ATTRS) {
    const v = el.getAttribute(a);
    if (!v || UR_VALUES.has(v)) continue;
    const ur = translate(v);
    if (ur === null) continue;
    const saved = attrOriginals.get(el) ?? {};
    saved[a] = v;
    attrOriginals.set(el, saved);
    el.setAttribute(a, ur);
  }
}

function walk(root: Node) {
  if (root.nodeType === Node.TEXT_NODE) return doText(root as Text);
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  doAttrs(root as Element);
  const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    if (n.nodeType === Node.TEXT_NODE) doText(n as Text);
    else doAttrs(n as Element);
  }
}

const UR_VALUES = new Set(Object.values(UR));

export function startUrdu() {
  if (typeof document === "undefined" || observer) return;
  walk(document.body);
  observer = new MutationObserver((muts) => {
    for (const m of muts) {
      if (m.type === "characterData") doText(m.target as Text);
      else if (m.type === "attributes") doAttrs(m.target as Element);
      else m.addedNodes.forEach(walk);
    }
  });
  observer.observe(document.body, {
    childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: [...ATTRS],
  });
  origAlert = window.alert; origConfirm = window.confirm; origPrompt = window.prompt;
  const tr = (m?: unknown) => (typeof m === "string" ? translate(m) ?? m : m);
  window.alert = (m?: unknown) => origAlert!.call(window, tr(m));
  window.confirm = (m?: string) => origConfirm!.call(window, tr(m) as string);
  window.prompt = (m?: string, d?: string) => origPrompt!.call(window, tr(m) as string, d);
}

export function stopUrdu() {
  if (typeof document === "undefined") return;
  observer?.disconnect();
  observer = null;
  if (origAlert) { window.alert = origAlert; window.confirm = origConfirm!; window.prompt = origPrompt!; }
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    if (n.nodeType === Node.TEXT_NODE) {
      const o = originals.get(n as Text);
      if (o !== undefined) { (n as Text).nodeValue = o; originals.delete(n as Text); }
    } else {
      const saved = attrOriginals.get(n as Element);
      if (saved) { for (const [a, v] of Object.entries(saved)) (n as Element).setAttribute(a, v); attrOriginals.delete(n as Element); }
    }
  }
}
