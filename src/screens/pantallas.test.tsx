import '@/pruebas/entorno';

import { act } from 'react';

import { SIN_FILTROS } from '@/catalog/filtros';
import { boton, escribir, pintar, pulsar, texto } from '@/pruebas/pantalla';
import { leerOutfits, type Outfit } from '@/db/outfits';
import { leerSesion } from '@/db/sesion';
import { useAvisos } from '@/estado/avisos';
import { filtrarPor } from '@/estado/filtros';
import { useOutfits } from '@/estado/outfits';
import { iniciarVestidor, useVestidor } from '@/estado/vestidor';
import { Armario } from './armario';
import { Outfits } from './outfits';
import { Vestidor } from './vestidor';

const mockCargar = jest.fn((_url: string) => Promise.resolve());
jest.mock('@/viewer/modelos', () => ({ cargarModelo: (url: string) => mockCargar(url) }));
jest.mock('expo-router', () => ({ router: { navigate: jest.fn() }, Link: () => null }));

const puesto = (nombre: string) => boton(nombre).getAttribute('aria-pressed') === 'true';
let cerrar: () => Promise<void>;

beforeAll(() => iniciarVestidor(() => {}));

beforeEach(() => {
  useVestidor.setState({ puesto: {}, outfitId: null });
  useOutfits.setState({ outfits: [], leidos: true });
  useAvisos.setState({ aviso: null });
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
  await pulsar('Sudadera');
  expect([puesto('Camiseta de entrenamiento'), puesto('Sudadera')]).toEqual([false, true]);
  expect((await leerSesion())?.puesto).toEqual({ superior: 'sudadera-nike-just-do-it' });

  await pulsar('Sudadera');
  expect(texto()).toContain('¿Qué te pones?');
});

it('guardar pide un nombre, y cambiar de ropa permite actualizar el outfit', async () => {
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas');
  await pulsar('Guardar');
  await pulsar('Guardar');
  expect(texto()).toContain('Escribe un nombre');

  await escribir('  Paseo ');
  await pulsar('Guardar');
  expect(texto()).toContain('Guardado');
  expect(await leerOutfits()).toMatchObject([
    { nombre: 'Paseo', articulos: { calzado: 'zapatillas-adidas-lightstrike' } },
  ]);

  await pulsar('Pantalón');
  expect(texto()).toContain('Con cambios sin guardar');
  await pulsar('Guardar');
  await pulsar('Actualizar «Paseo»');
  expect(Object.keys((await leerOutfits())[0].articulos)).toEqual(['calzado', 'inferior']);
});

it('al guardar, el foco está en el nombre, y después en el título', async () => {
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas');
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
  await pulsar('Zapatillas');
  await pulsar('Guardar');
  await escribir('Doble');
  await act(async () => boton('Guardar').click());
  await pulsar('Guardar');
  expect(await leerOutfits()).toHaveLength(antes + 1);
});

it('si no se puede guardar, el diálogo sigue abierto con el motivo y el nombre', async () => {
  cerrar = await pintar(<Vestidor />);
  await pulsar('Zapatillas');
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
  await pulsar('Zapatillas');
  await pulsar('Guardar');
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
  const ocupada = () => boton('Sudadera').getAttribute('aria-busy');
  await pulsar('Sudadera');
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
  expect(texto()).toContain('1 artículo');
  await pulsar('Ocasión');
  await pulsar('Casa');
  expect(texto()).toContain('Nada encaja con esos filtros');

  // Los filtros siguen ahí al ir a otra sección y volver.
  await cerrar();
  cerrar = await pintar(<Armario />);
  expect(texto()).toContain('Nada encaja con esos filtros');
  boton('Quitar filtros').focus();
  await pulsar('Quitar filtros');
  expect(boton('Sudadera')).toBeTruthy();
  expect(enfocado()).toBe('H1');
});

