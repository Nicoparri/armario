/** @jest-environment node */
import {
  Group,
  MeshStandardMaterial,
  PerspectiveCamera,
  Scene,
  Texture,
  type Object3D,
  type WebGLRenderer,
} from 'three';

import type { AvatarCargado } from './avatar';
import { crearModelo, pieza, piezaRigida } from './maniqui-de-prueba';
import { Mirador } from './mirador';
import { Personaje } from './personaje';
import { Plato } from './plato';

jest.mock('./ambientes/abrir', () => ({
  abrirAmbiente: async (id: string) => {
    const nada = () => {};
    return { id, montar: nada, ponerFiguras: nada, preparar: nada, liberar: nada };
  },
}));
const mockCongelar = jest.fn();
jest.mock('./ambientes/transicion', () => ({
  DE_ROPA: 'de ropa',
  DE_SITIO: 'de sitio',
  Transicion: class {
    congelar = mockCongelar;
    liberar() {}
  },
}));

const maniqui = crearModelo(piezaRigida('cabeza', 1.7), pieza('torso', 1.2), pieza('pie_izq', 0));
const crearPrenda = () =>
  crearModelo(pieza('prenda_torso', 1.2, new MeshStandardMaterial({ map: new Texture() })));

function vestido(prendas: Record<string, Object3D>): AvatarCargado {
  const piezas = Object.entries(prendas).map(([id, escena]) => ({
    ...{ id, escena, hueco: 'superior' as const, modelo: id, capa: 1, ocultos: [] },
  }));
  return { avatar: { maniqui: '', cabeza: null, ocultos: [], piezas }, maniqui, cabeza: null, piezas };
}

const compilar = jest.fn<Promise<unknown>, unknown[]>();
const subir = jest.fn();
const vigente = new AbortController().signal;

/** El avatar sin ropa, ya a la vista. */
async function abrir() {
  const renderer = { compileAsync: compilar, initTexture: subir, render() {} };
  const plato = new Plato(
    renderer as unknown as WebGLRenderer,
    new Scene(),
    new PerspectiveCamera(),
    new Mirador(),
    () => {},
  );
  await plato.vestir([vestido({})], vigente);
  await plato.poner('estudio', vigente);
  plato.pintar();
  compilar.mockClear();
  return plato;
}
const pasar = (milisegundos: number) => jest.advanceTimersByTimeAsync(milisegundos);

beforeEach(() => {
  jest.useFakeTimers();
  globalThis.requestAnimationFrame = ((f: () => void) => setTimeout(f, 16)) as never;
  compilar.mockReset().mockResolvedValue(new Group());
  subir.mockReset();
  mockCongelar.mockReset();
});
afterEach(() => jest.useRealTimers());

it('al abrir no hay que esperar a nada, y después cada prenda sale cuando la tarjeta la tiene', async () => {
  const plato = await abrir();
  expect(mockCongelar).not.toHaveBeenCalled();
  let terminar = () => {};
  compilar.mockReturnValue(new Promise<void>((seguir) => (terminar = seguir)));
  plato.vestir([vestido({ camiseta: crearPrenda() })], vigente);
  await pasar(500);
  expect(subir).toHaveBeenCalledTimes(1);
  expect(plato.lleva('camiseta')).toBe(false);
  terminar();
  await pasar(0);
  expect(plato.lleva('camiseta')).toBe(true);
  expect(mockCongelar).toHaveBeenCalledTimes(1);
});

it('si mientras tanto se elige otra, la primera no llega a salir', async () => {
  const plato = await abrir();
  const cambio = new AbortController();
  plato.vestir([vestido({ camiseta: crearPrenda() })], cambio.signal);
  cambio.abort();
  plato.vestir([vestido({ sudadera: crearPrenda() })], vigente);
  await pasar(500);
  expect([plato.lleva('camiseta'), plato.lleva('sudadera')]).toEqual([false, true]);
  expect(mockCongelar).toHaveBeenCalledTimes(1);
});

it('una tarjeta que no contesta no deja al avatar sin cambiarse', async () => {
  const plato = await abrir();
  compilar.mockReturnValue(new Promise(() => {}));
  plato.vestir([vestido({ camiseta: crearPrenda() })], vigente);
  await pasar(10_000);
  expect(plato.lleva('camiseta')).toBe(true);
});

it('lo preparado por adelantado no se prepara otra vez', async () => {
  const plato = await abrir();
  const conCamiseta = vestido({ camiseta: crearPrenda() });
  plato.estrenar([conCamiseta]);
  plato.vestir([conCamiseta], vigente);
  await pasar(500);
  expect(plato.lleva('camiseta')).toBe(true);
  await plato.vestir([vestido({})], vigente);
  await plato.vestir([conCamiseta], vigente);
  expect(plato.lleva('camiseta')).toBe(true);
  expect(compilar).toHaveBeenCalledTimes(1);
  expect(subir).toHaveBeenCalledTimes(1);
});

it('la postura elegida la adoptan también los que llegan después, como al volver a montar el lienzo', async () => {
  const adoptar = jest.spyOn(Personaje.prototype, 'adoptar');
  const renderer = { compileAsync: compilar, initTexture: subir, render() {} };
  const plato = new Plato(
    renderer as unknown as WebGLRenderer,
    new Scene(),
    new PerspectiveCamera(),
    new Mirador(),
    () => {},
  );
  plato.adoptar('saludo');
  expect(adoptar).not.toHaveBeenCalled();
  await plato.vestir([vestido({})], vigente);
  expect(adoptar.mock.calls).toEqual([['saludo']]);
});

it('con movimiento reducido el cambio es inmediato y sin transición', async () => {
  const plato = await abrir();
  plato.aquietar(true);
  compilar.mockReturnValue(new Promise(() => {}));
  await plato.vestir([vestido({ camiseta: crearPrenda() })], vigente);
  expect(plato.lleva('camiseta')).toBe(true);
  expect(mockCongelar).not.toHaveBeenCalled();
});
