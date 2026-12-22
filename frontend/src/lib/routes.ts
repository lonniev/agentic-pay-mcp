/** Pages a visitor may read, and pages that need a signed-in npub. */

export const PUBLIC_PATHS = ["/", "/welcome", "/signin", "/guide", "/terminology", "/sources", "/prices"] as const;

export const SIGNED_IN_PATHS = [
  "/pending",
  "/receipts",
  "/setup",
  "/nwc",
  "/pairings",
  "/policy",
  "/wallet",
  "/profile",
] as const;

export const ALL_PATHS = [...PUBLIC_PATHS, ...SIGNED_IN_PATHS] as const;

export type PublicPath = (typeof PUBLIC_PATHS)[number];
export type SignedInPath = (typeof SIGNED_IN_PATHS)[number];
