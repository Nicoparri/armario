import { existsSync, readFileSync } from 'node:fs';
import app from '../../app.json';
import paquete from '../../package.json';

const base = `${app.expo.experiments.baseUrl}/`;
const html = readFileSync('public/index.html', 'utf8');
const manifest = JSON.parse(readFileSync('public/manifest.json', 'utf8'));

/** Expo no añade el prefijo en estos archivos: aquí se comprueba el escrito a mano. */
describe('prefijo de publicación', () => {
  it('es el mismo en el manifest', () => {
    expect([manifest.id, manifest.start_url, manifest.scope]).toEqual([base, base, base]);
  });

  it('lleva a archivos que existen', () => {
    const enlaces = [...html.matchAll(/(?:href|src)="([^"]+)"/g)].map(([, ruta]) => ruta);
    const iconos = manifest.icons.map((icono: { src: string }) => icono.src);
    const rutas: string[] = [...enlaces, ...iconos];

    expect(rutas.length).toBeGreaterThan(3);
    for (const ruta of rutas) {
      expect(ruta.startsWith(base)).toBe(true);
      expect(existsSync(`public/${ruta.slice(base.length)}`)).toBe(true);
    }
  });
});

it('la versión que muestra la app es la del paquete', () => {
  expect(app.expo.version).toBe(paquete.version);
});
