/** @jest-environment node */
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';

let dist: string;

function escribir(ruta: string, contenido: string | Buffer) {
  mkdirSync(dirname(join(dist, ruta)), { recursive: true });
  writeFileSync(join(dist, ruta), contenido);
}

function preparar() {
  return spawnSync(process.execPath, ['tools/web/preparar-dist.mjs', dist], { encoding: 'utf8' });
}

beforeEach(() => {
  dist = mkdtempSync(join(tmpdir(), 'armario-'));
  escribir('index.html', '<html><head><title>x</title></head></html>');
  escribir('metadata.json', '{}');
});

afterEach(() => rmSync(dist, { recursive: true, force: true }));

describe('preparar-dist', () => {
  it('guarda para uso sin conexión los modelos grandes y los iconos de node_modules', () => {
    escribir('models/grande.glb', Buffer.alloc(3 * 1024 * 1024));
    escribir('assets/node_modules/expo-router/icono.png', 'x');

    expect(preparar().status).toBe(0);

    const sw = readFileSync(join(dist, 'sw.js'), 'utf8');
    const contiene = (texto: string) => [texto, sw.includes(texto)];
    expect(contiene('models/grande.glb')).toEqual(['models/grande.glb', true]);
    expect(contiene('assets/node_modules/expo-router/icono.png')[1]).toBe(true);
    expect(contiene('SKIP_WAITING')[1]).toBe(true);
    expect(contiene('metadata.json')[1]).toBe(false);
    expect(contiene('404.html')[1]).toBe(false);
    expect(contiene('importScripts')[1]).toBe(false);
    expect(existsSync(join(dist, '404.html'))).toBe(true);
  });

  it('impide que la web publicada se conecte a otros sitios', () => {
    expect(preparar().status).toBe(0);
    for (const pagina of ['index.html', '404.html']) {
      const html = readFileSync(join(dist, pagina), 'utf8');
      expect(html).toContain('http-equiv="Content-Security-Policy"');
      expect(html).toContain("default-src 'self'");
      expect(html).not.toContain('unsafe-eval');
    }
  });

  it('falla si un archivo es demasiado grande para guardarse', () => {
    escribir('models/enorme.glb', Buffer.alloc(7 * 1024 * 1024));
    const { status, stderr } = preparar();
    expect(status).not.toBe(0);
    expect(stderr).toContain('enorme.glb');
  });

  it.each([
    ['la cabeza', 'models/mi-cabeza.glb', 'x'],
    ['la cabeza con otro nombre', 'models/otra.glb', '{"extras":{"tono_piel":[1,1,1]}}'],
    ['las medidas', 'medidas.json', '{}'],
    ['una copia de seguridad', 'mis outfits.json', '{"formato":"armario-copia","version":1}'],
  ])('falla si está %s', (_caso, ruta, contenido) => {
    escribir(ruta, contenido);
    const { status, stderr } = preparar();
    expect(status).not.toBe(0);
    expect(stderr).toContain(ruta.split('/').at(-1));
  });
});
