/** @jest-environment node */
import 'fake-indexeddb/auto';
import { IDBFactory } from 'fake-indexeddb';

/** Una app recién abierta: con lo que hubiera en la base, pero sin nada en memoria. */
function abrirApp() {
  jest.resetModules();
  const { guardarPreferencia, leerPreferencias } =
    jest.requireActual<typeof import('@/db/preferencias')>('@/db/preferencias');
  const app = jest.requireActual<typeof import('./preferencias')>('./preferencias');
  const { reposar } = jest.requireActual<typeof import('@/pruebas/reposar')>('@/pruebas/reposar');
  return {
    ...app,
    reposar,
    guardarEnOtra: guardarPreferencia,
    enLaBase: leerPreferencias,
    elegidas: () => app.usePreferencias.getState(),
  };
}

beforeEach(() => {
  globalThis.indexedDB = new IDBFactory();
});

afterEach(() => jest.restoreAllMocks());

it('sin nada guardado son las de fábrica, y leerlas no escribe nada', async () => {
  const app = abrirApp();
  const deFabrica = { ambiente: 'estudio', movimiento: 'auto' };
  expect(app.elegidas()).toEqual(deFabrica);
  await app.iniciarPreferencias(() => {});
  await app.reposar();
  expect(app.elegidas()).toEqual(deFabrica);
  expect(await app.enLaBase()).toEqual({});
});

it('guarda cada cambio y lo recupera al volver a abrir', async () => {
  const app = abrirApp();
  await app.iniciarPreferencias(() => {});
  app.preferir({ ambiente: 'loft' });
  app.preferir({ movimiento: 'quieto' });
  await app.reposar();
  expect(await app.enLaBase()).toEqual({ ambiente: 'loft', movimiento: 'quieto' });

  const otraVez = abrirApp();
  await otraVez.iniciarPreferencias(() => {});
  expect(otraVez.elegidas()).toEqual({ ambiente: 'loft', movimiento: 'quieto' });
  // También se puede volver a las de fábrica.
  otraVez.preferir({ ambiente: 'estudio', movimiento: 'auto' });
  await otraVez.reposar();
  expect(await otraVez.enLaBase()).toEqual({ ambiente: 'estudio', movimiento: 'auto' });
});

it('no pisa lo que otra pestaña haya elegido si aquí no ha cambiado', async () => {
  const app = abrirApp();
  await app.iniciarPreferencias(() => {});
  await app.guardarEnOtra('ambiente', 'playa');
  app.preferir({ movimiento: 'quieto' });
  await app.reposar();
  expect(await app.enLaBase()).toEqual({ ambiente: 'playa', movimiento: 'quieto' });
});

it('un valor desconocido cuenta como el de fábrica', async () => {
  const app = abrirApp();
  await app.guardarEnOtra('ambiente', 7 as unknown as string);
  await app.guardarEnOtra('movimiento', 'de una versión futura');
  await app.iniciarPreferencias(() => {});
  expect(app.elegidas()).toEqual({ ambiente: 'estudio', movimiento: 'auto' });
});

it('si no se pueden leer, no las sobrescribe, y al conseguirlo gana lo elegido entretanto', async () => {
  const app = abrirApp();
  await app.guardarEnOtra('ambiente', 'loft');
  await app.guardarEnOtra('movimiento', 'quieto');
  const leer = jest.spyOn(IDBObjectStore.prototype, 'getAll').mockImplementation(() => {
    throw new DOMException('pasajero', 'UnknownError');
  });
  await expect(app.iniciarPreferencias(() => {})).rejects.toThrow('pasajero');
  leer.mockRestore();
  app.preferir({ ambiente: 'nieve' });
  await app.reposar();
  expect(await app.enLaBase()).toEqual({ ambiente: 'loft', movimiento: 'quieto' });

  await app.iniciarPreferencias(() => {});
  await app.reposar();
  const esperadas = { ambiente: 'nieve', movimiento: 'quieto' };
  expect(app.elegidas()).toEqual(esperadas);
  expect(await app.enLaBase()).toEqual(esperadas);
});

it('si no se pueden guardar, avisa una sola vez y se siguen usando', async () => {
  const app = abrirApp();
  const avisar = jest.fn();
  await app.iniciarPreferencias(avisar);
  jest.spyOn(IDBObjectStore.prototype, 'put').mockImplementation(() => {
    throw new DOMException('lleno', 'QuotaExceededError');
  });
  for (const ambiente of ['loft', 'metro', 'neon']) app.preferir({ ambiente });
  await app.reposar();
  expect(avisar).toHaveBeenCalledTimes(1);
  expect(app.elegidas().ambiente).toBe('neon');
});

it('volver a leerlas no hace que cada cambio se guarde ni se avise dos veces', async () => {
  const app = abrirApp();
  const avisar = jest.fn();
  await app.iniciarPreferencias(avisar);
  await app.iniciarPreferencias(avisar);
  const guardar = jest.spyOn(IDBObjectStore.prototype, 'put').mockImplementation(() => {
    throw new DOMException('lleno', 'QuotaExceededError');
  });
  app.preferir({ ambiente: 'loft' });
  await app.reposar();
  expect(guardar).toHaveBeenCalledTimes(1);
  expect(avisar).toHaveBeenCalledTimes(1);
});
