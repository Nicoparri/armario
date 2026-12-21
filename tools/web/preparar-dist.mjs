// Completa la exportación de Expo: 404.html para las rutas internas y service worker.
// Uso: node tools/web/preparar-dist.mjs [carpeta]
import { copyFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { generateSW } from 'workbox-build';

const dist = process.argv[2] ?? 'dist';

const personales = readdirSync(dist, { recursive: true }).filter((ruta) =>
  /mi-cabeza|medidas\.json|(^|[\\/])privado([\\/]|$)/i.test(ruta),
);
if (personales.length) throw new Error(`Hay archivos personales en ${dist}: ${personales.join(', ')}`);

copyFileSync(join(dist, 'index.html'), join(dist, '404.html'));

const { count, size, warnings } = await generateSW({
  globDirectory: dist,
  globPatterns: ['**/*'],
  // Sin este ajuste Workbox omite `node_modules`, donde Expo deja iconos y fuentes.
  globIgnores: ['404.html', 'metadata.json', 'sw.js'],
  maximumFileSizeToCacheInBytes: 6 * 1024 * 1024,
  dontCacheBustURLsMatching: /_expo\/static\//,
  swDest: join(dist, 'sw.js'),
  navigateFallback: 'index.html',
  cleanupOutdatedCaches: true,
  clientsClaim: true,
  // La versión nueva espera a que la persona la acepte (mensaje SKIP_WAITING).
  skipWaiting: false,
  inlineWorkboxRuntime: true,
  sourcemap: false,
  mode: 'production',
});

if (warnings.length) throw new Error(`Faltarían archivos sin conexión:\n${warnings.join('\n')}`);
console.log(`Service worker: ${count} archivos, ${(size / 1024 / 1024).toFixed(1)} MB`);
