/** @jest-environment node */
import 'fake-indexeddb/auto';
import { resolveObjectURL } from 'node:buffer';

import { base } from '@/db/base';
import { borrarOutfit, guardarOutfit, OutfitBorrado } from '@/db/outfits';
import { outfit } from '@/db/outfits-de-prueba';
import * as guardadas from '@/db/portadas';
import {
  cargarPortadas,
  firmaDe,
  guardarPortada,
  quitarPortada,
  porFotografiar,
  reabrirPortada,
  usePortadas,
  type Condiciones,
  type Portada,
} from './portadas';

const foto = (texto: string) => new Blob([texto], { type: 'image/webp' });
const enPantalla = () => usePortadas.getState().portadas;
/** Lo que se vería en su dirección, o `undefined` si ya no vale. */
const ver = async (portada: Portada | undefined) => resolveObjectURL(portada!.url)?.text();
/** Como la dejaría otra pestaña. */
const guardarEnOtra = async (id: string, texto: string, firma: string, propia = false) =>
  guardadas.guardarPortada(id, {
    datos: await foto(texto).arrayBuffer(),
    tipo: 'image/webp',
    firma,
    propia,
  });

beforeEach(async () => {
  const db = await base();
  for (const almacen of db.objectStoreNames) await db.clear(almacen);
  for (const id of ['a', 'b']) await guardarOutfit(outfit(id));
  usePortadas.setState({ portadas: {}, leidas: false });
});

afterEach(() => jest.restoreAllMocks());

it('da una dirección por outfit y suelta la anterior al cambiarla o quitarla', async () => {
  await guardarPortada('a', foto('uno'), 'f1', false);
  await guardarPortada('b', foto('otra'), 'f1', false);
  const primera = enPantalla().a;
  const { b } = enPantalla();
  expect(primera).toMatchObject({ firma: 'f1', propia: false });
  expect(await ver(primera)).toBe('uno');
  expect(resolveObjectURL(primera!.url)?.type).toBe('image/webp');

  await guardarPortada('a', foto('dos'), 'f2', false);
  const segunda = enPantalla().a;
  expect([await ver(primera), await ver(segunda)]).toEqual([undefined, 'dos']);

  await quitarPortada('a');
  expect(await ver(segunda)).toBeUndefined();
  expect(enPantalla()).toEqual({ b });
  expect(await ver(b)).toBe('otra');
  expect((await guardadas.leerPortadas()).map(([id]) => id)).toEqual(['b']);
});

it('las recupera al abrir la app', async () => {
  await guardarEnOtra('a', 'uno', 'f1', true);
  await cargarPortadas();
  expect(enPantalla().a).toMatchObject({ firma: 'f1', propia: true });
  expect(await ver(enPantalla().a)).toBe('uno');
  expect(usePortadas.getState().leidas).toBe(true);
});

it('si Safari olvida su dirección se abre otra, y si vuelve a fallar enseguida no insiste', async () => {
  await guardarPortada('a', foto('uno'), 'f1', true);
  const perdida = enPantalla().a!;
  URL.revokeObjectURL(perdida.url);
  await reabrirPortada('a');
  const otra = enPantalla().a!;
  expect(otra).toMatchObject({ firma: 'f1', propia: true });
  expect([await ver(perdida), await ver(otra)]).toEqual([undefined, 'uno']);
  await reabrirPortada('a');
  expect(enPantalla().a).toBe(otra);
});

it('al volver a leerlas solo cambian las que han cambiado en otra pestaña', async () => {
  await guardarOutfit(outfit('c'));
  for (const id of ['a', 'b', 'c']) await guardarPortada(id, foto(id), 'f', false);
  const antes = enPantalla();
  await guardarEnOtra('b', 'B', 'f');
  await borrarOutfit('c');
  await cargarPortadas();
  expect(enPantalla().a).toBe(antes.a);
  expect(Object.keys(enPantalla())).toEqual(['a', 'b']);
  expect(await Promise.all(Object.values(antes).map(ver))).toEqual(['a', undefined, undefined]);
  expect(await ver(enPantalla().b)).toBe('B');
});

it.each([
  [
    'no se pueden leer',
    () => {
      throw new DOMException('pasajero', 'UnknownError');
    },
  ],
  ['el navegador anula la lectura', (tx: IDBTransaction) => tx.abort()],
])('si %s, no hay portadas ni se intenta repetirlas', async (_caso, fallar) => {
  await guardarEnOtra('a', 'uno', 'f1', true);
  const leer = IDBObjectStore.prototype.getAll;
  jest.spyOn(IDBObjectStore.prototype, 'getAll').mockImplementation(function (
    this: IDBObjectStore,
  ) {
    const peticion = leer.call(this);
    fallar(this.transaction);
    return peticion;
  });
  await cargarPortadas();
  expect(usePortadas.getState()).toEqual({ portadas: {}, leidas: false });
  expect(porFotografiar([outfit('a')], usePortadas.getState(), condiciones)).toEqual([]);
});

