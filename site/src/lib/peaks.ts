/** Every hour that shares the highest total across the week. Usually one, sometimes a tie. */
export function peakHours(heatmap: number[][] | null): number[] {
  if (!heatmap) return [];
  const totals = Array.from({ length: 24 }, (_, h) => heatmap.reduce((sum, row) => sum + (row[h] ?? 0), 0));
  const most = Math.max(...totals);
  return most > 0 ? totals.flatMap((n, h) => (n === most ? [h] : [])) : [];
}
