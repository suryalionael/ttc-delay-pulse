import type { Entity } from "./data";
import { formatHour } from "./format";

const KIND_WORD = { line: "line", station: "station", route: "route" } as const;

/** "on Line 1", "at Finch", "on route 52" */
export function placePhrase(e: Pick<Entity, "kind" | "id" | "name">): string {
  if (e.kind === "station") return `at ${e.name}`;
  return e.kind === "line" ? `on Line ${e.id}` : `on route ${e.id}`;
}

export function summarySentence(e: Entity): string {
  if (!e.enough_data || e.worst_hour === null) {
    const where = e.kind === "station" ? "at this station" : `on this ${KIND_WORD[e.kind]}`;
    return `There are not enough reported delays ${where} to show a pattern.`;
  }
  return `Reported delays ${placePhrase(e)} most often start between ${formatHour(e.worst_hour)} and ${formatHour(e.worst_hour + 1)}`;
}
