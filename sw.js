// Nom de cache mis à jour automatiquement par scripts/build.py
const CACHE_NAME = "pharmacie-para-202ea4285d";

const APP_SHELL = [
  "./",
  "./index.html",
  "./style.css",
  "./app.js",
  "./manifest.json",
  "./data/medicaments.min.json",
  "./data/meta.json",
  "./aliments.csv",
  "./symptomes.csv",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./images/tab-medicaments.png",
  "./images/tab-aliments.png",
  "./images/tab-symptomes.png",
  "./images/aliments-banner.jpg"
];

// Installation : met en cache l'interface et toutes les données pour
// un fonctionnement immédiat hors connexion dès la 1re visite.
self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(APP_SHELL))
  );
});

// Permet à l'utilisateur d'activer immédiatement une mise à jour via le bandeau
self.addEventListener("message", event => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

// Activation : supprime tous les anciens caches
self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    )
  );
  self.clients.claim();
});

// Stratégie :
// - Données (.json / .csv) : Stale-While-Revalidate (ouverture instantanée + MAJ en fond)
// - Interface (HTML/CSS/JS/images) : Cache-First avec secours réseau
self.addEventListener("fetch", event => {
  if (event.request.method !== "GET") return;

  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  const isDataAsset =
    url.pathname.endsWith(".csv") ||
    url.pathname.endsWith("/medicaments.min.json") ||
    url.pathname.endsWith("/meta.json");

  if (isDataAsset) {
    event.respondWith(
      caches.open(CACHE_NAME).then(cache =>
        cache.match(event.request).then(cached => {
          const networkPromise = fetch(event.request)
            .then(response => {
              if (response && response.ok) {
                cache.put(event.request, response.clone());
              }
              return response;
            })
            .catch(() => cached || new Response("", { status: 503, statusText: "Offline" }));

          return cached || networkPromise;
        })
      )
    );
    return;
  }

  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;
      return fetch(event.request).then(response => {
        if (response && response.ok) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
        }
        return response;
      });
    })
  );
});
