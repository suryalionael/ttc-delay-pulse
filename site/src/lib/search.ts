import type { IndexItem, Kind } from "./data";

export function entityUrl(item: { kind: Kind; id: string }): string {
  return `/${item.kind}/${item.id}`;
}

export function normalise(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/['’.]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function rank(item: IndexItem, query: string): number | null {
  const name = normalise(item.name);
  const former = normalise(item.former_name ?? "");
  if (name === query || (item.kind === "route" && item.id === query)) return 0;
  if (former === query) return 1;
  if (name.startsWith(query)) return 1;
  if (` ${name}`.includes(` ${query}`)) return 2;
  if (former && ` ${former}`.includes(` ${query}`)) return 3;
  if (name.includes(query) || former.includes(query)) return 4;
  return null;
}

/** Best matches first, at most 8. Ties go to the page with more delays. */
export function search(items: IndexItem[], text: string): IndexItem[] {
  const query = normalise(text).replace(/^(route|bus) (?=\d)/, "").replace(/ (station|stn)$/, "");
  if (!query) return [];
  return items
    .map((item) => ({ item, score: rank(item, query) }))
    .filter((hit): hit is { item: IndexItem; score: number } => hit.score !== null)
    .sort((a, b) => a.score - b.score || b.item.delays - a.item.delays)
    .slice(0, 8)
    .map((hit) => hit.item);
}
