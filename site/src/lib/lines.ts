/** Station ids in the order trains reach them. A test checks this against the data. */
const ids = (text: string) => text.trim().split(/\s+/);

export const LINES: Record<string, string[]> = {
  "1": ids(`vaughan-metropolitan-centre highway-407 pioneer-village york-university finch-west
    downsview-park sheppard-west wilson yorkdale lawrence-west glencairn cedarvale st-clair-west
    dupont spadina st-george museum queens-park st-patrick osgoode st-andrew union king queen tmu
    college wellesley bloor-yonge rosedale summerhill st-clair davisville eglinton lawrence
    york-mills sheppard-yonge north-york-centre finch`),
  "2": ids(`kipling islington royal-york old-mill jane runnymede high-park keele dundas-west
    lansdowne dufferin ossington christie bathurst spadina st-george bay bloor-yonge sherbourne
    castle-frank broadview chester pape donlands greenwood coxwell woodbine main-street
    victoria-park warden kennedy`),
  "4": ids("sheppard-yonge bayview bessarion leslie don-mills"),
};

export type Side = "left" | "right" | "up" | "down" | "downleft" | "downright" | "above";
export interface Stop {
  id: string;
  x: number;
  y: number;
  /** Where the name goes, so names never cross the lines. */
  side: Side;
  lines: string[];
}

export const linesAt = (id: string) => Object.keys(LINES).filter((line) => LINES[line]?.includes(id));

/** Positions on a 33 by 24 grid of squares: Line 2 across, Line 1 as a U, Line 4 off its east side. */
export function networkStops(): Stop[] {
  const place = new Map<string, Omit<Stop, "id" | "lines">>();
  const put = (id: string | undefined, x: number, y: number, side: Side) => {
    if (id && !place.has(id)) place.set(id, { x, y, side });
  };
  const one = LINES["1"] ?? [];
  const two = LINES["2"] ?? [];
  const four = LINES["4"] ?? [];
  const ACROSS = 14;
  two.forEach((id, i) => put(id, i + 1, ACROSS, i < 15 ? "downleft" : id === "bay" ? "down" : id === "st-george" ? "up" : "downright"));

  const spadina = one.indexOf("spadina");
  const union = one.indexOf("union");
  const bloor = one.indexOf("bloor-yonge");
  one.forEach((id, i) => {
    if (i < spadina) put(id, 15, ACROSS - (spadina - i), "left");
    else if (i < union) put(id, 16, ACROSS + 1 + i - spadina, "left");
    else if (i === union) put(id, 17, ACROSS + 8, "down");
    else if (i < bloor) put(id, 18, ACROSS + 8 - (i - union), "right");
    else put(id, 18, ACROSS - (i - bloor), "right");
  });
  const sheppard = place.get("sheppard-yonge");
  if (sheppard) {
    sheppard.side = "above";
    four.forEach((id, i) => put(id, 22 + i, sheppard.y, "downright"));
  }
  return [...place].map(([id, at]) => ({ id, ...at, lines: linesAt(id) }));
}
