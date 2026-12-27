import assert from "node:assert/strict";
import test from "node:test";
import { resolveApiBase } from "../src/lib/apiBase.ts";
import {
  EXAMPLE_CAMPAIGN_GOAL,
  offlineChat,
  offlineCreatePlan,
  offlineResetDemo,
  offlineUpdatePlan,
} from "../src/lib/offlineFallback.ts";

test("resolveApiBase skips localhost calls on deployed public hosts unless a remote API URL is configured", () => {
  assert.equal(resolveApiBase(undefined, "spend-saathi.vercel.app", "https:"), null);
  assert.equal(
    resolveApiBase("http://localhost:8000", "spend-saathi.vercel.app", "https:"),
    null
  );
  assert.equal(
    resolveApiBase("https://spendsaathi-api.onrender.com", "spend-saathi.vercel.app", "https:"),
    "https://spendsaathi-api.onrender.com"
  );
  assert.equal(resolveApiBase(undefined, "localhost", "http:"), "http://localhost:8000");
  assert.equal(
    resolveApiBase(undefined, "192.168.56.1", "http:"),
    "http://192.168.56.1:8000"
  );
});

test("offline fallback produces 10L plan, 6L What Changed (kept/reduced/dropped), and Why Not answers", () => {
  offlineResetDemo();
  const plan10 = offlineCreatePlan({ goal_text: EXAMPLE_CAMPAIGN_GOAL });
  assert.equal(plan10.plan.budget_inr, 1_000_000);
  assert.ok(plan10.plan.spend_plus_reserve_inr <= 1_000_000);
  assert.ok(plan10.plan.actual_rising_share_pct >= 0.25);
  assert.equal(
    plan10.plan.creator_checkpoints?.length,
    plan10.plan.selected_creators.length
  );

  // Why not Aarav Gadgets Hindi?
  const why = offlineChat(plan10.plan_id, "Why not Aarav Gadgets Hindi?");
  assert.equal(why.mutated, false);
  assert.ok(why.reply.includes("Aarav Gadgets Hindi"));
  assert.ok(why.reply.toLowerCase().includes("cap"));

  // Budget cut ₹10,00,000 -> ₹6,00,000
  const plan6 = offlineUpdatePlan(plan10.plan_id, {
    budget_inr: 600_000,
    instruction: "Cut the budget to ₹6,00,000",
  });
  assert.equal(plan6.plan.budget_inr, 600_000);
  assert.ok(plan6.plan.spend_plus_reserve_inr <= 600_000);
  assert.ok((plan6.diff?.kept_creators?.length ?? 0) >= 1);
  assert.ok((plan6.diff?.reduced_creators?.length ?? 0) >= 1);
  assert.ok((plan6.diff?.dropped_creators?.length ?? 0) >= 1);
});
