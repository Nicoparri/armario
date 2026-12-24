/** @jest-environment node */
import { PerspectiveCamera, Vector3 } from 'three';

import {
  acercar,
  colocarCamara,
  desplazar,
  enfocar,
  girar,
  limitar,
  mirarZona,
  SIN_MARGENES,
  suavizar,
  ventanaDe,
  vistaInicial,
  volver,
  ZONAS,
  type Encuadre,
  type Vista,
} from './orbita';

const movil: Encuadre = { suelo: 0, alto: 1.8, ancho: 1.2, aspecto: 390 / 560 };
const ancho: Encuadre = { ...movil, aspecto: 16 / 9 };

/** Sin nada que tape el lienzo: la ventana es todo él. */
function mirar(vista: Vista, encuadre: Encuadre) {
  const camara = new PerspectiveCamera();
  const lienzo = { ancho: 1000 * encuadre.aspecto, alto: 1000 };
  colocarCamara(camara, vista, encuadre, lienzo, ventanaDe(lienzo, SIN_MARGENES));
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

it('con paneles encima, el avatar se ve igual de grande y en el centro de lo que queda libre', () => {
  const lienzo = { ancho: 390, alto: 844 };
  const margenes = { arriba: 44, derecha: 0, abajo: 300, izquierda: 60 };
  const ventana = ventanaDe(lienzo, margenes);
  expect(ventana).toEqual({ x: 225, y: 294, ancho: 330, alto: 500 });
  const encuadre = { ...movil, aspecto: 330 / 500 };
  const vista = { ...vistaInicial(encuadre), polar: Math.PI / 2 };
  const camara = new PerspectiveCamera();
  colocarCamara(camara, vista, encuadre, lienzo, ventana);
  const enPixeles = (y: number) => {
    const punto = enPantalla(0, y, camara);
    return { x: ((punto.x + 1) / 2) * 390, y: ((1 - punto.y) / 2) * 844 };
  };
  expect(enPixeles(0.9).x).toBeCloseTo(225);
  expect(enPixeles(0.9).y).toBeCloseTo(294);
  // Lo mismo que mide en un lienzo que solo fuera la ventana.
  const solo = mirar(vista, encuadre);
  const alto = (enPantalla(0, 1.8, solo).y - enPantalla(0, 0, solo).y) * 250;
  expect(enPixeles(0).y - enPixeles(1.8).y).toBeCloseTo(alto);
});

it('un panel que casi lo tapa todo no deja el avatar diminuto', () => {
  const ventana = ventanaDe({ ancho: 400, alto: 800 }, { ...SIN_MARGENES, arriba: 40, abajo: 700 });
  expect(ventana.alto).toBe(320);
  expect(ventana.y).toBe(200);
});

it('lejos abre el ángulo en vez de salirse del sitio, y se ve lo mismo', () => {
  const estrecho = { ...movil, ancho: 2.4 };
  const camara = mirar({ ...vistaInicial(estrecho), polar: Math.PI / 2 }, estrecho);
  expect(camara.position.z).toBeLessThan(5);
  expect(enPantalla(1.2, 0.9, camara).x).toBeGreaterThan(0.9);
  expect(enPantalla(1.2, 0.9, camara).x).toBeLessThan(1);
});

it.each(['cabeza', 'torso', 'piernas', 'pies'] as const)('al mirar %s llena la ventana', (zona) => {
  for (const encuadre of [movil, ancho]) {
    const inicial = { ...vistaInicial(encuadre), azimut: 0.7 };
    const vista = limitar(mirarZona(inicial, zona, encuadre), encuadre);
    expect(vista.azimut).toBe(0.7);
    const camara = mirar({ ...vista, azimut: 0 }, encuadre);
    const altura = ZONAS[zona].centro * encuadre.alto;
    expect(Math.abs(enPantalla(0, altura, camara).y)).toBeLessThan(0.2);
    const medio = (ZONAS[zona].alto / 2) * encuadre.alto;
    expect(enPantalla(0, altura + medio, camara).y).toBeLessThan(1);
    expect(vista.zoom).toBeGreaterThan(1.4);
  }
});

it('suavizar llega a la vista deseada en menos de un segundo y se para', () => {
  const deseada = girar(vistaInicial(movil), 0.5, 0.2);
  let actual = vistaInicial(movil);
  let fotogramas = 0;
  while (actual !== deseada && fotogramas < 200) {
    actual = suavizar(actual, deseada, 1 / 60, { ritmo: 14, tolerancia: 5e-4 });
    fotogramas += 1;
  }
  expect(fotogramas).toBeLessThan(60);
});
