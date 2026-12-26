import { cleanUrl, isIp, isSharedHost, registeredDomain, splitUrl } from "./features.ts";
import model from "./model.json" with { type: "json" };
import { modelReasons, noSingleReason, warningSigns } from "./reasons.ts";
import { scoreUrl } from "./score.ts";

export type Verdict = "suspicious" | "careful" | "no-warning" | "unsupported";

export interface Result {
  verdict: Verdict;
  /** Up to three, most important first. Never empty for a warning. */
  reasons: string[];
}

const maxReasons = 3;
const trustedSites = new Set(model.trustedSites);
const privateIp = /^(0|10|127|192\.168|169\.254|172\.(1[6-9]|2[0-9]|3[01]))\./;

/** Pages on the user's own computer or network, such as a router's settings page. */
function isLocal(host: string): boolean {
  return (
    !host.includes(".") || /\.(localhost|local|internal|lan|home\.arpa)$/.test(host) || (isIp(host) && privateIp.test(host))
  );
}

/**
 * Established sites are judged by who owns the domain. Their real login and search
 * pages contain the same words as fake ones, so the model would flag them.
 */
function isTrusted(host: string): boolean {
  const domain = registeredDomain(host);
  return (trustedSites.has(domain) || domain.endsWith(".gov.lk")) && !isSharedHost(host);
}

/** Judge an address as Chrome reports it. Only public http(s) pages can be checked. */
export function checkUrl(url: string | undefined): Result {
  if (!url || !/^https?:\/\//i.test(url)) return { verdict: "unsupported", reasons: [] };
  const { host } = splitUrl(cleanUrl(url));
  if (isLocal(host)) return { verdict: "unsupported", reasons: [] };
  if (isTrusted(host)) return { verdict: "no-warning", reasons: [] };
  const { flagged, features } = scoreUrl(url);
  const signs = warningSigns(url);
  if (flagged) {
    const reasons = [...signs, ...modelReasons(url, features)].slice(0, maxReasons);
    return { verdict: "suspicious", reasons: reasons.length ? reasons : [noSingleReason] };
  }
  return { verdict: signs.length ? "careful" : "no-warning", reasons: signs.slice(0, maxReasons) };
}
