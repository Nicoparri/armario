/** @jest-environment node */
import { articulo } from './articulos-de-prueba';
import { alternarOpcion, filtrar, hayFiltros, opcionesDe, SIN_FILTROS } from './filtros';

const ROPA = [
  articulo('camiseta', 'camiseta', { colors: ['negro', 'rojo'], occasions: ['deporte'] }),
  articulo('camisa', 'camisa', { colors: ['blanco'], occasions: ['formal', 'trabajo'] }),
  articulo('abrigo', 'abrigo', { colors: ['negro'], seasons: ['invierno', 'otono'] }),
];
const ids = (filtros: Partial<typeof SIN_FILTROS>) =>
  filtrar(ROPA, { ...SIN_FILTROS, ...filtros }).map(({ id }) => id);

describe('filtrar', () => {
  it('sin filtros devuelve todo', () => {
    expect(ids({})).toEqual(['camiseta', 'camisa', 'abrigo']);
  });

  it('suma las opciones de un mismo filtro', () => {
    expect(ids({ category: ['camiseta', 'abrigo'] })).toEqual(['camiseta', 'abrigo']);
    expect(ids({ colors: ['rojo', 'blanco'] })).toEqual(['camiseta', 'camisa']);
  });

  it('cruza los filtros entre sí', () => {
    expect(ids({ colors: ['negro'], seasons: ['invierno'] })).toEqual(['abrigo']);
    expect(ids({ colors: ['blanco'], seasons: ['invierno'] })).toEqual([]);
    expect(ids({ colors: ['negro', 'blanco'], occasions: ['trabajo'] })).toEqual(['camisa']);
  });
});

describe('opciones', () => {
  it('ofrece solo las que tiene algún artículo, en el orden de los tipos', () => {
    expect(opcionesDe(ROPA, 'colors')).toEqual(['negro', 'blanco', 'rojo']);
    expect(opcionesDe(ROPA, 'seasons')).toEqual(['verano', 'otono', 'invierno']);
  });

  it('se marcan y se desmarcan sin tocar las demás', () => {
    const una = alternarOpcion(SIN_FILTROS, 'colors', 'negro');
    const dos = alternarOpcion(una, 'colors', 'rojo');
    expect(dos.colors).toEqual(['negro', 'rojo']);
    expect(alternarOpcion(dos, 'colors', 'negro').colors).toEqual(['rojo']);
    expect(hayFiltros(una)).toBe(true);
    expect(hayFiltros(SIN_FILTROS)).toBe(false);
  });
});
