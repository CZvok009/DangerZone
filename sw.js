// DangerZone JMK - Service Worker pro PWA, WebPush notifikace a měření latence
const CACHE_NAME = 'dangerzone-jmk-v27';
const ASSETS_TO_CACHE = [
  './',
  './index.html',
  './styles.css',
  './skins.css',
  './skins.js',
  './cz_boundaries.js',
  './app.js',
  './manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(ASSETS_TO_CACHE);
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      );
    }).then(() => self.clients.claim())
  );
});

// Příjem WebPush zprávy na pozadí s klientskou instrumentací pro měření latence
self.addEventListener('push', (event) => {
  const receivedAt = new Date().toISOString();
  let data = {
    title: 'Bezpečnostní varování JMK',
    body: 'V blízkosti vašeho perimetru došlo k nové bezpečnostní události.',
    incident_id: null,
    perimeter_id: null,
    severity: 'MEDIUM',
    timestamp: null
  };

  if (event.data) {
    try {
      data = event.data.json();
    } catch (e) {
      data.body = event.data.text();
    }
  }

  const options = {
    body: data.body,
    icon: './manifest.json',
    badge: './manifest.json',
    vibrate: data.severity === 'HIGH' ? [200, 100, 200, 100, 200] : [100, 50, 100],
    data: {
      url: data.incident_id ? `./?incident=${data.incident_id}` : './',
      incident_id: data.incident_id,
      perimeter_id: data.perimeter_id
    },
    actions: [
      { action: 'open', title: 'Zobrazit na mapě' },
      { action: 'close', title: 'Zavřít' }
    ]
  };

  // Klientská instrumentace: odeslání potvrzení o doručení (pouze mimo statický GitHub Pages hosting)
  const receiptPromise = self.location.hostname.endsWith('github.io')
    ? Promise.resolve()
    : fetch('/api/v1/geofence/perimeters/receipt', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      incident_id: data.incident_id || 'unknown',
      perimeter_id: data.perimeter_id || null,
      dispatch_timestamp: data.timestamp || null,
      client_received_at: receivedAt
    })
  }).catch((err) => {
    console.debug('[SW Telemetrie] Potvrzení o doručení nelze odeslat:', err);
  });

  event.waitUntil(
    Promise.all([
      self.registration.showNotification(data.title, options),
      receiptPromise
    ])
  );
});

// Kliknutí na notifikaci
self.addEventListener('notificationclick', (event) => {
  event.notification.close();

  if (event.action === 'close') {
    return;
  }

  const targetUrl = event.notification.data && event.notification.data.url ? event.notification.data.url : './';

  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientList) => {
      for (const client of clientList) {
        if (client.url.includes(self.location.origin) && 'focus' in client) {
          return client.focus().then((focused) => {
            if ('navigate' in focused) {
              return focused.navigate(targetUrl);
            }
          });
        }
      }
      if (clients.openWindow) {
        return clients.openWindow(targetUrl);
      }
    })
  );
});
