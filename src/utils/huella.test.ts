/** @jest-environment node */
import { huellaDe } from './huella';

const de = (...bytes: number[]) => huellaDe(new Uint8Array(bytes).buffer);

it('es la misma para los mismos datos y otra si cambia un byte, el orden o el tamaño', () => {
  expect(de(1, 2, 3)).toBe(de(1, 2, 3));
  const distintas = [de(), de(0), de(0, 0), de(1, 2, 3), de(1, 2, 4), de(3, 2, 1), de(1, 2, 3, 0)];
  expect(new Set(distintas).size).toBe(distintas.length);
});

it('coincide con los valores publicados de FNV-1a', () => {
  const texto = (valor: string) => huellaDe(new TextEncoder().encode(valor).buffer);
  expect(texto('')).toBe(`0-${(0x811c9dc5).toString(36)}`);
  expect(texto('a')).toBe(`1-${(0xe40c292c).toString(36)}`);
  expect(texto('foobar')).toBe(`6-${(0xbf9cf968).toString(36)}`);
});
