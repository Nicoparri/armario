import { Box3, PerspectiveCamera, Vector3 } from 'three';

import { encuadrar } from './encuadre';

const figura = new Box3(new Vector3(-0.5, 0, -0.1), new Vector3(0.5, 1.7, 0.1));

/** Esquinas de la caja en coordenadas de pantalla: dentro si están entre -1 y 1. */
function esquinas(caja: Box3, camara: PerspectiveCamera) {
  const { min, max } = caja;
  return [min.x, max.x].flatMap((x) =>
    [min.y, max.y].flatMap((y) =>
      [min.z, max.z].map((z) => new Vector3(x, y, z).project(camara)),
    ),
  );
}

describe('encuadrar', () => {
  it.each([
    ['móvil', 390 / 600],
    ['pantalla ancha', 16 / 9],
  ])('la figura entera cabe en %s y ocupa buena parte', (_caso, aspecto) => {
    const camara = new PerspectiveCamera(35, aspecto);
    const centro = encuadrar(camara, figura);

    expect(centro.toArray()).toEqual([0, 0.85, 0]);
    expect(camara.position.z).toBeGreaterThan(0);

    const puntos = esquinas(figura, camara);
    const extremo = Math.max(...puntos.flatMap(({ x, y }) => [Math.abs(x), Math.abs(y)]));
    expect(extremo).toBeLessThan(1);
    expect(extremo).toBeGreaterThan(0.7);
  });
});
