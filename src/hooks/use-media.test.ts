/** @jest-environment node */
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

import { PANTALLA_ANCHA } from './use-media';

it('todas las hojas de estilo cambian de reparto con la misma condición que el código', () => {
  const hojas = readdirSync('src', { recursive: true, encoding: 'utf8' }).filter((r) => r.endsWith('.css'));
  const condiciones = hojas.flatMap((ruta) =>
    [...readFileSync(join('src', ruta), 'utf8').matchAll(/@media ([^{]*width[^{]*) \{/g)].map(
      ([, condicion]) => condicion,
    ),
  );
  expect(condiciones.length).toBeGreaterThan(5);
  expect(new Set(condiciones)).toEqual(new Set([PANTALLA_ANCHA]));
});
