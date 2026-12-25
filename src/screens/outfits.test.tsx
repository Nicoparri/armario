import '@/pruebas/entorno';

import { act } from 'react';

import { guardarOutfit, leerOutfits, SIN_FILTRO } from '@/db/outfits';
import { outfit } from '@/db/outfits-de-prueba';
import { useAvisos } from '@/estado/avisos';
import { filtrarOutfitsPor } from '@/estado/filtros';
import { crearOutfit, useOutfits } from '@/estado/outfits';
import { guardarPortada } from '@/estado/portadas';
import { preferir, usePreferencias } from '@/estado/preferencias';
import { iniciarVestidor, useVestidor } from '@/estado/vestidor';
import { boton, escribir, pintar, pulsar, texto } from '@/pruebas/pantalla';
import { reposar } from '@/pruebas/reposar';
import { Outfits } from './outfits';

jest.mock('@/viewer/modelos', () => ({ cargarModelo: () => Promise.resolve(), cerrarSobrantes: () => {} }));
const mockIr = jest.fn();
jest.mock('expo-router', () => ({ router: { navigate: (ruta: unknown) => mockIr(ruta) } }));

const ZAPATILLAS = { calzado: 'zapatillas-adidas-lightstrike' };
let cerrar: () => Promise<void>;

beforeAll(() => iniciarVestidor(() => {}));

beforeEach(() => {
  mockIr.mockClear();
  useVestidor.setState({ puesto: {}, outfitId: null });
  useOutfits.setState({ outfits: [], leidos: true });
  useAvisos.setState({ aviso: null });
  filtrarOutfitsPor(SIN_FILTRO);
  preferir({ ambiente: 'estudio' });
});

afterEach(async () => {
  await cerrar();
  jest.restoreAllMocks();
});

const enfocado = () => document.activeElement?.tagName;
const cartas = () => [...document.querySelectorAll<HTMLButtonElement>('li > button')];
const nombres = () => cartas().map((carta) => carta.children[1].textContent);

/** Toca la foto de un outfit. */
const abrir = (nombre: string) =>
  act(async () => {
    cartas()
      .find((carta) => carta.children[1].textContent === nombre)!
      .click();
  });

const filtrar = (etiqueta: string) =>
  act(async () => {
    [...document.querySelectorAll<HTMLButtonElement>('[aria-label="Filtrar outfits"] button')]
      .find(({ textContent }) => textContent === etiqueta)!
      .click();
  });

it('abrir un outfit permite volver a lo que se llevaba sin guardar', async () => {
  useOutfits.setState({ outfits: [outfit('Uno'), outfit('Dos', { articulos: ZAPATILLAS })] });
  const nuevo = { puesto: { inferior: 'pantalon-nike-just-do-it' }, outfitId: null };
  useVestidor.setState(nuevo);
  cerrar = await pintar(<Outfits />);

  // Con un doble clic, o al abrir otro después, se sigue pudiendo volver a lo de antes del primero.
  await abrir('Uno');
  await abrir('Uno');
  expect(useAvisos.getState().aviso?.texto).toBe('«Uno» puesto');
  await abrir('Dos');
  const { aviso } = useAvisos.getState();
  expect(aviso).toMatchObject({ texto: '«Dos» puesto', accion: { texto: 'Deshacer' } });
  await act(async () => aviso?.accion?.alPulsar());
  expect(useVestidor.getState()).toEqual(nuevo);

  // De un outfit guardado a otro no se pierde nada: no hace falta avisar.
  await abrir('Uno');
  useAvisos.setState({ aviso: null });
  await abrir('Dos');
  expect(useAvisos.getState().aviso).toBeNull();
});

it('al ponerse un outfit, el avatar va a su sitio; si no tiene, se queda donde está', async () => {
  useOutfits.setState({
    outfits: [outfit('Bosque', { ambiente: 'otono' }), outfit('Donde sea', { articulos: ZAPATILLAS })],
  });
  cerrar = await pintar(<Outfits />);
  await abrir('Bosque');
  expect(usePreferencias.getState().ambiente).toBe('otono');
  expect(mockIr).toHaveBeenCalledWith('/');
  await abrir('Donde sea');
  expect(usePreferencias.getState().ambiente).toBe('otono');
});

it('una portada que deja de verse se vuelve a abrir', async () => {
  const direcciones: string[] = [];
  Object.assign(URL, {
    createObjectURL: () => `blob:${direcciones.push('') - 1}`,
    revokeObjectURL: () => {},
  });
  await crearOutfit('Con foto', ZAPATILLAS);
  const [{ id }] = useOutfits.getState().outfits;
  await guardarPortada(id, new Blob(['foto'], { type: 'image/jpeg' }), 'f', true);
  cerrar = await pintar(<Outfits />);
  const imagen = document.querySelector<HTMLImageElement>('img[src="blob:0"]')!;
  await act(async () => {
    imagen.dispatchEvent(new Event('error'));
    await reposar();
  });
  expect(document.querySelector('img[src="blob:1"]')).not.toBeNull();
});

