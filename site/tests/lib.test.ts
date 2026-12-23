import { describe, expect, it } from "vitest";
import type { Entity } from "../src/lib/data";
import { getEntity, index } from "../src/lib/data";
import { formatChange, formatDate, formatHour, formatMonth, formatOdds, shiftMonth } from "../src/lib/format";
import { entityUrl, search } from "../src/lib/search";
import { peakHours } from "../src/lib/peaks";
import { summarySentence } from "../src/lib/sentence";

const ids = (query: string) => search(index, query).map((i) => i.id);

describe("search", () => {
  it("finds stations by current and former name", () => {
    expect(ids("dundas")).toEqual(expect.arrayContaining(["tmu", "dundas-west"]));
    expect(ids("eglinton west")[0]).toBe("cedarvale");
  });

  it.each([
    ["52", "52"], ["route 52", "52"], ["  FINCH ", "finch"], ["finch station", "finch"],
    ["st. george", "st-george"], ["queens park", "queens-park"], ["line 1", "1"], ["bluffers", "201"],
  ])("puts the right page first for %j", (query, id) => {
    expect(ids(query)[0]).toBe(id);
  });

  it("returns nothing for no match or an empty box, and at most 8", () => {
    expect(ids("zzz")).toEqual([]);
    expect(ids("  ")).toEqual([]);
    expect(ids("e")).toHaveLength(8);
  });

  it("builds page addresses", () => {
    expect(entityUrl({ kind: "station", id: "finch" })).toBe("/station/finch");
  });
});

describe("format", () => {
  it("writes hours", () => {
    expect([0, 6, 12, 23, 24].map(formatHour)).toEqual(["12 a.m.", "6 a.m.", "12 p.m.", "11 p.m.", "12 a.m."]);
  });

  it("writes odds", () => {
    expect(formatOdds(0.004)).toBe("less than 1 in 100");
    expect(formatOdds(0.0975)).toBe("about 1 in 10");
    expect(formatOdds(0.62)).toBe("about 6 in 10");
  });

  it("writes changes", () => {
    expect(formatChange({ minutes: -842, percent: -24.8085 })).toBe("Down 24.8% (842 fewer minutes)");
    expect(formatChange({ minutes: 38, percent: null })).toBe("Up 38 minutes");
    expect(formatChange({ minutes: 0, percent: 0 })).toBe("No change");
    expect(formatChange(null)).toBe("Not available");
  });

  it("writes and shifts dates", () => {
    expect(formatMonth("2026-11")).toBe("November 2026");
    expect(formatDate("2026-12-21")).toBe("December 21, 2026");
    expect(shiftMonth("2026-01", -1)).toBe("2025-12");
    expect(shiftMonth("2026-11", -12)).toBe("2025-11");
  });
});

describe("summary sentence", () => {
  const line1: Entity = { ...getEntity("line", "1"), worst_hour: 6 };

  it("names the busiest hour", () => {
    expect(summarySentence(line1, peakHours(line1.heatmap))).toBe("Reported delays on Line 1 most often start between 6 a.m. and 7 a.m.");
    expect(summarySentence(line1, [23])).toContain("between 11 p.m. and 12 a.m.");
  });

  it("names ties instead of picking the first hour", () => {
    expect(peakHours([[0, 2, 1, 2]])).toEqual([1, 3]);
    expect(summarySentence(line1, [2, 22])).toBe("Reported delays on Line 1 most often start in two hours that tie: 2 a.m. and 10 p.m.");
    expect(summarySentence(line1, [2, 5, 22])).toBe("Reported delays on Line 1 have no single busiest hour: 3 hours tie");
    for (const { kind, id } of index) {
      const e = getEntity(kind, id);
      if (e.enough_data) expect(peakHours(e.heatmap), e.name).toContain(e.worst_hour);
    }
  });

  it("says when there is too little data", () => {
    expect(summarySentence({ ...line1, kind: "route" }, [])).toBe(
      "There are not enough reported delays on this route to show a pattern.",
    );
  });
});
