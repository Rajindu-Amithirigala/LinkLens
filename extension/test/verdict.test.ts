import assert from "node:assert/strict";
import { test } from "node:test";
import { checkUrl, type Verdict } from "../src/verdict.ts";

const cases: [string | undefined, Verdict][] = [
  ["http://paypa1-secure.tk/login/verify", "suspicious"],
  ["https://combank-lk.xyz/login", "suspicious"],
  ["https://faceb00k.com/", "careful"],
  ["https://www.google.com/search?q=paypal+login", "no-warning"],
  ["https://www.hnb.lk/", "no-warning"],
  ["https://www.combank.lk/", "no-warning"],
  ["chrome://settings/", "unsupported"],
  ["file:///C:/notes.html", "unsupported"],
  ["http://localhost:3000/", "unsupported"],
  ["http://192.168.1.1/login", "unsupported"],
  ["http://172.20.0.1/", "unsupported"],
  ["http://[::1]:8080/", "unsupported"],
  [undefined, "unsupported"],
];

for (const [url, expected] of cases) {
  test(`${url} is ${expected}`, () => assert.equal(checkUrl(url), expected));
}
