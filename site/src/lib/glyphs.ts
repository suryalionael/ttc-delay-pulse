// Giant letters built from grid cells. "#" is a full cell; the four letters are
// half cells: r fills lower right, l lower left, R upper right, L upper left.
const O = "r###l #...# #...# #...# #...# #...# R###L";
const FONT: Record<string, string> = {
  "0": O,
  "1": "r#. ##. .#. .#. .#. .#. ###",
  "2": "r###l #...# ....# r###L #.... #.... #####",
  "3": "r###l #...# ....# .#### ....# #...# R###L",
  "4": "#...# #...# #...# R#### ....# ....# ....#",
  "5": "##### #.... #.... ####l ....# #...# R###L",
  "6": "r###l #...# #.... ####l #...# #...# R###L",
  "7": "##### ....# ....# ...rL ..rL. ..#.. ..#..",
  "8": "r###l #...# #...# ##### #...# #...# R###L",
  "9": "r###l #...# #...# R#### ....# #...# R###L",
  A: "r###l #...# #...# ##### #...# #...# #...#",
  B: "####l #...# #...# ##### #...# #...# ####L",
  C: "r###l #...# #.... #.... #.... #...# R###L",
  D: "####l #...# #...# #...# #...# #...# ####L",
  E: "##### #.... #.... ####. #.... #.... #####",
  F: "##### #.... #.... ####. #.... #.... #....",
  G: "r###l #...# #.... #.### #...# #...# R###L",
  H: "#...# #...# #...# ##### #...# #...# #...#",
  I: "# # # # # # #",
  J: "....# ....# ....# ....# ....# #...# R###L",
  K: "#..rL #.rL. #rL.. ##... #Rl.. #.Rl. #..Rl",
  L: "#.... #.... #.... #.... #.... #.... #####",
  M: "#l.r# #R#L# #.#.# #...# #...# #...# #...#",
  N: "#l..# #Rl.# #.Rl# #..R# #...# #...# #...#",
  O,
  P: "####l #...# #...# ####L #.... #.... #....",
  Q: "r###l #...# #...# #...# #...# #.Rl# R####",
  R: "####l #...# #...# ####L #Rl.. #.Rl. #..Rl",
  S: "r###l #...# #.... R###l ....# #...# R###L",
  T: "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
  U: "#...# #...# #...# #...# #...# #...# R###L",
  V: "#...# #...# #...# #...# Rl.rL .R#L. ..#..",
  W: "#...# #...# #...# #...# #.#.# #r#l# #L.R#",
  X: "#...# Rl.rL .R#L. ..#.. .r#l. rL.Rl #...#",
  Y: "#...# #...# Rl.rL .R#L. ..#.. ..#.. ..#..",
  Z: "##### ...rL ..rL. .rL.. rL... #.... #####",
  "-": "... ... ... ### ... ... ...",
  "'": "# # . . . . .",
};
const SHAPE: Record<string, string> = {
  "#": "h1v1h-1z",
  r: "m1 0v1h-1z",
  l: "v1h1z",
  R: "h1v1z",
  L: "h1l-1 1z",
};
const HEIGHT = 7;
const LEADING = 9;
const SPACE = 2;
const SCALES = [1, 1 / 2, 1 / 3, 1 / 4, 1 / 5, 1 / 6, 1 / 7, 1 / 8, 1 / 10];

const rowsOf = (char: string) => (FONT[char] ?? "").split(" ");
const known = (text: string) => [...text.toUpperCase()].filter((c) => c in FONT).join("");
const widthOf = (word: string) =>
  [...word].reduce((sum, c) => sum + (rowsOf(c)[0]?.length ?? 0) + 1, -1);

function wrap(words: string[], columns: number): string[][] | null {
  const lines: string[][] = [];
  let used = 0;
  for (const word of words) {
    const width = widthOf(word);
    if (width > columns) return null;
    if (lines.length && used + SPACE + 1 + width <= columns) {
      lines.at(-1)?.push(word);
      used += SPACE + 1 + width;
    } else {
      lines.push([word]);
      used = width;
    }
  }
  return lines;
}

export interface Drawing {
  columns: number;
  rows: number;
  /** Size of one letter cell, in grid units. */
  scale: number;
  cells: string[];
}

/** Fits text into a box measured in grid units, using the biggest cell that works. */
export function draw(text: string, width: number, height: number): Drawing {
  const words = text.replace(/-/g, "- ").split(/\s+/).map(known).filter(Boolean);
  for (const scale of SCALES) {
    const lines = wrap(words, Math.floor(width / scale + 1e-9));
    if (!lines) continue;
    const rows = (lines.length - 1) * LEADING + HEIGHT;
    if (rows * scale > height && scale !== SCALES.at(-1)) continue;
    const cells: string[] = [];
    let columns = 0;
    lines.forEach((line, n) => {
      let x = 0;
      for (const word of line) {
        for (const char of word) {
          const glyph = rowsOf(char);
          glyph.forEach((row, y) =>
            [...row].forEach((cell, i) => {
              if (SHAPE[cell]) cells.push(`M${x + i} ${n * LEADING + y}${SHAPE[cell]}`);
            }),
          );
          x += (glyph[0]?.length ?? 0) + 1;
        }
        columns = Math.max(columns, x - 1);
        x += SPACE;
      }
    });
    return { columns, rows, scale, cells };
  }
  return { columns: 1, rows: 1, scale: 1, cells: [] };
}

/** `animate` gives each cell its own path so the letters can assemble cell by cell. */
export function svg(text: string, width: number, height: number, className: string, animate = false): string {
  const d = draw(text, width, height);
  const paths = animate
    ? d.cells.map((c, i) => `<path stroke-width="0.06" d="${c}" style="--i:${(i / d.cells.length).toFixed(2)}"/>`).join("")
    : `<path d="${d.cells.join("")}"/>`;
  return `<svg class="${className}" viewBox="0 0 ${d.columns} ${d.rows}" style="--w:${+(d.columns * d.scale).toFixed(3)}" aria-hidden="true" focusable="false">${paths}</svg>`;
}
