import { cleanUrl, isIp, splitUrl } from "./features.ts";
import { scoreUrl } from "./score.ts";

export type Verdict = "suspicious" | "careful" | "no-warning" | "unsupported";

const privateIp = /^(0|10|127|192\.168|169\.254|172\.(1[6-9]|2[0-9]|3[01]))\./;

/** Pages on the user's own computer or network, such as a router's settings page. */
function isLocal(host: string): boolean {
  return (
    !host.includes(".") || /\.(localhost|local|internal|lan|home\.arpa)$/.test(host) || (isIp(host) && privateIp.test(host))
  );
}

/** Judge an address as Chrome reports it. Only public http(s) pages can be checked. */
export function checkUrl(url: string | undefined): Verdict {
  if (!url || !/^https?:\/\//i.test(url)) return "unsupported";
  if (isLocal(splitUrl(cleanUrl(url)).host)) return "unsupported";
  const { flagged, features } = scoreUrl(url);
  if (flagged) return "suspicious";
  const hasWarningSign = features.typosquat_score > 0 || features.brand_copying === 1 || features.has_ip === 1;
  return hasWarningSign ? "careful" : "no-warning";
}