it('si no se puede guardar, sigue la que había', async () => {
  await guardarPortada('a', foto('uno'), 'f1', false);
  const antes = enPantalla();
  jest.spyOn(IDBObjectStore.prototype, 'put').mockImplementation(() => {
    throw new DOMException('lleno', 'QuotaExceededError');
  });
  await expect(guardarPortada('a', foto('dos'), 'f2', false)).rejects.toThrow('lleno');
  expect(enPantalla()).toBe(antes);
  expect(await ver(antes.a)).toBe('uno');
});

it('la foto de un outfit que se ha borrado mientras se hacía no se guarda', async () => {
  await borrarOutfit('a');
  await expect(guardarPortada('a', foto('tarde'), 'f1', false)).rejects.toThrow(OutfitBorrado);
  expect(enPantalla()).toEqual({});
  expect(await guardadas.leerPortadas()).toEqual([]);
});

it('una automática no sustituye a la que ha elegido el usuario, aunque sea en otra pestaña', async () => {
  await guardarPortada('a', foto('automática'), 'f1', false);
  await guardarEnOtra('a', 'mía', 'f1', true);
  await guardarPortada('a', foto('otra automática'), 'f2', false);
  expect(enPantalla().a).toMatchObject({ firma: 'f1', propia: true });
  expect(await ver(enPantalla().a)).toBe('mía');

  // Para volver a la automática hay que quitarla.
  await quitarPortada('a');
  await guardarPortada('a', foto('otra automática'), 'f2', false);
  expect(await ver(enPantalla().a)).toBe('otra automática');
});

const condiciones: Condiciones = { ambiente: 'estudio', cabeza: null, visor: '1' };

describe('firmaDe', () => {
  const vestido = outfit('a', {
    articulos: { superior: 'sudadera-nike-just-do-it', calzado: 'zapatillas-adidas-lightstrike' },
  });
  const firma = firmaDe(vestido, condiciones);

  it('no depende del nombre, las etiquetas, las fechas ni el orden de los artículos', () => {
    const { superior, calzado } = vestido.articulos;
    const igual = outfit('otro', {
      nombre: 'Otro',
      favorito: true,
      etiquetas: ['boda'],
      actualizado: '2026-05-05T10:00:00.000Z',
      articulos: { calzado, superior },
    });
    expect(firmaDe(igual, condiciones)).toBe(firma);
  });

  it('cambia con todo lo que se ve en la foto', () => {
    const otras = [
      firmaDe({ ...vestido, articulos: { superior: vestido.articulos.superior } }, condiciones),
      firmaDe({ ...vestido, ambiente: 'loft' }, condiciones),
      firmaDe(vestido, { ...condiciones, ambiente: 'playa' }),
      firmaDe(vestido, { ...condiciones, cabeza: 'huella' }),
      firmaDe(vestido, { ...condiciones, visor: '2' }),
    ];
    expect(new Set([firma, ...otras]).size).toBe(otras.length + 1);
  });

  it('si el outfit tiene ambiente, el que haya puesto da igual', () => {
    const propio = { ...vestido, ambiente: 'loft' };
    expect(firmaDe(propio, { ...condiciones, ambiente: 'playa' })).toBe(
      firmaDe(propio, condiciones),
    );
  });

  it('lo que ya no está en el catálogo no sale en la foto', () => {
    const conRetirado = {
      ...vestido,
      articulos: { ...vestido.articulos, cabeza: 'gorra-retirada' },
    };
    expect(firmaDe(conRetirado, condiciones)).toBe(firma);
  });
});

describe('porFotografiar', () => {
  const [a, b] = [outfit('a'), outfit('b', { ambiente: 'loft' })];
  const faltan = (otras = condiciones) =>
    porFotografiar([a, b], usePortadas.getState(), otras).map(({ id }) => id);

  it('son las que faltan y las que han caducado', async () => {
    await cargarPortadas();
    expect(faltan()).toEqual(['a', 'b']);
    await guardarPortada('a', foto('a'), firmaDe(a, condiciones), false);
    await guardarPortada('b', foto('b'), firmaDe(b, condiciones), false);
    expect(faltan()).toEqual([]);
    expect(faltan({ ...condiciones, ambiente: 'playa' })).toEqual(['a']);
    expect(faltan({ ...condiciones, cabeza: 'huella' })).toEqual(['a', 'b']);
  });

  it('la que ha elegido el usuario no caduca', async () => {
    await cargarPortadas();
    await guardarPortada('a', foto('mía'), firmaDe(a, condiciones), true);
    expect(faltan({ ...condiciones, visor: '2' })).toEqual(['b']);
  });
});
