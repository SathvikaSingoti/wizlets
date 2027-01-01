// Run with node --test tests/dashboard.test.cjs. No browser or packages required.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

test("a late arrival gets its own clock and restored pieces do not inflate speed", () => {
  let now = 5000;
  const page = vm.createContext({
    document: {
      getElementById: () => ({ getContext: () => ({}), addEventListener() {} }),
      fonts: { load: () => ({ finally() {} }) },
    },
    performance: { now: () => now },
    letItSnow() {},
    setInterval() {},
  });
  vm.runInContext(readFileSync(join(__dirname, "../src/wizlets/web/dashboard.js"), "utf8"), page);
  const events = vm.runInContext(`
    view = { started() {}, finished() {} };
    wizlets.set(1, { pieces: 8, firstStart: null, timedPieces: 0, badge: {}, wizard: {dataset: {}} });
    onMessage;
  `, page);
  const badge = vm.runInContext("wizlets.get(1).badge", page);
  const piece = { wizlet: 1, piece: 1 };
  events.done(piece);
  assert.equal(badge.textContent, 9);
  events.start(piece);
  now += 500;
  events.done(piece);
  assert.equal(badge.textContent, "10 · 2.0/s");
  events.start(piece);
  now += 1500;
  events.done(piece);
  assert.equal(badge.textContent, "11 · 1.0/s");
});
