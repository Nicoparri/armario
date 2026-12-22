/** @jest-environment node */
import { PerspectiveCamera } from 'three';

import { Mirador } from './mirador';

function verDesde(mirador: Mirador) {
  const camara = new PerspectiveCamera();
  mirador.avanzar(camara, 1, 1 / 60, true);
  return camara.position;
}

it('la vista se conserva al recuperar el lienzo y vuelve al inicio solo cuando se pide', () => {
  const mirador = new Mirador();
  const inicial = verDesde(mirador).clone();
  mirador.girar(0.3, 0);
  const girada = verDesde(mirador).clone();
  expect(girada.distanceTo(inicial)).toBeGreaterThan(0.1);

  mirador.atender(0);
  expect(verDesde(mirador).distanceTo(girada)).toBeCloseTo(0);
  mirador.atender(1);
  expect(verDesde(mirador).distanceTo(inicial)).toBeCloseTo(0);
  mirador.girar(0.3, 0);
  mirador.atender(1);
  expect(verDesde(mirador).distanceTo(inicial)).toBeGreaterThan(0.1);
});
