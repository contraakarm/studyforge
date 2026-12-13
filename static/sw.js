/* ThreeStudy · created by cont — installable app shell. Network only: no offline cache, so the app is never out of date. */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
