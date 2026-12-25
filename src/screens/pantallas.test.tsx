import '@/pruebas/entorno';

import { act } from 'react';

import { SIN_FILTROS } from '@/catalog/filtros';
import { boton, escribir, pintar, pulsar, soloPulsar, texto } from '@/pruebas/pantalla';
import { leerOutfits } from '@/db/outfits';
import { leerSesion } from '@/db/sesion';
import { useAvisos } from '@/estado/avisos';
import { mirar, useEscena } from '@/estado/escena';
import { filtrarPor } from '@/estado/filtros';
import { useOutfits } from '@/estado/outfits';
import { iniciarVestidor, useVestidor } from '@/estado/vestidor';
import { Armario } from './armario';
import { Vestidor } from './vestidor';

const mockCargar = jest.fn((_url: string) => Promise.resolve());
jest.mock('@/viewer/modelos', () => ({
  cargarModelo: (url: string) => mockCargar(url),
  cerrarSobrantes: () => {},
}));
jest.mock('expo-router', () => ({ router: { navigate: jest.fn() }, usePathname: () => '/' }));

const puesto = (nombre: string) => boton(nombre).getAttribute('aria-pressed') === 'true';
let cerrar: () => Promise<void>;

beforeAll(() => iniciarVestidor(() => {}));

beforeEach(() => {
  useVestidor.setState({ puesto: {}, outfitId: null });
  useOutfits.setState({ outfits: [], leidos: true });
  useAvisos.setState({ aviso: null });
  useEscena.setState({ hueco: null });
  filtrarPor(SIN_FILTROS);
});

afterEach(async () => {
  await cerrar();
  jest.restoreAllMocks();
});

const enfocado = () => document.activeElement?.tagName;

it('tocar una prenda la pone, y tocarla otra vez la quita', async () => {
  cerrar = await pintar(<Vestidor />);
  expect(texto()).toContain('¿Qué te pones?');

  await pulsar('Camiseta de entrenamiento');
  expect(puesto('Camiseta de entrenamiento')).toBe(true);
  await pulsar('Sudadera Nike');
  expect([puesto('Camiseta de entrenamiento'), puesto('Sudadera Nike')]).toEqual([false, true]);
  expect((await leerSesion())?.puesto).toEqual({ superior: 'sudadera-nike-just-do-it' });

  await pulsar('Sudadera Nike');
  expect(texto()).toContain('¿Qué te pones?');
});

it('guardar pide un nombre, y cambiar de ropa permite actualizar el outfit', async () => {
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas Adidas Lightstrike');
  await pulsar('Guardar');
  await pulsar('Guardar');
  expect(texto()).toContain('Escribe un nombre');

  await escribir('  Paseo ');
  await pulsar('Guardar');
  expect(texto()).toContain('Guardado');
  expect(await leerOutfits()).toMatchObject([
    { nombre: 'Paseo', articulos: { calzado: 'zapatillas-adidas-lightstrike' } },
  ]);

  await pulsar('Pantalón Nike');
  expect(texto()).toContain('Con cambios sin guardar');
  await pulsar('Guardar');
  await pulsar('Actualizar «Paseo»');
  expect(Object.keys((await leerOutfits())[0].articulos)).toEqual(['calzado', 'inferior']);
});

it('se guarda con sus etiquetas, separadas por comas, también la que queda a medio escribir', async () => {
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas Adidas Lightstrike');
  await pulsar('Guardar');
  await escribir('Con etiquetas');
  await escribir('Playa,', 'Etiquetas');
  await escribir('viaje', 'Etiquetas');
  await pulsar('Favorito');
  await pulsar('Guardar');
  const guardado = (await leerOutfits()).find(({ nombre }) => nombre === 'Con etiquetas');
  expect(guardado).toMatchObject({ etiquetas: ['Playa', 'viaje'], favorito: true, ambiente: null });
});

it('mirar una prenda de cerca enseña su nombre, y desde ahí se puede quitar', async () => {
  useVestidor.setState({ puesto: { calzado: 'zapatillas-adidas-lightstrike' }, outfitId: null });
  cerrar = await pintar(<Vestidor />);
  await pulsar('Ver de cerca: Zapatillas');
  expect(document.querySelector('h1')?.textContent).toBe('Zapatillas Adidas Lightstrike');
  await pulsar('Quitar');
  expect(useVestidor.getState().puesto).toEqual({});
  expect(document.querySelector('h1')?.textContent).toBe('¿Qué te pones?');
  expect(enfocado()).toBe('H1');
});

