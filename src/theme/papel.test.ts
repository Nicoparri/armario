/** @jest-environment node */
import { articulo } from '@/catalog/articulos-de-prueba';
import { luminancia } from './color';
import { crearPapel, tonoDe } from './papel';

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
