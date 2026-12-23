import type { Entity } from "./data";
import { formatHour } from "./format";

const KIND_WORD = { line: "line", station: "station", route: "route" } as const;
type Place = Pick<Entity, "kind" | "id" | "name">;

/** "on Line 1", "at Finch", "on route 52" */
export function placePhrase(e: Place): string {
  if (e.kind === "station") return `at ${e.name}`;
  return e.kind === "line" ? `on Line ${e.id}` : `on route ${e.id}`;
}

/** `peaks` is every hour that shares the most delays; empty means too little data. */
export function summarySentence(e: Place, peaks: number[]): string {
  const [first, second] = peaks;
  if (first === undefined) {
    const where = e.kind === "station" ? "at this station" : `on this ${KIND_WORD[e.kind]}`;
    return `There are not enough reported delays ${where} to show a pattern.`;
  }
  const subject = `Reported delays ${placePhrase(e)}`;
  if (peaks.length > 2) return `${subject} have no single busiest hour: ${peaks.length} hours tie`;
  if (second !== undefined) return `${subject} most often start in two hours that tie: ${formatHour(first)} and ${formatHour(second)}`;
  return `${subject} most often start between ${formatHour(first)} and ${formatHour(first + 1)}`;
}
