import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { beforeAll, describe, expect, it } from "vitest";
import { getEntity, index } from "../src/lib/data";
import { formatNumber } from "../src/lib/format";
import { entityUrl } from "../src/lib/search";

const pages = new Map<string, string>();
const page = (path: string) => pages.get(`${path}.html`.replace(/^\//, "")) ?? "";
const text = (html: string) =>
  html.replace(/<(script|style)[\s\S]*?<\/\1>/g, " ").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

beforeAll(() => {
  execFileSync("npx", ["astro", "build"], { stdio: "pipe" });
  for (const file of readdirSync("dist", { recursive: true, encoding: "utf-8" })) {
    if (file.endsWith(".html")) pages.set(file, readFileSync(`dist/${file}`, "utf-8"));
  }
}, 180_000);

describe("built pages", () => {
  it("has a page for every item", () => {
    expect(index.filter((item) => !page(entityUrl(item)))).toEqual([]);
    expect(pages.size).toBe(index.length + 3);
  });

  it("gives every page one h1, a unique title, a description and a canonical link", () => {
    const titles = new Set<string>();
    for (const [file, html] of pages) {
      expect(html.match(/<h1[\s>]/g), file).toHaveLength(1);
      expect(html, file).toMatch(/<meta name="description" content="[^"]{20,}"/);
      expect(html, file).toMatch(/<link rel="canonical" href="https:\/\/[^"]+"/);
      expect(html.match(/rel="canonical" href="([^"]+)"/)?.[1], file).not.toContain(".html");
      titles.add(html.match(/<title>(.*?)<\/title>/)?.[1] ?? "");
    }
    expect(titles.size).toBe(pages.size);
  });

  it("never claims to be live or certain", () => {
    for (const [file, html] of pages) {
      const words = text(html).replace("not a live tracker", "");
      expect(words, file).not.toMatch(/\blive\b|\breal[- ]time\b|your trip will be late/i);
      expect(words, file).not.toMatch(/undefined|NaN|\[object/);
    }
  });

  it("keeps a space between words and links or bold text", () => {
    for (const [file, html] of pages) {
      expect(html.match(/[a-z.,]<(?:a|strong)[ >][^<]*/gi), file).toBeNull();
    }
  });

  it("has no broken internal links and loads nothing from other sites", () => {
    for (const [file, html] of pages) {
      for (const [, href = ""] of html.matchAll(/<a [^>]*href="(\/[^"#]*)/g)) {
        expect(href === "/" || Boolean(page(href)), `${file} links to ${href}`).toBe(true);
      }
      for (const [, src = ""] of html.matchAll(/<(?:script|img|link rel="(?:stylesheet|icon)")[^>]*(?:src|href)="([^"]+)"/g)) {
        expect(src, file).toMatch(/^\//);
        expect(existsSync(`dist${src}`), `${file} loads ${src}`).toBe(true);
      }
    }
  });

  it("shows charts and causes only when there is enough data, and odds only for lines and routes", () => {
    for (const item of index) {
      const entity = getEntity(item.kind, item.id);
      const html = page(entityUrl(item));
      expect(html.includes("When delays start"), item.name).toBe(entity.enough_data);
      expect(html.includes("What causes them"), item.name).toBe(entity.enough_data);
      expect(html.includes("not enough reported delays"), item.name).toBe(!entity.enough_data);
      expect(html.includes("In a typical service hour"), item.name).toBe(item.kind !== "station");
    }
  });

  it.each([["line", "1"], ["station", "finch"], ["route", "52"]] as const)("shows the JSON numbers on %s %s", (kind, id) => {
    const entity = getEntity(kind, id);
    const html = page(entityUrl({ kind, id }));
    for (const n of [entity.delays, entity.minutes, entity.incidents]) {
      expect(html).toContain(`>${formatNumber(n)}</dd>`);
    }
    const cells = [...html.matchAll(/<td class="l\d"[^>]*>(\d+)<\/td>/g)].map((m) => Number(m[1]));
    const inPageOrder = (entity.heatmap ?? []).flatMap((row) => [...row.slice(5), ...row.slice(0, 5)]);
    expect(cells).toEqual(inPageOrder);
  });
});
