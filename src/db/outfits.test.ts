/** @jest-environment node */
import {
  filtrarOutfits,
  LARGO_NOMBRE,
  limpiarNombre,
  nombreDuplicado,
  ordenar,
  SIN_FILTRO,
} from './outfits';
import { outfit } from './outfits-de-prueba';

it('limpia el nombre de un outfit', () => {
  expect(limpiarNombre('  Viernes   tarde ')).toBe('Viernes tarde');
  expect(limpiarNombre('   ')).toBe('');
  expect(limpiarNombre('a'.repeat(60))).toHaveLength(LARGO_NOMBRE);
});

describe('nombreDuplicado', () => {
  it('numera las copias a partir de la segunda', () => {
    expect(nombreDuplicado('Paseo', ['Paseo'])).toBe('Paseo (copia)');
    expect(nombreDuplicado('Paseo', ['Paseo', 'Paseo (copia)'])).toBe('Paseo (copia 2)');
    const usados = ['Paseo', 'Paseo (copia)', 'Paseo (copia 2)', 'Paseo (copia 3)'];
    expect(nombreDuplicado('Paseo', usados)).toBe('Paseo (copia 4)');
  });

  it('duplicar una copia da la siguiente', () => {
    const usados = ['Paseo', 'Paseo (copia)'];
    expect(nombreDuplicado('Paseo (copia)', usados)).toBe('Paseo (copia 2)');
    expect(nombreDuplicado('Paseo (copia 2)', [...usados, 'Paseo (copia 2)'])).toBe(
      'Paseo (copia 3)',
    );
  });

  it('recorta el nombre, nunca el final', () => {
    const largo = 'a'.repeat(LARGO_NOMBRE);
    const uno = nombreDuplicado(largo, [largo]);
    const dos = nombreDuplicado(largo, [largo, uno]);
    expect(uno).toBe(`${'a'.repeat(32)} (copia)`);
    expect(dos).toBe(`${'a'.repeat(30)} (copia 2)`);
    expect([uno.length, dos.length]).toEqual([LARGO_NOMBRE, LARGO_NOMBRE]);
  });

  it('al recortar no deja un emoji partido ni un espacio de más', () => {
    expect(nombreDuplicado(`${'a'.repeat(31)}🎄 en casa`, [])).toBe(`${'a'.repeat(31)} (copia)`);
    expect(nombreDuplicado(`${'a'.repeat(31)} y algo más`, [])).toBe(`${'a'.repeat(31)} (copia)`);
  });

  it('solo reconoce como copia el final exacto', () => {
    expect(nombreDuplicado('(copia)', [])).toBe('(copia) (copia)');
    expect(nombreDuplicado('Paseo (copia vieja)', [])).toBe('Paseo (copia vieja) (copia)');
  });
});

it('ordena con los favoritos delante y, en cada grupo, del más nuevo al más antiguo', () => {
  const lista = [
    outfit('a', { creado: '2026-01-01T10:00:00.000Z', favorito: true }),
    outfit('b', { creado: '2026-01-04T10:00:00.000Z' }),
    outfit('c', { creado: '2026-01-03T10:00:00.000Z', favorito: true }),
    outfit('d', { creado: '2026-01-02T10:00:00.000Z' }),
  ];
  expect(ordenar(lista).map(({ id }) => id)).toEqual(['c', 'a', 'b', 'd']);
  expect(lista.map(({ id }) => id)).toEqual(['a', 'b', 'c', 'd']);
});

describe('filtrarOutfits', () => {
  const lista = [
    outfit('a', { favorito: true, etiquetas: ['Verano', 'playa'] }),
    outfit('b', { etiquetas: ['verano'] }),
    outfit('c', { favorito: true }),
  ];
  const ids = (filtro: Partial<typeof SIN_FILTRO>) =>
    filtrarOutfits(lista, { ...SIN_FILTRO, ...filtro }).map(({ id }) => id);

  it('sin filtro devuelve todos', () => {
    expect(ids({})).toEqual(['a', 'b', 'c']);
  });

  it('con varias etiquetas, los que las llevan todas', () => {
    expect(ids({ etiquetas: ['VERANO'] })).toEqual(['a', 'b']);
    expect(ids({ etiquetas: ['verano', 'playa'] })).toEqual(['a']);
    expect(ids({ etiquetas: ['verano', 'boda'] })).toEqual([]);
  });

  it('cruza favoritos y etiquetas', () => {
    expect(ids({ favoritos: true })).toEqual(['a', 'c']);
    expect(ids({ favoritos: true, etiquetas: ['verano'] })).toEqual(['a']);
  });
});
