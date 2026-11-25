/** Live updates: one background check ("has anything changed?") per open
 * screen, every LIVE_INTERVAL_MS while the page is visible and again the
 * moment the user comes back to it. When the server's data version changes,
 * a "hdmc:live" event tells every screen to quietly reload its data.
 * See backend/app/core/live.py. */
export const LIVE_EVENT = "hdmc:live";
export const LIVE_INTERVAL_MS = 20_000;

export type LiveDetail = { unread_count: number; changed: boolean };
