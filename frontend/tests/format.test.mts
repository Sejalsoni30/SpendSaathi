import assert from "node:assert/strict";
import test from "node:test";
import {
  formatCompactViews,
  formatINR,
  formatIndianCount,
  formatNiche,
  formatPercent,
} from "../src/lib/format.ts";

test("Indian rupee formatting formats lakhs and crores accurately", () => {
  assert.equal(formatINR(1_000_000), "₹10,00,000");
  assert.equal(formatINR(600_000), "₹6,00,000");
  assert.equal(formatINR(48_000), "₹48,000");
  assert.equal(formatIndianCount(2_850_000), "28,50,000");
});

test("Compact views, percentages, and niche labels format cleanly", () => {
  assert.equal(formatCompactViews(175_000), "175.0K");
  assert.equal(formatCompactViews(1_450_000), "1.45M");
  assert.equal(formatPercent(0.254), "25.4%");
  assert.equal(formatNiche("ai_coding"), "AI & Coding");
});
