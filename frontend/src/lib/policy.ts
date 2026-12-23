/** Policy labels and the compact summary shown on Pairings. */

export const SATS_PRESETS = [1000, 10_000, 100_000] as const;
export const WAIT_PRESETS = [30, 60, 120, 300] as const;
export const MIN_WAIT = 10;
export const MAX_WAIT = 600;
export const DEFAULT_WAIT = 120;

export function formatSatsPreset(value: number): string {
  if (value >= 1000 && value % 1000 === 0) return `${value / 1000}k`;
  return String(value);
}

export function formatPolicySummary(sats: number, hour: number, wait: number): string {
  return `≤ ${sats.toLocaleString("en-US")} sats/req · ${hour}/hr · ${wait}s`;
}

export function dateStartUnix(isoDate: string): number | undefined {
  if (!isoDate) return undefined;
  const ms = Date.parse(`${isoDate}T00:00:00.000Z`);
  return Number.isFinite(ms) ? Math.floor(ms / 1000) : undefined;
}

export function dateEndUnix(isoDate: string): number | undefined {
  if (!isoDate) return undefined;
  const ms = Date.parse(`${isoDate}T23:59:59.999Z`);
  return Number.isFinite(ms) ? Math.floor(ms / 1000) : undefined;
}
