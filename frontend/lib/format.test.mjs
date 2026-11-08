import { test } from "node:test";
import assert from "node:assert/strict";
import { describeError, formatMoney } from "../.unit-build/format.mjs";

test("positive amounts format exactly as before", () => {
  assert.equal(formatMoney(30_000_000), "€30m");
  assert.equal(formatMoney(30_100_000), "€30.1m");
  assert.equal(formatMoney(1_500_000), "€1.5m");
  assert.equal(formatMoney(500_000), "€500k");
  assert.equal(formatMoney(0), "€0k");
});

test("negative amounts put the sign before the euro sign", () => {
  assert.equal(formatMoney(-5_551_000), "-€5.6m");
  assert.equal(formatMoney(-47_365), "-€47k");
});

test("amounts that round to a thousand thousands switch to millions", () => {
  assert.equal(formatMoney(999_999), "€1m");
  assert.equal(formatMoney(999_499), "€999k");
});

test("non-numbers show a dash", () => {
  assert.equal(formatMoney(Number.NaN), "—");
});

test("FastAPI validation lists become readable sentences", () => {
  const detail = [
    { type: "greater_than", loc: ["body", "age"], msg: "Input should be greater than 0" },
    { type: "string_too_short", loc: ["body", "name"], msg: "String should have at least 1 character" },
  ];
  assert.equal(describeError(detail, 422), "age: Input should be greater than 0; name: String should have at least 1 character");
});

test("string details are kept and missing details fall back to the status", () => {
  assert.equal(describeError("Unknown club 'X'", 404), "Unknown club 'X'");
  assert.equal(describeError(undefined, 503), "Request failed (503)");
  assert.equal(describeError({ odd: true }, 500), "Request failed (500)");
});
