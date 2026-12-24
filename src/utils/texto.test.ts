/** @jest-environment node */
import { enUnaLinea, recortar } from './texto';

describe('recortar', () => {
  it('no toca lo que cabe y no deja un espacio al final', () => {
    expect(recortar('Paseo', 5)).toBe('Paseo');
    expect(recortar('Cena de gala', 5)).toBe('Cena');
    expect(recortar('Cena', 0)).toBe('');
  });

  it.each([
    ['un emoji', 'Playa 🏖️', 7],
    ['una familia', 'Playa 👨‍👩‍👧', 10],
    ['una bandera', 'Playa 🇪🇸', 8],
    ['una letra con la tilde aparte', 'Playa e\u0301', 7],
  ])('no parte %s', (_caso, texto, largo) => {
    expect(recortar(texto, largo)).toBe('Playa');
    expect(recortar(texto, texto.length)).toBe(texto);
  });
});

it('deja un texto en una línea y sin espacios de más', () => {
  expect(enUnaLinea('  Viernes \n\t tarde ', 40)).toBe('Viernes tarde');
  expect(enUnaLinea(' \n ', 40)).toBe('');
  expect(enUnaLinea('Viernes   tarde', 8)).toBe('Viernes');
});