it('hasta que no se leen los outfits, no dice que no hay ninguno', async () => {
  useOutfits.setState({ leidos: false });
  cerrar = await pintar(<Outfits />);
  expect(texto()).not.toContain('Viste el avatar');
  await act(async () => useOutfits.setState({ leidos: true }));
  expect(texto()).toContain('Viste el avatar');
});

it('un outfit con un artículo retirado se abre sin él y lo indica', async () => {
  const articulos = { superior: 'sudadera-nike-just-do-it', calzado: 'botas-que-ya-no-estan' };
  useOutfits.setState({ outfits: [outfit('Antiguo', { articulos })] });
  cerrar = await pintar(<Outfits />);
  expect(texto()).toContain('1 prenda, falta 1');

  await abrir('Antiguo');
  expect(useVestidor.getState()).toEqual({
    puesto: { superior: 'sudadera-nike-just-do-it' },
    outfitId: 'Antiguo',
  });
  expect(texto()).toContain('Puesto');
});

it('marcar un favorito lo pone delante, y se pueden ver solo los favoritos', async () => {
  // Con su fecha: creados aquí, uno detrás de otro, podrían caer en el mismo milisegundo y empatar.
  const outfits = [outfit('Segundo', { creado: '2026-01-02T10:00:00.000Z' }), outfit('Primero')];
  for (const nuevo of outfits) await guardarOutfit(nuevo);
  useOutfits.setState({ outfits });
  cerrar = await pintar(<Outfits />);
  expect(nombres()).toEqual(['Segundo', 'Primero']);
  await pulsar('Favorito: Primero');
  expect(nombres()).toEqual(['Primero', 'Segundo']);
  expect(boton('Favorito: Primero').getAttribute('aria-pressed')).toBe('true');

  await filtrar('Favoritos');
  expect(nombres()).toEqual(['Primero']);
  // Al desmarcarlo no queda ninguno, y se dice cómo volver a verlos todos.
  await pulsar('Favorito: Primero');
  expect(nombres()).toEqual([]);
  await pulsar('Ver todos');
  expect(nombres()).toHaveLength(2);
  expect(enfocado()).toBe('H1');
});

it('las etiquetas filtran: con dos elegidas, los que llevan las dos', async () => {
  useOutfits.setState({
    outfits: [
      outfit('Playa', { etiquetas: ['viaje', 'verano'] }),
      outfit('Nieve', { etiquetas: ['viaje'] }),
      outfit('Casa'),
    ],
  });
  cerrar = await pintar(<Outfits />);
  await filtrar('viaje');
  expect(nombres()).toEqual(['Playa', 'Nieve']);
  await filtrar('verano');
  expect(nombres()).toEqual(['Playa']);
});

it('duplicar deja una copia al lado, sin cambiar lo que se lleva puesto', async () => {
  await crearOutfit('Base', ZAPATILLAS, { etiquetas: ['casa'] });
  useVestidor.setState({ puesto: {}, outfitId: null });
  cerrar = await pintar(<Outfits />);
  await pulsar('Opciones de Base');
  await pulsar('Duplicar');
  expect(useAvisos.getState().aviso?.texto).toBe('Hay una copia de «Base»');
  expect(nombres()).toHaveLength(2);
  expect(useOutfits.getState().outfits.map(({ etiquetas }) => etiquetas)).toEqual([['casa'], ['casa']]);
  expect(useVestidor.getState().puesto).toEqual({});
});

it('se puede cambiar la ropa de un outfit por lo que se lleva puesto', async () => {
  await crearOutfit('Mudable', ZAPATILLAS);
  const [{ id }] = useOutfits.getState().outfits;
  useVestidor.setState({ puesto: { superior: 'sudadera-nike-just-do-it' }, outfitId: null });
  cerrar = await pintar(<Outfits />);
  await pulsar('Opciones de Mudable');
  await pulsar('Cambiar por lo que llevas puesto');
  const guardado = (await leerOutfits()).find((otro) => otro.id === id);
  expect(guardado?.articulos).toEqual({ superior: 'sudadera-nike-just-do-it' });
  expect(useVestidor.getState().outfitId).toBe(id);
});

it('comparar lleva a la pantalla con ese outfit ya elegido', async () => {
  useOutfits.setState({ outfits: [outfit('Uno'), outfit('Dos')] });
  cerrar = await pintar(<Outfits />);
  await pulsar('Opciones de Dos');
  await pulsar('Comparar con otro');
  expect(mockIr).toHaveBeenCalledWith({ pathname: '/comparar', params: { a: 'Dos' } });
});

it('borrar un outfit pide confirmación', async () => {
  useOutfits.setState({ outfits: [outfit('Viejo')] });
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

it('no se puede cambiar un outfit que se ha borrado en otra pestaña', async () => {
  useOutfits.setState({ outfits: [outfit('Ajeno')] });
  cerrar = await pintar(<Outfits />);
  await pulsar('Opciones de Ajeno');
  await pulsar('Editar nombre y etiquetas');
  await escribir('De vuelta');
  await pulsar('Guardar cambios');
  expect(texto()).toContain('se ha borrado en otra pestaña');
  expect((await leerOutfits()).some(({ id }) => id === 'Ajeno')).toBe(false);
});
