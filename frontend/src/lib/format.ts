const SYMBOL: Record<string, string> = { INR: "₹", USD: "$", GBP: "£", EUR: "€", CAD: "C$", AUD: "A$" };

/** ₹12.5L for INR (lakh), $169k for the others: matches the brief's Markdown output. */
export function money(value: number, currency: string): string {
  const sym = SYMBOL[currency] ?? `${currency} `;
  if (currency === "INR") return `${sym}${(value / 100_000).toFixed(1).replace(/\.0$/, "")}L`;
  return `${sym}${Math.round(value / 1000)}k`;
}

export const pct = (x: number) => `${Math.round(x * 100)}%`;

export const titleCase = (s: string) => s.replace(/\b\w/g, (c) => c.toUpperCase());

export function issuedAt(d = new Date()): string {
  return d.toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function download(filename: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