it('abrir un outfit permite volver a lo que se llevaba sin guardar', async () => {
  const fecha = '2026-01-01T10:00:00.000Z';
  const guardado = (id: string, articulos: Outfit['articulos']) => ({
    id,
    nombre: `Outfit ${id}`,
    creado: fecha,
    actualizado: fecha,
    articulos,
  });
  useOutfits.setState({
    outfits: [
      guardado('a', { superior: 'sudadera-nike-just-do-it' }),
      guardado('b', { calzado: 'zapatillas-adidas-lightstrike' }),
    ],
  });
  const nuevo = { puesto: { inferior: 'pantalon-nike-just-do-it' }, outfitId: null };
  useVestidor.setState(nuevo);
  cerrar = await pintar(<Outfits />);

  // Con un doble clic, o al abrir otro después, se sigue pudiendo volver a lo de antes del primero.
  await pulsar('Outfit a1 artículo');
  await pulsar('Outfit a1 artículo');
  expect(useAvisos.getState().aviso?.texto).toBe('«Outfit a» puesto');
  await pulsar('Outfit b1 artículo');
  const { aviso } = useAvisos.getState();
  expect(aviso).toMatchObject({ texto: '«Outfit b» puesto', accion: { texto: 'Deshacer' } });
  await act(async () => aviso?.accion?.alPulsar());
  expect(useVestidor.getState()).toEqual(nuevo);

  // De un outfit guardado a otro no se pierde nada: no hace falta avisar.
  await pulsar('Outfit a1 artículo');
  useAvisos.setState({ aviso: null });
  await pulsar('Outfit b1 artículo');
  expect(useAvisos.getState().aviso).toBeNull();
});

it('hasta que no se leen los outfits, no dice que no hay ninguno', async () => {
  useOutfits.setState({ leidos: false });
  cerrar = await pintar(<Outfits />);
  expect(texto()).not.toContain('Viste el avatar');
  await act(async () => useOutfits.setState({ leidos: true }));
  expect(texto()).toContain('Viste el avatar');
});

it('un outfit con un artículo retirado se abre sin él y lo indica', async () => {
  const fecha = '2026-01-01T10:00:00.000Z';
  const articulos = { superior: 'sudadera-nike-just-do-it', calzado: 'botas-que-ya-no-estan' };
  useOutfits.setState({
    outfits: [{ id: 'o', nombre: 'Antiguo', creado: fecha, actualizado: fecha, articulos }],
  });
  cerrar = await pintar(<Outfits />);
  expect(texto()).toContain('1 artículo, falta 1');

  await pulsar('Antiguo1 artículo');
  expect(useVestidor.getState()).toEqual({
    puesto: { superior: 'sudadera-nike-just-do-it' },
    outfitId: 'o',
  });
  expect(texto()).toContain('Puesto');
});

it('borrar un outfit pide confirmación', async () => {
  const fecha = '2026-01-01T10:00:00.000Z';
  const articulos = { superior: 'sudadera-nike-just-do-it' };
  useOutfits.setState({
    outfits: [{ id: 'o', nombre: 'Viejo', creado: fecha, actualizado: fecha, articulos }],
  });
  cerrar = await pintar(<Outfits />);
  await pulsar('Opciones de Viejo');
  await pulsar('Borrar');
  expect(texto()).toContain('¿Borrar «Viejo»?');
  await pulsar('Cancelar');
  expect(useOutfits.getState().outfits).toHaveLength(1);

  await pulsar('Opciones de Viejo');
  await pulsar('Borrar');
  await pulsar('Borrar');
  expect(useOutfits.getState().outfits).toEqual([]);
  expect(useAvisos.getState().aviso?.texto).toBe('«Viejo» borrado');
  expect(enfocado()).toBe('H1');
});

it('no se puede renombrar un outfit que se ha borrado en otra pestaña', async () => {
  const fecha = '2026-01-01T10:00:00.000Z';
  useOutfits.setState({
    outfits: [
      { id: 'x', nombre: 'Ajeno', creado: fecha, actualizado: fecha, articulos: { calzado: 'a' } },
    ],
  });
  cerrar = await pintar(<Outfits />);
  await pulsar('Opciones de Ajeno');
  await pulsar('Renombrar');
  await escribir('De vuelta');
  await pulsar('Renombrar');
  expect(texto()).toContain('se ha borrado en otra pestaña');
  expect((await leerOutfits()).some(({ id }) => id === 'x')).toBe(false);
});
