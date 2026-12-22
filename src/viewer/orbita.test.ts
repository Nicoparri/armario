/** @jest-environment node */
import { PerspectiveCamera, Vector3 } from 'three';

import {
  acercar,
  colocarCamara,
  desplazar,
  enfocar,
  girar,
  limitar,
  suavizar,
  vistaInicial,
  volver,
  type Encuadre,
  type Vista,
} from './orbita';

const movil: Encuadre = { suelo: 0, alto: 1.8, ancho: 1.2, aspecto: 390 / 560 };
const ancho: Encuadre = { ...movil, aspecto: 16 / 9 };

function mirar(vista: Vista, encuadre: Encuadre) {
  const camara = new PerspectiveCamera();
  colocarCamara(camara, vista, encuadre);
  return camara;
}
const enPantalla = (x: number, y: number, camara: PerspectiveCamera) =>
  new Vector3(x, y, 0).project(camara);

it.each([
  ['móvil', movil],
  ['pantalla ancha', ancho],
])('de inicio el avatar cabe entero en %s, de frente y aprovechando el sitio', (_caso, encuadre) => {
  const camara = mirar(vistaInicial(encuadre), encuadre);
  expect(camara.position.z).toBeGreaterThan(0);
  const puntos = [-0.6, 0.6].flatMap((x) => [0, 1.8].map((y) => enPantalla(x, y, camara)));
  const extremo = Math.max(...puntos.flatMap(({ x, y }) => [Math.abs(x), Math.abs(y)]));
  expect(extremo).toBeLessThan(1);
  expect(extremo).toBeGreaterThan(0.85);
});

it('la cámara nunca entra en el cuerpo ni baja del suelo', () => {
  for (const encuadre of [movil, ancho]) {
    for (const zoom of [0.01, 1, 3, 100]) {
      for (const polar of [-1, 0.5, 1.5, 4]) {
        for (const altura of [-5, 0.9, 9]) {
          const { position } = mirar(limitar({ azimut: 1, polar, zoom, altura }, encuadre), encuadre);
          expect(position.y).toBeGreaterThan(0.05);
          expect(Math.hypot(position.x, position.z)).toBeGreaterThan(0.5);
        }
      }
    }
  }
});

it('al acercar, el punto señalado se queda donde estaba', () => {
  const inicial = { ...vistaInicial(movil), polar: Math.PI / 2 };
  const puntero = enPantalla(0, 1.5, mirar(inicial, movil)).y;
  const cerca = acercar(inicial, 2.5, puntero, movil);
  expect(cerca.zoom).toBeCloseTo(2.5);
  expect(limitar(cerca, movil)).toEqual(cerca);
  expect(enPantalla(0, 1.5, mirar(cerca, movil)).y).toBeCloseTo(puntero, 5);
});

it('al alejar del todo vuelve a quedar centrado', () => {
  const cerca = limitar({ ...vistaInicial(movil), zoom: 4, altura: 1.6 }, movil);
  expect(cerca.altura).toBeGreaterThan(1.5);
  expect(limitar({ ...cerca, zoom: 1 }, movil).altura).toBeCloseTo(0.9);
});

it('enfocar deja en el centro la altura señalada', () => {
  const inicial = { ...vistaInicial(movil), polar: Math.PI / 2 };
  const puntero = enPantalla(0, 1.3, mirar(inicial, movil)).y;
  const vista = limitar(enfocar(inicial, 3, puntero, movil), movil);
  expect(enPantalla(0, 1.3, mirar(vista, movil)).y).toBeCloseTo(0, 5);
});

it('desplazar hace que el punto tocado siga al dedo', () => {
  const vista = { ...vistaInicial(movil), polar: Math.PI / 2, zoom: 3 };
  const antes = enPantalla(0, 1, mirar(vista, movil)).y;
  const despues = enPantalla(0, 1, mirar(desplazar(vista, 0.1, movil), movil)).y;
  expect(antes - despues).toBeCloseTo(0.2, 5);
});

it('volver deja la vista inicial sin deshacer las vueltas dadas', () => {
  const girada = girar(vistaInicial(movil), -2.6, 0.1);
  const { azimut, ...resto } = volver(girada, movil);
  expect(azimut).toBeCloseTo(4 * Math.PI);
  expect(resto).toEqual({ polar: expect.any(Number), zoom: 1, altura: 0.9 });
});

it('suavizar llega a la vista deseada en menos de un segundo y se para', () => {
  const deseada = girar(vistaInicial(movil), 0.5, 0.2);
  let actual = vistaInicial(movil);
  let fotogramas = 0;
  while (actual !== deseada && fotogramas < 200) {
    actual = suavizar(actual, deseada, 1 / 60);
    fotogramas += 1;
  }
  expect(fotogramas).toBeLessThan(60);
});
