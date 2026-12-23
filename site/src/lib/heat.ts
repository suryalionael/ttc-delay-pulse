/** 0 for none, then five equal steps up to the busiest value. */
export const stepOfMax = (n: number, max: number): number => (n <= 0 ? 0 : Math.ceil((n / max) * 5));

/** 1 to 5: which fifth of the group a value falls in, smallest first. */
export function fifths(values: number[]): (n: number) => number {
  const sorted = [...values].sort((a, b) => a - b);
  return (n) => Math.min(5, 1 + Math.floor((sorted.filter((v) => v < n).length / sorted.length) * 5));
}
