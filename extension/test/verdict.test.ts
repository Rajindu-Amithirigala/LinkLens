import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { checkUrl, type Verdict } from "../src/verdict.ts";

const cases: [string | undefined, Verdict][] = [
  ["http://paypa1-secure.tk/login/verify", "suspicious"],
  ["https://combank-lk.xyz/login", "suspicious"],
  ["https://faceb00k.com/", "careful"],
  ["https://www.google.com/search?q=paypal+login", "no-warning"],
  ["https://www.hnb.lk/", "no-warning"],
  ["https://slpost.gov.lk/", "no-warning"],
  ["https://outlook.live.com/mail/0/", "no-warning"],
  ["https://www.facebook.com/login/?next=https%3A%2F%2Fwww.facebook.com%2F", "no-warning"],
  ["https://www.roblox.ly/users/1/profile", "suspicious"],
  ["https://google.com@paypa1-secure.tk/login", "suspicious"],
  ["https://google.com.account-verify.tk/login", "suspicious"],
  ["https://www.combank.lk/", "no-warning"],
  ["chrome://settings/", "unsupported"],
  ["file:///C:/notes.html", "unsupported"],
  ["http://localhost:3000/", "unsupported"],
  ["http://192.168.1.1/login", "unsupported"],
  ["http://172.20.0.1/", "unsupported"],
  ["http://[::1]:8080/", "unsupported"],
  [undefined, "unsupported"],
];

test("reasons name the brand and the real website", () => {
  assert.match(checkUrl("https://faceb00k.com/").reasons[0], /“faceb00k\.com”.*“facebook”/);
  const [reason] = checkUrl("http://hnb.lk.account-update.info/signin.php").reasons;
  assert.match(reason, /“hnb”.*“account-update\.info”/);
});

test("every warning has one to three reasons, and nothing else has any", () => {
  const parity = JSON.parse(readFileSync(new URL("./parity.json", import.meta.url), "utf8"));
  for (const { url } of parity) {
    const { verdict, reasons } = checkUrl(url.replace(/^(?!https?:)/i, "http://"));
    const isWarning = verdict === "suspicious" || verdict === "careful";
    assert.ok(isWarning ? reasons.length >= 1 && reasons.length <= 3 : reasons.length === 0, url);
    assert.equal(new Set(reasons).size, reasons.length, url);
  }
});

for (const [url, expected] of cases) {
  test(`${url} is ${expected}`, () => assert.equal(checkUrl(url).verdict, expected));
}
