/** @jest-environment node */
import 'fake-indexeddb/auto';

import { crearCabeza, crearGlb } from '@/viewer/glb-de-prueba';
import { guardarCabeza } from './avatar';
import { CopiaNoValida, escribirCopia, leerContenido, leerCopia, reemplazarContenido } from './copia';
import { guardarOutfit, type Outfit } from './outfits';

const outfit: Outfit = {
  id: 'o1',
  nombre: 'Día de lluvia',
  creado: '2026-01-01T10:00:00.000Z',
  actualizado: '2026-01-02T10:00:00.000Z',
  articulos: { superior: 'camiseta', calzado: 'articulo-ya-retirado' },
};
const cabeza = { nombre: 'mi-cabeza.glb', datos: crearCabeza() };
const copia = (cambios: object = {}) =>
  JSON.stringify({ ...JSON.parse(escribirCopia({ outfits: [outfit], cabeza })), ...cambios });

describe('leerCopia', () => {
  it('recupera lo que se escribió, también artículos que ya no existen', () => {
    const leida = leerCopia(copia());
    expect(leida.outfits).toEqual([outfit]);
    expect(leida.cabeza?.nombre).toBe('mi-cabeza.glb');
    expect(new Uint8Array(leida.cabeza!.datos)).toEqual(new Uint8Array(cabeza.datos));
  });

  it('admite una copia sin cabeza ni outfits', () => {
    expect(leerCopia(escribirCopia({ outfits: [], cabeza: null }))).toEqual({
      outfits: [],
      cabeza: null,
    });
  });

  it('descarta los campos que no conoce', () => {
    expect(leerCopia(copia({ outfits: [{ ...outfit, extra: 1 }] })).outfits).toEqual([outfit]);
  });

  it('deja cada artículo en su hueco aunque el archivo diga otro', () => {
    const calzado = 'zapatillas-adidas-lightstrike';
    const articulos = { superior: calzado, calzado };
    expect(leerCopia(copia({ outfits: [{ ...outfit, articulos }] })).outfits[0].articulos).toEqual({
      calzado,
    });
  });

  it.each([
    ['texto suelto', 'hola'],
    ['otro JSON', '{"outfits":[]}'],
    ['una lista', '[]'],
    ['de otra versión', copia({ version: 2 })],
    ['con un outfit sin nombre', copia({ outfits: [{ ...outfit, nombre: ' ' }] })],
    ['con un nombre enorme', copia({ outfits: [{ ...outfit, nombre: 'a'.repeat(41) }] })],
    ['con una fecha imposible', copia({ outfits: [{ ...outfit, creado: 'ayer' }] })],
    ['con un hueco inventado', copia({ outfits: [{ ...outfit, articulos: { cola: 'a' } }] })],
    ['con un outfit vacío', copia({ outfits: [{ ...outfit, articulos: {} }] })],
    ['con outfits repetidos', copia({ outfits: [outfit, outfit] })],
    ['sin el dato de la cabeza', copia({ cabeza: undefined })],
    ['con la cabeza cortada', copia({ cabeza: { nombre: 'x.glb', datos: 'Z2xURg==' } })],
    ['con base64 roto', copia({ cabeza: { nombre: 'x.glb', datos: '%%%' } })],
  ])('rechaza un archivo %s', (_caso, texto) => {
    expect(() => leerCopia(texto)).toThrow(CopiaNoValida);
  });

  it('rechaza una cabeza que no cumple el contrato y dice por qué', () => {
    const otra = { nombre: 'x.glb', datos: crearGlb({ nodes: [] }) };
    expect(() => leerCopia(escribirCopia({ outfits: [], cabeza: otra }))).toThrow(/pelo_superior/);
  });
});

describe('reemplazarContenido', () => {
  beforeEach(async () => {
    await guardarOutfit({ ...outfit, id: 'anterior' });
    await guardarCabeza(cabeza);
  });

  it('sustituye outfits y cabeza', async () => {
    await reemplazarContenido({ outfits: [outfit], cabeza: null });
    expect(await leerContenido()).toEqual({ outfits: [outfit], cabeza: null });
  });

  it('la copia no lleva una cabeza que después no se podría restaurar', async () => {
    await reemplazarContenido({ outfits: [outfit], cabeza: null });
    await guardarCabeza({ nombre: 'de-la-version-0.1.glb', datos: new ArrayBuffer(3000) });
    expect(leerCopia(escribirCopia(await leerContenido()))).toEqual({
      outfits: [outfit],
      cabeza: null,
    });
  });

  it('si algo falla no cambia nada', async () => {
    const antes = await leerContenido();
    const imposible = { ...outfit, id: 'nuevo', nombre: (() => {}) as unknown as string };
    await expect(
      reemplazarContenido({ outfits: [outfit, imposible], cabeza: null }),
    ).rejects.toThrow();
    expect(await leerContenido()).toEqual(antes);
  });
});
