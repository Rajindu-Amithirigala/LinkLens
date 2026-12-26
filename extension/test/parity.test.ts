// Checks that TypeScript gives the same features and scores as Python.
// Set PARITY_FILE to check a different export.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import model from "../src/model.json" with { type: "json" };
import { scoreUrl, threshold } from "../src/score.ts";

interface Case { url: string; features: number[]; score: number }

const file = process.env.PARITY_FILE ?? new URL("./parity.json", import.meta.url);
const cases: Case[] = JSON.parse(readFileSync(file, "utf8"));
const results = cases.map((c) => scoreUrl(c.url));

test("there are at least 1,000 addresses, some flagged and some not", () => {
  assert.ok(cases.length >= 1000);
  assert.ok(results.some((r) => r.flagged) && results.some((r) => !r.flagged));
});

test("every feature is identical", () => {
  cases.forEach((c, i) => {
    assert.deepEqual(Object.keys(results[i].features), model.features);
    assert.deepEqual(Object.values(results[i].features), c.features, c.url);
  });
});

test("every score and verdict matches", () => {
  let largest = 0;
  cases.forEach((c, i) => {
    const difference = Math.abs(results[i].score - c.score);
    largest = Math.max(largest, difference);
    assert.ok(difference < 1e-6, `${c.url}: ${results[i].score} instead of ${c.score}`);
    assert.equal(results[i].flagged, c.score > threshold, c.url);
  });
  console.log(`${cases.length} addresses, largest score difference ${largest.toExponential(1)}`);
});
