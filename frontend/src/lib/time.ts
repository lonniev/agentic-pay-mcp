/** Remaining lifetime of a unix-second expiry, as m:ss or h:mm:ss. */

export function remainingSeconds(expiresAt: number, nowMs = Date.now()): number {
  return Math.max(0, Math.floor(expiresAt - nowMs / 1000));
}

export function formatCountdown(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const hours = Math.floor(s / 3600);
  const minutes = Math.floor((s % 3600) / 60);
  const seconds = s % 60;
  const mm = String(minutes).padStart(2, "0");
  const ss = String(seconds).padStart(2, "0");
  return hours > 0 ? `${hours}:${mm}:${ss}` : `${minutes}:${ss}`;
}

export function unixToIso(seconds: number | undefined): string {
  if (!seconds) return "";
  return new Date(seconds * 1000).toISOString();
}

export function isPreimageHex(value: string): boolean {
  return /^[0-9a-fA-F]{64}$/.test(value.trim());
}