it('al mirar de cerca una parte se apaga lo demás, salvo que para ella no haya nada', async () => {
  cerrar = await pintar(<Vestidor />);
  const apagados = () => document.querySelectorAll('[data-apagado="true"]').length;
  expect(apagados()).toBe(0);
  await act(async () => mirar('calzado'));
  expect(apagados()).toBeGreaterThan(0);
  await act(async () => mirar('cara'));
  expect(apagados()).toBe(0);
});

it('en una pantalla ancha siempre se puede volver a verlo entero, aunque ahí no lleve nada', async () => {
  jest
    .spyOn(window, 'matchMedia')
    .mockReturnValue({ matches: true, addEventListener() {}, removeEventListener() {} } as never);
  cerrar = await pintar(<Vestidor />);
  await act(async () => mirar('cara'));
  await pulsar('Ver entero');
  expect(useEscena.getState().hueco).toBeNull();
  expect(enfocado()).toBe('H1');
});

it('al guardar, el foco está en el nombre, y después en el título', async () => {
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas Adidas Lightstrike');
  boton('Guardar').focus();
  await pulsar('Guardar');
  expect(enfocado()).toBe('INPUT');

  await escribir('Paseo');
  await pulsar('Guardar');
  // El botón «Guardar» ya no está: sin nada que guardar, no se muestra.
  expect(enfocado()).toBe('H1');
});

it('tocar «Guardar» dos veces crea un solo outfit', async () => {
  const antes = (await leerOutfits()).length;
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas Adidas Lightstrike');
  await pulsar('Guardar');
  await escribir('Doble');
  await soloPulsar('Guardar');
  await pulsar('Guardar');
  expect(await leerOutfits()).toHaveLength(antes + 1);
});

it('si no se puede guardar, el diálogo sigue abierto con el motivo y el nombre', async () => {
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas Adidas Lightstrike');
  await pulsar('Guardar');
  await escribir('Sin sitio');
  jest.spyOn(IDBObjectStore.prototype, 'put').mockImplementation(() => {
    throw new DOMException('lleno', 'QuotaExceededError');
  });
  await pulsar('Guardar');
  expect(document.querySelector('dialog [role=alert]')?.textContent).toContain('No se ha podido guardar');
  expect(document.querySelector('input')?.value).toBe('Sin sitio');
  expect(boton('Guardar').getAttribute('aria-disabled')).toBeNull();
});

it('un diálogo no se cierra con un doble toque al abrirlo ni al soltar fuera lo empezado dentro', async () => {
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas Adidas Lightstrike');
  await soloPulsar('Guardar');
  const tocar = (desde: Element, hasta: Element) =>
    act(async () => {
      desde.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true }));
      hasta.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
  const fondo = document.querySelector('dialog')!;
  await tocar(fondo, fondo);
  expect(document.querySelector('dialog')).toBe(fondo);
  await new Promise((seguir) => setTimeout(seguir, 420));
  await tocar(document.querySelector('input')!, fondo);
  expect(document.querySelector('dialog')).toBe(fondo);
  await tocar(fondo, fondo);
  expect(document.querySelector('dialog')).toBeNull();
});

it('una prenda que tarda en descargarse lo indica hasta que llega', async () => {
  let llegar = () => {};
  mockCargar.mockReturnValueOnce(new Promise((seguir) => (llegar = seguir)));
  cerrar = await pintar(<Vestidor />);
  const ocupada = () => boton('Sudadera Nike').getAttribute('aria-busy');
  await soloPulsar('Sudadera Nike');
  expect(ocupada()).toBe('false');
  await act(() => new Promise((seguir) => setTimeout(seguir, 320)));
  expect(ocupada()).toBe('true');
  await act(async () => llegar());
  expect(ocupada()).toBe('false');
});

it('el armario filtra y ofrece quitar los filtros cuando no queda nada', async () => {
  cerrar = await pintar(<Armario />);
  expect(document.title).toBe('Ropa · Armario');
  await pulsar('Color');
  await pulsar('Rojo');
  expect(texto()).toContain('1 prenda');
  await pulsar('Ocasión');
  await pulsar('Casa');
  expect(texto()).toContain('Nada encaja con esos filtros');

  // Los filtros siguen ahí al ir a otra sección y volver.
  await cerrar();
  cerrar = await pintar(<Armario />);
  expect(texto()).toContain('Nada encaja con esos filtros');
  boton('Quitar filtros').focus();
  await pulsar('Quitar filtros');
  expect(boton('Sudadera Nike')).toBeTruthy();
  expect(enfocado()).toBe('H1');
});
