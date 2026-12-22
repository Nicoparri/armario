/** @jest-environment node */
import { articulo } from '@/catalog/articulos-de-prueba';
import { crearPapel, oklch, tonoDe } from './papel';

const luminancia = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const canal = parseInt(hex.slice(i, i + 2), 16) / 255;
    return canal <= 0.04045 ? canal / 12.92 : ((canal + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

it('convierte de OKLCH a sRGB', () => {
  expect(oklch(1, 0, 0)).toBe('#ffffff');
  expect(oklch(0, 0, 0)).toBe('#000000');
  expect(oklch(0.628, 0.2577, 29.23)).toBe('#ff0000');
});

describe('tonoDe', () => {
  const camiseta = articulo('camiseta', 'camiseta', { colors: ['negro', 'rojo'] });
  const zapatillas = articulo('zapatillas', 'zapatillas', { colors: ['blanco', 'verde'] });

  it('usa el primer color con tono de lo que más se ve', () => {
    expect(tonoDe([zapatillas, camiseta])).toBe('rojo');
    expect(tonoDe([zapatillas])).toBe('verde');
  });

  it('no hay tono sin ropa o con ropa neutra', () => {
    expect(tonoDe([])).toBeNull();
    expect(tonoDe([articulo('abrigo', 'abrigo', { colors: ['gris', 'negro'] })])).toBeNull();
  });
});

it('todos los tonos son igual de claros, para que la ropa se lea sobre cualquiera', () => {
  for (const oscuro of [false, true]) {
    for (const capa of ['centro', 'borde', 'ficha'] as const) {
      const claridades = ([null, 'rojo', 'amarillo', 'azul', 'morado'] as const).map((tono) =>
        luminancia(crearPapel(tono, oscuro)[capa]),
      );
      expect(Math.max(...claridades) / Math.min(...claridades)).toBeLessThan(1.2);
    }
  }
});
