// Display helpers shared by every tab. Pure functions, unit-tested in format.test.mjs (npm test).

/** Euros as "€30m", "€30.1m", "€500k" or "-€5.6m"; "—" for non-numbers. */
export function formatMoney(value: number): string {
  if (!Number.isFinite(value)) return "—";
  const sign = value < 0 ? "-" : "";
  const amount = Math.abs(value);
  if (amount >= 1_000_000) return `${sign}€${(amount / 1_000_000).toFixed(amount % 1_000_000 === 0 ? 0 : 1)}m`;
  const thousands = Math.round(amount / 1000);
  return thousands >= 1000 ? `${sign}€1m` : `${sign}€${thousands}k`;
}

/** A readable message from an API error body's `detail` (a string, or FastAPI's validation list). */
export function describeError(detail: unknown, status: number): string {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail.map((item) => {
      const field = Array.isArray(item?.loc) ? item.loc.filter((part: unknown) => part !== "body").join(".") : "";
      const message = typeof item?.msg === "string" ? item.msg : "is invalid";
      return field ? `${field}: ${message}` : message;
    }).join("; ");
  }
  return `Request failed (${status})`;
}
