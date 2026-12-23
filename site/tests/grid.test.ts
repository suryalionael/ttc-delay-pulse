import { describe, expect, it } from "vitest";
import { getEntity, index } from "../src/lib/data";
import { draw } from "../src/lib/glyphs";
import { fifths, stepOfMax } from "../src/lib/heat";
import { LINES, networkStops } from "../src/lib/lines";

const stations = index.filter((i) => i.kind === "station").map((i) => getEntity("station", i.id));

describe("station order", () => {
  it("puts every station on exactly the lines the data says", () => {
    for (const s of stations) {
      const lines = Object.keys(LINES).filter((line) => LINES[line]?.includes(s.id));
      expect(lines, s.name).toEqual(s.lines);
    }
    expect(new Set(Object.values(LINES).flat()).size).toBe(stations.length);
  });
});

describe("network map", () => {
  it("gives every station its own square, touching the next stop or joined by a link", () => {
    const at = new Map(networkStops().map((s) => [s.id, s]));
    expect(at.size).toBe(stations.length);
    expect(new Set([...at.values()].map((s) => `${s.x},${s.y}`)).size).toBe(stations.length);
    for (const ids of Object.values(LINES)) {
      ids.slice(1).forEach((id, i) => {
        const [a, b] = [at.get(ids[i] ?? ""), at.get(id)];
        expect(Math.abs((a?.x ?? 99) - (b?.x ?? 0)) + Math.abs((a?.y ?? 99) - (b?.y ?? 0)), id).toBeLessThanOrEqual(5);
      });
    }
  });
});

describe("giant letters", () => {
  const text = (i: (typeof index)[number]) => (i.kind === "station" ? i.name : i.id);

  it("fits every name inside its box on phones and wide screens", () => {
    for (const item of index) {
      for (const [width, height] of [[28, 5], [17, 7], [14, 7], [11, 7], [12, 5], [12, 6]] as const) {
        const d = draw(text(item), width, height);
        expect(d.columns * d.scale, item.name).toBeLessThanOrEqual(width + 0.001);
        expect(d.rows * d.scale, item.name).toBeLessThanOrEqual(height + 0.001);
        expect(d.cells.length, item.name).toBeGreaterThan(5);
      }
    }
  });

  it("can draw every character it is given", () => {
    const used = new Set(index.flatMap((i) => [...text(i).toUpperCase().replace(/\s/g, "")]));
    for (const c of used) expect(draw(c, 12, 7).cells.length, c).toBeGreaterThan(0);
  });

  it("draws whole rows of equal width, seven cells tall", () => {
    for (const c of "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") {
      const d = draw(c, 12, 7);
      expect(d.rows).toBe(7);
      for (const cell of d.cells) expect(Number(cell.match(/^M(\d+)/)?.[1]), c).toBeLessThan(d.columns);
    }
  });
});

describe("heat steps", () => {
  it("keeps zero apart and the busiest value on top", () => {
    expect([0, 1, 20, 21, 100].map((n) => stepOfMax(n, 100))).toEqual([0, 1, 1, 2, 5]);
  });
  it("splits a group into fifths", () => {
    const level = fifths([1, 2, 3, 4, 5]);
    expect([1, 2, 3, 4, 5].map(level)).toEqual([1, 2, 3, 4, 5]);
  });
});
