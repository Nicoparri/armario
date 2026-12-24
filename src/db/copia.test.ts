/** @jest-environment node */
import 'fake-indexeddb/auto';

import { crearCabeza, crearGlb } from '@/viewer/glb-de-prueba';
import { guardarCabeza } from './avatar';
import { base } from './base';
import {
  CopiaNoValida,
  escribirCopia,
  leerContenido,
  leerCopia,
  reemplazarContenido,
} from './copia';
import { guardarOutfit, type Outfit } from './outfits';
import { guardarPortada, leerPortadas } from './portadas';
import { guardarPreferencia, leerPreferencias, type Preferencias } from './preferencias';

/** Lo que ya llevaba un outfit en la versión 1. */
const antiguo = {
  id: 'o1',
  nombre: 'Día de lluvia',
  creado: '2026-01-01T10:00:00.000Z',
  actualizado: '2026-01-02T10:00:00.000Z',
  articulos: { superior: 'camiseta', calzado: 'articulo-ya-retirado' },
};
const outfit: Outfit = {
  ...antiguo,
  favorito: true,
  etiquetas: ['Lluvia', 'fin de semana'],
  ambiente: 'noche',
};
const preferencias: Preferencias = { ambiente: 'loft', movimiento: 'quieto' };
const cabeza = { nombre: 'mi-cabeza.glb', datos: crearCabeza() };
const copia = (cambios: object = {}) =>
  JSON.stringify({
    ...JSON.parse(escribirCopia({ outfits: [outfit], cabeza, preferencias })),
    ...cambios,
  });
const conOutfit = (cambios: object) => copia({ outfits: [{ ...outfit, ...cambios }] });
/** Como la escribía la 1.0. */
const copiaAntigua = (cambios: object = {}) =>
  JSON.stringify({
    formato: 'armario-copia',
    version: 1,
    outfits: [antiguo],
    cabeza: { nombre: cabeza.nombre, datos: Buffer.from(cabeza.datos).toString('base64') },
    ...cambios,
  });

