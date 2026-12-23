import { readFileSync } from "node:fs";
import { join } from "node:path";

export type Kind = "line" | "station" | "route";
export type Mode = "subway" | "bus";

export interface IndexItem {
  kind: Kind;
  id: string;
  name: string;
  former_name: string | null;
  delays: number;
}

export interface Cause {
  label: string;
  group: string;
  delays: number;
  minutes: number;
}

export interface Month {
  month: string;
  delays: number;
  minutes: number;
  full: boolean;
}

export interface Change {
  minutes: number;
  percent: number | null;
}

export interface Odds {
  overall: number;
  by_weekday_hour: (number | null)[][] | null;
}

export interface Entity extends IndexItem {
  lines: string[];
  incidents: number;
  minutes: number;
  minutes_raw: number;
  enough_data: boolean;
  heatmap: number[][] | null;
  worst_hour: number | null;
  causes: Cause[] | null;
  monthly: Month[];
  change: { month: string | null; vs_previous: Change | null; vs_last_year: Change | null };
  odds?: Odds;
}

export interface Ranked {
  kind: Kind;
  id: string;
  name: string;
  delays: number;
  minutes: number;
}

export type City = Record<Mode, { ranking: Ranked[]; causes: Cause[]; monthly: Month[] }>;

export interface Meta {
  data_from: string;
  data_to: string;
  latest_full_month: string;
  updated_on: string;
  months: string[];
  rows: Record<Mode, number>;
  quality: Record<
    "raw_rows" | "duplicates" | "missing_minutes" | "unlisted_codes" | "unknown_places",
    Record<Mode, number>
  >;
}

export type Method = "overall" | "average" | "logistic";

export type Evaluation = Record<
  Mode,
  {
    brier: Record<Method, number>;
    winner: Method;
    train_months: string[];
    test_months: string[];
    calibration: { hours: number; predicted: number; observed: number }[];
  }
>;

// Both `astro build` and `vitest` run from site/.
const dir = join(process.cwd(), "src", "data");

function read<T>(file: string): T {
  return JSON.parse(readFileSync(join(dir, file), "utf-8")) as T;
}

export const index = read<IndexItem[]>("index.json");
export const city = read<City>("city.json");
export const meta = read<Meta>("meta.json");
export const model = read<Evaluation>("model.json");
export const status = read<{ last_checked: string }>("status.json");

export function getEntity(kind: Kind, id: string): Entity {
  return read<Entity>(join("entities", `${kind}-${id}.json`));
}

export function allEntities(): Entity[] {
  return index.map((item) => getEntity(item.kind, item.id));
}

export function itemsOf(kind: Kind): IndexItem[] {
  const items = index.filter((item) => item.kind === kind);
  return kind === "station"
    ? items.sort((a, b) => a.name.localeCompare(b.name, "en"))
    : items.sort((a, b) => Number(a.id) - Number(b.id));
}

export function entityPaths(kind: Kind) {
  return itemsOf(kind).map((item) => ({
    params: { id: item.id },
    props: { entity: getEntity(kind, item.id) },
  }));
}
