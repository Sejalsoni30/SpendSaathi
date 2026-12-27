/**
 * Indian Rupee and Indian numbering formatters (₹10,00,000, ₹6,00,000).
 */

const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

const inrDecimalFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const indianNumFormatter = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 0,
});

export function formatINR(amount: number): string {
  return inrFormatter.format(Math.round(amount));
}

export function formatINRDecimal(amount: number): string {
  return inrDecimalFormatter.format(amount);
}

export function formatIndianCount(value: number): string {
  return indianNumFormatter.format(Math.round(value));
}

export function formatCompactViews(views: number): string {
  if (views >= 1_000_000) {
    return `${(views / 1_000_000).toFixed(2)}M`;
  }
  if (views >= 1_000) {
    return `${(views / 1_000).toFixed(1)}K`;
  }
  return String(Math.round(views));
}

export function formatPercent(ratio: number, digits = 1): string {
  return `${(ratio * 100).toFixed(digits)}%`;
}

export function formatNiche(niche: string): string {
  const labels: Record<string, string> = {
    smartphones: "Smartphones",
    laptops_pc: "Laptops & PC",
    ai_coding: "AI & Coding",
    budget_gadgets: "Budget Gadgets",
    audio_wearables: "Audio & Wearables",
    tech_explainers: "Tech Explainers",
  };
  return labels[niche] ?? niche.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}
