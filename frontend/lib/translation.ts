import type { Engine, Language } from "./types";

// Build only on the first search, then share across both pickers.
const aliases = new Map<string, string>();

export function languageMatches(language: Language, query: string): boolean {
  const { code, name } = language;
  const q = query.trim().toLowerCase();
  if (name.toLowerCase().includes(q) || code.toLowerCase().includes(q)) return true;
  if (!aliases.has(code)) {
    const [iso, script] = code.split("_");
    const tag = iso === "zho" ? `zho-${script}` : iso;
    const names: string[] = [];
    if (typeof Intl.DisplayNames === "function") {
      for (const locale of new Set([iso, "ko", ...(globalThis.navigator?.languages ?? [])])) {
        try {
          const value = new Intl.DisplayNames([locale], { type: "language", fallback: "none" }).of(tag);
          if (value) names.push(value);
        } catch {
          // Some browsers support only a subset of the FLORES identifiers.
        }
      }
    }
    aliases.set(code, names.join(" ").toLowerCase());
  }
  return aliases.get(code)!.includes(q);
}

export function supportsPair(engine: Engine, source: string, target: string): boolean {
  const codes = engine.supported_languages;
  return !codes || source === target || (codes.includes(source) && codes.includes(target));
}

// A review aid only. Translators may legitimately write numbers as words.
// Match digit groups independently so "18:30" also matches "18시 30분".
function digits(text: string): string[] {
  return text.normalize("NFKC").replace(/(\d),(?=\d{3}\b)/g, "$1").match(/[0-9]+/g) ?? [];
}

export function missingNumbers(source: string, translation: string): string[] {
  const available = new Map<string, number>();
  const missing = new Set<string>();
  for (const value of digits(translation)) {
    available.set(value, (available.get(value) ?? 0) + 1);
  }
  for (const value of digits(source)) {
    const count = available.get(value) ?? 0;
    if (count) available.set(value, count - 1);
    else missing.add(value);
  }
  return [...missing];
}
