// TypeScript copy of features.py. The two must give identical values, so change
// them together and run `npm test`. The lists come from model.json.
import model from "./model.json" with { type: "json" };

const lists = model.lists;
const allBrands = [...lists.brands, ...lists.wordBrands];
const officialDomains = new Set(lists.officialDomains);
const freeTlds = new Set(lists.freeTlds);
const riskyTlds = new Set(lists.riskyTlds);
const secondLevel = new Set(lists.secondLevel);
const lookalikes: Record<string, string> = { "0": "o", "1": "l", "3": "e", "5": "s", "8": "b" };

const count = (text: string, part: string) => text.split(part).length - 1;
const matches = (text: string, pattern: RegExp) => (text.match(pattern) ?? []).length;
const endsWithAny = (text: string, endings: string[]) => endings.some((e) => text.endsWith(e));

/** Drop surrounding junk, http(s)://, www. and trailing slashes. */
export function cleanUrl(url: string): string {
  return url
    .trim()
    .replace(/^['"]+|['"]+$/g, "")
    .replace(/^https?:\/\//i, "")
    .replace(/^www\./i, "")
    .split("#")[0]
    .replace(/\/+$/, "");
}

/** Split at the first separator, like Python's str.partition. */
function partition(text: string, separator: string): [string, string] {
  const at = text.indexOf(separator);
  return at < 0 ? [text, ""] : [text.slice(0, at), text.slice(at + 1)];
}

export function splitUrl(cleaned: string): { host: string; path: string; query: string } {
  const [rest, query] = partition(cleaned, "?");
  const [authority, path] = partition(rest, "/");
  const afterAt = authority.slice(authority.lastIndexOf("@") + 1);
  const host = afterAt.split(":")[0].toLowerCase().replace(/^\.+|\.+$/g, "");
  return { host, path, query };
}

export const isIp = (host: string) => /^[0-9]{1,3}(\.[0-9]{1,3}){3}$/.test(host);

/** mail.google.com -> google.com, www.cmb.ac.lk -> cmb.ac.lk */
export function registeredDomain(host: string): string {
  if (isIp(host)) return host;
  const parts = host.split(".");
  const hasSecondLevel =
    parts.length > 2 && parts[parts.length - 1].length === 2 && secondLevel.has(parts[parts.length - 2]);
  return parts.slice(hasSecondLevel ? -3 : -2).join(".");
}

export function isOfficial(domain: string): boolean {
  if (officialDomains.has(domain)) return true;
  const [name, suffix] = partition(domain, ".");
  const tld = suffix.split(".").pop()!;
  return (
    allBrands.includes(name) &&
    !freeTlds.has(tld) &&
    (["com", "net", "org"].includes(suffix) || tld.length === 2)
  );
}

/** The brand named in a hostname that it does not own, if any. Longest name wins. */
export function copiedBrand(host: string): string | undefined {
  if (isOfficial(registeredDomain(host))) return undefined;
  const words = host.split(/[.-]/);
  return [...lists.brands.filter((b) => host.includes(b)), ...lists.wordBrands.filter((b) => words.includes(b))].sort(
    (a, b) => b.length - a.length,
  )[0];
}

function editDistance(a: string, b: string): number {
  const row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    let previous = row[0];
    row[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const next = Math.min(row[j] + 1, row[j - 1] + 1, previous + Number(a[i - 1] !== b[j - 1]));
      previous = row[j];
      row[j] = next;
    }
  }
  return row[b.length];
}

/** The brand the registered name nearly spells, with a closeness score up to 1. */
export function typosquat(domain: string): { brand: string; score: number } {
  const name = domain.split(".")[0];
  if (allBrands.includes(name) || isOfficial(domain)) return { brand: "", score: 0 };
  let best = { brand: "", score: 0 };
  for (const word of new Set([name, ...name.split("-")])) {
    const plain = word.replace(/[01358]/g, (digit) => lookalikes[digit]);
    for (const brand of allBrands) {
      if (brand.length < 5 || word === brand) continue;
      if (plain === brand) return { brand, score: 1 };
      const allowed = brand.length >= 9 ? 2 : 1;
      if (Math.abs(plain.length - brand.length) > allowed) continue;
      const distance = editDistance(plain, brand);
      if (distance > allowed) continue;
      const score = 1 - distance / Math.max(plain.length, brand.length);
      if (score > best.score) best = { brand, score };
    }
  }
  return best;
}

export function extractFeatures(rawUrl: string): Record<string, number> {
  const url = cleanUrl(rawUrl);
  const { host, path, query } = splitUrl(url);
  const domain = registeredDomain(host);
  const ip = isIp(host);
  const lower = url.toLowerCase();
  const rest = lower.slice(host.length);
  const pathLower = path.toLowerCase();
  const lastPart = pathLower.split("/").pop()!;
  const name = domain.split(".")[0];
  const tld = ip ? "" : host.split(".").pop()!;

  const features: Record<string, number> = {
    url_length: url.length,
    has_ip: Number(ip),
    dot_count: count(url, "."),
    at_count: count(url, "@"),
    hyphen_count: count(url, "-"),
    path_depth: path.split("/").filter(Boolean).length,
    query_length: query.length,
    digit_ratio: matches(host, /[0-9]/g) / Math.max(host.length, 1),
    domain_length: host.length,
    subdomain_count: ip ? 0 : count(host, ".") - count(domain, "."),
    file_extensions: Number(endsWithAny(pathLower, lists.susExtensions)),
    brand_copying: Number(copiedBrand(host) !== undefined),
    typosquat_score: typosquat(domain).score,
    host_hyphens: count(host, "-"),
    name_length: name.length,
    percent_count: count(url, "%"),
    equals_count: count(url, "="),
    ampersand_count: count(url, "&"),
    underscore_count: count(url, "_"),
    tilde_count: count(url, "~"),
    rest_digits: matches(rest, /[0-9]/g),
    path_length: path.length,
    last_part_length: lastPart.length,
    has_port: Number(/^[^/?]*:[0-9]/.test(url)),
    upper_count: matches(url, /[A-Z]/g),
    longest_word: Math.max(...lower.split(/[./?=&_-]/).map((part) => part.length)),
    vowel_ratio: matches(name, /[aeiou]/g) / Math.max(name.length, 1),
    domain_inside: Number(host.slice(0, -4).includes(".com") || rest.includes(".com") || rest.includes("www.")),
    program_file: Number(endsWithAny(pathLower, lists.programExtensions)),
    php_file: Number(pathLower.endsWith(".php")),
    has_extension: Number(lastPart.includes(".")),
    tld_length: tld.length,
    risky_tld: Number(riskyTlds.has(tld)),
  };
  for (const word of lists.words) features["word:" + word] = Number(lower.includes(word));
  return features;
}
