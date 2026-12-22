// Completa la exportación de Expo: 404.html para las rutas internas y service worker.
// Uso: node tools/web/preparar-dist.mjs [carpeta]
import { copyFileSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { generateSW } from 'workbox-build';

const dist = process.argv[2] ?? 'dist';

// La cabeza y la copia de seguridad, que la lleva dentro, pueden tener cualquier nombre.
const MARCAS = [
  [/\.glb$/i, 'tono_piel'],
  [/\.(json|txt)$/i, 'armario-copia'],
];
const personales = readdirSync(dist, { recursive: true }).filter(
  (ruta) =>
    /mi-cabeza|medidas\.json|(^|[\\/])privado([\\/]|$)/i.test(ruta) ||
    MARCAS.some(([tipo, marca]) => tipo.test(ruta) && readFileSync(join(dist, ruta)).includes(marca)),
);
if (personales.length) throw new Error(`Hay archivos personales en ${dist}: ${personales.join(', ')}`);

// Solo en la web publicada: el servidor de desarrollo necesita `eval`.
const CSP = [
  "default-src 'self'",
  "style-src 'self' 'unsafe-inline'",
  // Las texturas de los modelos importados se leen con direcciones blob: y data:.
  "img-src 'self' blob: data:",
  "connect-src 'self' blob: data:",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
].join('; ');
const indice = join(dist, 'index.html');
const html = readFileSync(indice, 'utf8');
if (!html.includes('<head>')) throw new Error('index.html no tiene <head>');
writeFileSync(
  indice,
  html.replace('<head>', `<head><meta http-equiv="Content-Security-Policy" content="${CSP}" />`),
);

copyFileSync(join(dist, 'index.html'), join(dist, '404.html'));

const { count, size, warnings } = await generateSW({
  globDirectory: dist,
  globPatterns: ['**/*'],
  // Sin este ajuste Workbox omite `node_modules`, donde Expo deja iconos y fuentes.
  globIgnores: ['404.html', 'metadata.json', 'licencias.txt', 'sw.js'],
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
