/** @jest-environment node */
import { aLuz, aPantalla } from './tono';

const PASOS = [0, 1, 8, 40, 128, 200, 235, 250, 254, 255];
/** De 0 a 255 en pantalla a lineal, como al leer una textura sRGB. */
const lineal = (nivel: number) => {
  const x = nivel / 255;
  return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
};
const nivel = (x: number) =>
  Math.round(255 * (x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055));

it('una foto sale igual que entró', () => {
  for (const gris of PASOS) {
    const color = [lineal(gris), lineal(gris), lineal(gris)] as const;
    expect(aPantalla(aLuz(color)).map(nivel)).toEqual([gris, gris, gris]);
  }
  for (const [r, g, b] of [[200, 120, 60], [30, 60, 140], [250, 240, 210], [12, 3, 0]]) {
    const vuelta = aPantalla(aLuz([lineal(r), lineal(g), lineal(b)])).map(nivel);
    expect(vuelta).toEqual([r, g, b]);
  }
});

it('la luz que se recupera es la que había, también en lo casi quemado', () => {
  for (const luz of [[0.02, 0.05, 0.3], [0.4, 0.3, 0.2], [1.8, 1.2, 0.9], [6, 5, 4]] as const) {
    const vuelta = aLuz(aPantalla(luz));
    vuelta.forEach((x, i) => expect(x / luz[i]).toBeCloseTo(1, 4));
  }
});

it('un color que la curva no puede dar no sale negativo', () => {
  expect(Math.min(...aLuz([1, 0.05, 0]))).toBeGreaterThanOrEqual(0);
});
