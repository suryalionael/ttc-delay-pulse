import type { Change } from "./data";

export const WEEKDAYS = [
  "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
] as const;

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
] as const;

const whole = new Intl.NumberFormat("en-CA", { maximumFractionDigits: 0 });

export function formatNumber(n: number): string {
  return whole.format(n);
}

export function plural(n: number, one: string, many = `${one}s`): string {
  return `${formatNumber(n)} ${n === 1 ? one : many}`;
}

export function formatPercent(share: number, digits = 1): string {
  return `${(share * 100).toFixed(digits)}%`;
}

export function formatHour(h: number): string {
  const hour = ((h % 24) + 24) % 24;
  return `${hour % 12 || 12} ${hour < 12 ? "a.m." : "p.m."}`;
}

/** "2026-11" becomes "November 2026". */
export function formatMonth(month: string): string {
  const [year, number] = month.split("-");
  return `${MONTHS[Number(number) - 1]} ${year}`;
}

export function shortMonth(month: string): string {
  return `${MONTHS[Number(month.slice(5, 7)) - 1]?.slice(0, 3)} ${month.slice(0, 4)}`;
}

/** "2026-12-21" becomes "December 21, 2026". No time zones involved. */
export function formatDate(date: string): string {
  const [year, month, day] = date.split("-");
  return `${MONTHS[Number(month) - 1]} ${Number(day)}, ${year}`;
}

export function shiftMonth(month: string, by: number): string {
  const total = Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7)) - 1 + by;
  return `${Math.floor(total / 12)}-${String((total % 12) + 1).padStart(2, "0")}`;
}

/** `percent` is already a percentage: -24.8 means down 24.8%. */
export function formatChange(change: Change | null): string {
  if (!change) return "Not available";
  if (change.minutes === 0) return "No change";
  const down = change.minutes < 0;
  const minutes = Math.abs(change.minutes);
  if (change.percent === null) return `${down ? "Down" : "Up"} ${plural(minutes, "minute")}`;
  const percent = Math.abs(change.percent).toFixed(1);
  return `${down ? "Down" : "Up"} ${percent}% (${formatNumber(minutes)} ${down ? "fewer" : "more"} ${minutes === 1 ? "minute" : "minutes"})`;
}

export function formatOdds(p: number): string {
  if (p < 0.01) return "less than 1 in 100";
  if (p >= 0.5) return `about ${Math.round(p * 10)} in 10`;
  return `about 1 in ${Math.round(1 / p)}`;
}
