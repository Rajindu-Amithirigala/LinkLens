// Plain-language reasons for a warning.
import { cleanUrl, copiedBrand, extractFeatures, freeHost, isIp, registeredDomain, splitUrl, typosquat } from "./features.ts";
import { marginFor } from "./score.ts";

type Features = Record<string, number>;

export const noSingleReason =
  "Its overall pattern is close to known harmful addresses, though no single part stands out.";

const quote = (text: string) => `“${text.length > 40 ? text.slice(0, 39) + "…" : text}”`;

/** Clear signs that deserve a warning whatever the model says. */
export function warningSigns(url: string): string[] {
  const { host } = splitUrl(cleanUrl(url));
  if (isIp(host)) return [`It uses a number (${host}) where most websites have a name.`];
  const domain = registeredDomain(host);
  const signs: string[] = [];
  const lookalike = typosquat(domain).brand;
  if (lookalike) signs.push(`${quote(domain)} looks like ${quote(lookalike)} but is spelled differently.`);
  const brand = copiedBrand(host);
  if (brand) signs.push(`It mentions ${quote(brand)}, but the website is really ${quote(domain)}.`);
  return signs;
}

interface ModelReason {
  /** The features this reason explains, with the value they have when nothing is unusual. */
  usual: Features;
  /** The sentence to show, or undefined if the reason does not apply. */
  describe(url: string, features: Features): string | undefined;
}

const zero = (...names: string[]): Features => Object.fromEntries(names.map((name) => [name, 0]));
const zeroWords = (...words: string[]) => zero(...words.map((word) => "word:" + word));

/** Up to two different matches, quoted and joined with "and". */
function found(url: string, pattern: RegExp): string | undefined {
  const matches = [...new Set(cleanUrl(url).toLowerCase().match(pattern) ?? [])].slice(0, 2);
  return matches.length ? matches.map(quote).join(" and ") : undefined;
}

const modelReasonList: ModelReason[] = [
  {
    usual: zeroWords("pay"),
    describe(url) {
      const cleaned = cleanUrl(url).toLowerCase();
      const { host } = splitUrl(cleaned);
      return !host.includes("paypal") && cleaned.includes("paypal")
        ? `It mentions “paypal”, but the website is really ${quote(registeredDomain(host))}.`
        : undefined;
    },
  },
  {
    usual: zeroWords("login", "signin", "verif", "account", "secur", "update", "confirm", "bank", "password", "invoice"),
    describe(url) {
      const words = found(url, /login|signin|verif(?:y|ication)?|account|secur(?:e|ity)?|update|confirm|bank|password|invoice/g);
      return words && `It contains ${words}, often used in scam addresses to seem official.`;
    },
  },
  {
    usual: zero("risky_tld"),
    describe(url, features) {
      const ending = splitUrl(cleanUrl(url)).host.split(".").pop()!;
      return features.risky_tld ? `It ends in ${quote("." + ending)}, an ending that scammers often use.` : undefined;
    },
  },
  {
    usual: zero("program_file", "file_extensions", "has_extension", "word:bin"),
    describe(url, features) {
      const file = splitUrl(cleanUrl(url)).path.split("/").pop()!;
      return features.program_file ? `It points straight to a download (${quote(file)}), not a web page.` : undefined;
    },
  },
  {
    usual: {
      ...zero("php_file", "file_extensions", "has_extension"),
      ...zeroWords("wp-", "admin", "includes", "component", "option=com", "itemid", "index.php", "view=", "plugins", "themes", "tmpl"),
    },
    describe(url) {
      const parts = found(url, /wp-[a-z]+|option=com_[a-z]+|index\.php|\/(?:admin[a-z]*|includes|components?|plugins|themes)(?=\/|$)|[^/?=&]+\.php/g);
      return parts && `It contains ${parts}, often seen in addresses on hacked websites.`;
    },
  },
  {
    usual: zero("domain_inside"),
    describe(url, features) {
      if (!features.domain_inside) return undefined;
      const cleaned = cleanUrl(url).toLowerCase();
      const { host } = splitUrl(cleaned);
      const inner = (host.slice(0, -registeredDomain(host).length) + " " + cleaned.slice(host.length)).match(
        /www\.[a-z0-9-]+(?:\.[a-z0-9-]+)*|[a-z0-9-]+(?:\.[a-z0-9-]+)*\.com(?![a-z0-9])/,
      )?.[0];
      return inner && `It has another website’s address, ${quote(inner)}, inside it.`;
    },
  },
  {
    usual: zero("subdomain_count"),
    describe(url, features) {
      const domain = registeredDomain(splitUrl(cleanUrl(url)).host);
      return features.subdomain_count >= 3
        ? `It has many extra parts in front of the real website name, ${quote(domain)}.`
        : undefined;
    },
  },
  {
    usual: zero("has_port"),
    describe(url, features) {
      const port = cleanUrl(url).match(/^[^/?]*(:[0-9]+)/)?.[1];
      return features.has_port && port
        ? `It has a number after the website name (${quote(port)}), which is rare on ordinary sites.`
        : undefined;
    },
  },
  {
    usual: zero("host_hyphens", "hyphen_count", "name_hyphens"),
    describe: (_, features) =>
      features.host_hyphens >= 2 ? "The website name is several words joined with hyphens." : undefined,
  },
  {
    usual: zero("digit_ratio", "name_digits", "mixed_words"),
    describe: (_, features) =>
      !features.has_ip && features.digit_ratio >= 0.2 ? "The website name has an unusual amount of numbers in it." : undefined,
  },
  {
    usual: zero("free_hosting"),
    describe(url) {
      const service = freeHost(splitUrl(cleanUrl(url)).host);
      return service && `It’s on ${quote(service)}, a service where anyone can put up a page.`;
    },
  },
  {
    usual: { vowel_ratio: 0.4, letter_commonness: 0.084, longest_consonants: 2, mixed_words: 0, name_digits: 0 },
    describe: (_, features) =>
      features.name_length >= 6 &&
      (features.vowel_ratio <= 0.17 || features.letter_commonness < 0.055 || features.mixed_words >= 2)
        ? "The website name looks randomly made up."
        : undefined,
  },
  {
    usual: zero("rest_digits"),
    describe: (_, features) =>
      features.rest_digits >= 10 ? "It contains a lot of numbers after the website name." : undefined,
  },
  {
    usual: zero("percent_count", "at_count", "tilde_count", "equals_count", "ampersand_count", "underscore_count"),
    describe: (_, features) =>
      features.percent_count + features.at_count + features.equals_count + features.ampersand_count >= 5
        ? "It contains many symbols, which make it hard to read."
        : undefined,
  },
  {
    usual: { url_length: 30, path_length: 15, query_length: 0, last_part_length: 8, longest_word: 10 },
    describe: (_, features) =>
      features.url_length >= 75 ? "It is unusually long, which can hide where it really goes." : undefined,
  },
];

/**
 * Reasons behind a high score, strongest first. Each one is tested by putting its
 * features back to usual values: it is kept only if that lowers the score.
 */
export function modelReasons(url: string, features: Features = extractFeatures(url)): string[] {
  const margin = marginFor(features);
  return modelReasonList
    .map(({ usual, describe }) => ({ text: describe(url, features), usual }))
    .filter((reason) => reason.text)
    .map(({ text, usual }) => ({ text: text!, effect: margin - marginFor({ ...features, ...usual }) }))
    .filter(({ effect }) => effect > 0.1)
    .sort((a, b) => b.effect - a.effect)
    .map(({ text }) => text);
}