describe('leerCopia', () => {
  it('recupera lo que se escribió, también artículos que ya no existen', () => {
    const leida = leerCopia(copia());
    expect(leida.outfits).toEqual([outfit]);
    expect(leida.preferencias).toEqual(preferencias);
    expect(leida.cabeza?.nombre).toBe('mi-cabeza.glb');
    expect(new Uint8Array(leida.cabeza!.datos)).toEqual(new Uint8Array(cabeza.datos));
  });

  it('admite una copia sin cabeza, outfits ni preferencias', () => {
    expect(leerCopia(escribirCopia({ outfits: [], cabeza: null }))).toEqual({
      outfits: [],
      cabeza: null,
    });
  });

  it('lee una de la versión 1, con los campos nuevos como en un outfit sin clasificar', () => {
    const leida = leerCopia(copiaAntigua());
    expect(leida.outfits).toEqual([{ ...antiguo, favorito: false, etiquetas: [], ambiente: null }]);
    expect(leida.cabeza?.nombre).toBe('mi-cabeza.glb');
    expect(new Uint8Array(leida.cabeza!.datos)).toEqual(new Uint8Array(cabeza.datos));
    expect(leida.preferencias).toBeUndefined();
  });

  it('en una de la versión 1 no hace caso de lo que no existía', () => {
    const raro = { ...antiguo, favorito: 'sí', etiquetas: 3 };
    expect(leerCopia(copiaAntigua({ outfits: [raro], preferencias: 'raras' }))).toEqual(
      leerCopia(copiaAntigua()),
    );
  });

  it('descarta los campos que no conoce', () => {
    expect(leerCopia(conOutfit({ extra: 1 })).outfits).toEqual([outfit]);
    const conExtra = { ...preferencias, idioma: 'en' };
    expect(leerCopia(copia({ preferencias: conExtra })).preferencias).toEqual(preferencias);
  });

  it('admite que solo se haya elegido una preferencia, y un ambiente que ya no existe', () => {
    const elegidas = { ambiente: 'ambiente-ya-retirado' };
    expect(leerCopia(copia({ preferencias: elegidas })).preferencias).toEqual(elegidas);
    expect(leerCopia(conOutfit(elegidas)).outfits[0].ambiente).toBe(elegidas.ambiente);
    expect(leerCopia(conOutfit({ ambiente: null })).outfits[0].ambiente).toBeNull();
  });

  it('deja cada artículo en su hueco aunque el archivo diga otro', () => {
    const calzado = 'zapatillas-adidas-lightstrike';
    const articulos = { superior: calzado, calzado };
    expect(leerCopia(conOutfit({ articulos })).outfits[0].articulos).toEqual({ calzado });
  });

  it.each([
    ['texto suelto', 'hola'],
    ['otro JSON', '{"outfits":[]}'],
    ['una lista', '[]'],
    ['de una versión futura', copia({ version: 3 })],
    ['con la versión escrita como texto', copia({ version: '2' })],
    ['con un outfit sin nombre', conOutfit({ nombre: ' ' })],
    ['con un nombre enorme', conOutfit({ nombre: 'a'.repeat(41) })],
    ['con una fecha imposible', conOutfit({ creado: 'ayer' })],
    ['con un hueco inventado', conOutfit({ articulos: { cola: 'a' } })],
    ['con un outfit vacío', conOutfit({ articulos: {} })],
    ['con outfits repetidos', copia({ outfits: [outfit, outfit] })],
    ['de la versión 2 con un outfit de la 1', copia({ outfits: [antiguo] })],
    ['con un favorito que no es sí o no', conOutfit({ favorito: 1 })],
    ['sin etiquetas', conOutfit({ etiquetas: undefined })],
    ['con las etiquetas en un texto', conOutfit({ etiquetas: 'boda' })],
    ['con una etiqueta que no es texto', conOutfit({ etiquetas: ['boda', 5] })],
    ['con una etiqueta vacía', conOutfit({ etiquetas: [''] })],
    ['con una etiqueta sin limpiar', conOutfit({ etiquetas: ['fin  de semana'] })],
    ['con una etiqueta enorme', conOutfit({ etiquetas: ['a'.repeat(21)] })],
    ['con etiquetas repetidas', conOutfit({ etiquetas: ['Día', 'dia'] })],
    ['con demasiadas etiquetas', conOutfit({ etiquetas: ['a', 'b', 'c', 'd', 'e', 'f', 'g'] })],
    ['sin el ambiente de un outfit', conOutfit({ ambiente: undefined })],
    ['con un ambiente que no es texto', conOutfit({ ambiente: 4 })],
    ['con las preferencias en una lista', copia({ preferencias: ['loft'] })],
    ['con las preferencias vacías de sentido', copia({ preferencias: null })],
    ['con un ambiente preferido vacío', copia({ preferencias: { ambiente: ' ' } })],
    ['con un movimiento inventado', copia({ preferencias: { movimiento: 'saltos' } })],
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
  const portada = (firma: string, propia = false) => ({
    datos: new ArrayBuffer(8),
    tipo: 'image/webp',
    firma,
    propia,
  });
  const conPortada = async () => (await leerPortadas()).map(([id, { firma }]) => [id, firma]);

  beforeEach(async () => {
    const db = await base();
    for (const almacen of db.objectStoreNames) await db.clear(almacen);
    await guardarOutfit({ ...outfit, id: 'anterior' });
    await guardarPortada('anterior', portada('anterior'));
    await guardarCabeza(cabeza);
  });

  it('sustituye outfits y cabeza', async () => {
    await reemplazarContenido({ outfits: [outfit], cabeza: null });
    expect(await leerContenido()).toEqual({ outfits: [outfit], cabeza: null });
  });

  it('lo que se copia se puede restaurar tal cual', async () => {
    await guardarPreferencia('ambiente', 'playa');
    const antes = await leerContenido();
    expect(antes.preferencias).toEqual({ ambiente: 'playa' });
    const texto = escribirCopia(antes);
    await reemplazarContenido({ outfits: [], cabeza: null, preferencias });
    await reemplazarContenido(leerCopia(texto));
    expect(await leerContenido()).toEqual({
      ...antes,
      preferencias: { ambiente: 'playa', movimiento: 'quieto' },
    });
  });

  it('las portadas no van en la copia, y se borran las de los outfits que ya no están', async () => {
    await guardarOutfit({ ...outfit, id: 'sigue' });
    await guardarOutfit({ ...outfit, id: 'sigue-con-foto' });
    await guardarPortada('sigue', portada('automática'));
    await guardarPortada('sigue-con-foto', portada('mía', true));
    expect(JSON.parse(escribirCopia(await leerContenido()))).not.toHaveProperty('portadas');

    const outfits = ['sigue', 'sigue-con-foto', 'nuevo'].map((id) => ({ ...outfit, id }));
    await reemplazarContenido({ outfits, cabeza: null });
    expect(await conPortada()).toEqual([
      ['sigue', 'automática'],
      ['sigue-con-foto', 'mía'],
    ]);
  });

  it('las preferencias que no trae la copia se quedan como estaban', async () => {
    await guardarPreferencia('ambiente', 'metro');
    await guardarPreferencia('movimiento', 'quieto');
    await reemplazarContenido({ outfits: [], cabeza: null });
    expect(await leerPreferencias()).toEqual({ ambiente: 'metro', movimiento: 'quieto' });
    await reemplazarContenido({ outfits: [], cabeza: null, preferencias: { ambiente: 'nieve' } });
    expect(await leerPreferencias()).toEqual({ ambiente: 'nieve', movimiento: 'quieto' });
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
    await guardarPreferencia('ambiente', 'metro');
    const antes = await leerContenido();
    // Es lo último que se escribe: para entonces ya se ha borrado y cambiado todo lo demás.
    const imposibles = { ambiente: (() => {}) as unknown as string };
    await expect(
      reemplazarContenido({ outfits: [outfit], cabeza: null, preferencias: imposibles }),
    ).rejects.toThrow();
    expect(await leerContenido()).toEqual(antes);
    expect(await conPortada()).toEqual([['anterior', 'anterior']]);
  });
});
