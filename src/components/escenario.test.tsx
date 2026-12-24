import '@/pruebas/entorno';

import { act, type ComponentProps } from 'react';

import { mirar, useEscena } from '@/estado/escena';
import { leerGuardado, useInicio } from '@/estado/inicio';
import { useOutfits } from '@/estado/outfits';
import { preferir, usePreferencias } from '@/estado/preferencias';
import { tocar, useVestidor } from '@/estado/vestidor';
import { boton, pintar, pulsar, texto } from '@/pruebas/pantalla';
import { buscarArticulo } from '@/catalog/catalogo';
import type { Hueco } from '@/catalog/tipos';
import { useEnEscena } from '@/viewer/en-escena';
import type { Plato } from '@/viewer/plato';
import type { Visor } from '@/viewer/visor';
import { Avisos } from './avisos';
import { Escenario } from './escenario';

let mockVisor: ComponentProps<typeof Visor>;
jest.mock('@/viewer/visor', () => ({
  Visor: (props: typeof mockVisor) => {
    mockVisor = props;
    return null;
  },
}));

jest.mock('@/viewer/modelos', () => ({ cargarModelo: () => Promise.resolve() }));
const mockIr = jest.fn();
jest.mock('expo-router', () => ({ router: { navigate: (ruta: string) => mockIr(ruta) } }));

const sudadera = buscarArticulo('sudadera-nike-just-do-it')!;
const zapatillas = buscarArticulo('zapatillas-adidas-lightstrike')!;
const hayBoton = (nombre: string) =>
  [...document.querySelectorAll('button')].some((b) => b.textContent === nombre);
const poner = (articulo: typeof sudadera) => act(async () => tocar(articulo));
let cerrar: () => Promise<void>;

beforeEach(async () => {
  useVestidor.setState({ puesto: {}, outfitId: null });
  useInicio.setState({ listo: true, bloqueada: false, fallo: false });
  cerrar = await pintar(
    <>
      <Escenario oculto={false} conMandos />
      <Avisos />
    </>,
  );
});

afterEach(() => cerrar());

it('cuenta lo que lleva puesto a quien no ve el avatar', async () => {
  expect(texto()).toContain('Lleva puesto: nada, solo la ropa interior.');
  await poner(sudadera);
  expect(texto()).toContain('Lleva puesto: Sudadera Nike Just Do It.');
});

it('después de quitar la ropa se puede deshacer, pero no si ya se ha puesto otra cosa', async () => {
  await poner(sudadera);
  boton('Quitar toda la ropa').focus();
  await pulsar('Quitar toda la ropa');
  expect(document.activeElement).toBe(boton('Vista inicial'));
  await pulsar('Deshacer');
  expect(useVestidor.getState().puesto).toEqual({ superior: sudadera.id });

  await pulsar('Quitar toda la ropa');
  expect(hayBoton('Deshacer')).toBe(true);
  await poner(zapatillas);
  expect(hayBoton('Deshacer')).toBe(false);
});

it('lo que no se puede cargar deja de estar puesto, y se puede reintentar', async () => {
  await poner(sudadera);
  await poner(zapatillas);
  await act(async () => mockVisor.alFallar([sudadera.id]));
  expect(texto()).toContain('No se ha podido cargar: Sudadera Nike Just Do It.');
  expect(useVestidor.getState().puesto).toEqual({ calzado: zapatillas.id });
  await pulsar('Reintentar');
  expect(useVestidor.getState().puesto).toEqual({ superior: sudadera.id, calzado: zapatillas.id });
});

it('si no se puede abrir un sitio, vuelve al estudio y deja reintentarlo', async () => {
  await act(async () => preferir({ ambiente: 'otono' }));
  await act(async () => mockVisor.alFallarAmbiente('otono'));
  expect(usePreferencias.getState().ambiente).toBe('estudio');
  expect(texto()).toContain('No se ha podido abrir «Otoño».');
  await pulsar('Reintentar');
  expect(usePreferencias.getState().ambiente).toBe('otono');
  await act(async () => preferir({ ambiente: 'estudio' }));
});

it('tocar una parte la acerca y el avatar se la mira; otra vez, o alejarse a mano, lo enseña entero', async () => {
  const [camara, pedir] = [jest.fn(), jest.fn()];
  await act(async () => useEnEscena.setState({ plato: { mirar: camara, pedir } as unknown as Plato }));
  const tocarParte = (hueco: Hueco) => act(async () => mockVisor.alTocar!({ cual: 0, hueco }));
  const alejarse = () => act(async () => mockVisor.alAlejarse());
  const mirado = () => useEscena.getState().hueco;

  await tocarParte('superior');
  expect(mirado()).toBe('superior');
  await tocarParte('superior');
  expect(mirado()).toBeNull();
  expect(pedir.mock.calls).toEqual([['mirarseLaRopa']]);
  await tocarParte('calzado');
  await alejarse();
  expect(mirado()).toBeNull();
  expect(camara).toHaveBeenLastCalledWith(null);

  // Lo que se acerca o se aleja a mano sin mirar nada en concreto no se corrige.
  camara.mockClear();
  await alejarse();
  expect(camara).not.toHaveBeenCalled();
  // Pero pedir una parte mueve la cámara aunque ya fuera la elegida.
  await act(async () => mirar(null));
  expect(camara).toHaveBeenCalledWith(null);
  await act(async () => useEnEscena.setState({ plato: null }));
});

it('el avatar saluda al abrir la app y al volver a ella después de un rato', async () => {
  const pedir = jest.fn();
  await act(async () =>
    useEnEscena.setState({ plato: { mirar: () => {}, pedir } as unknown as Plato }),
  );
  jest.useFakeTimers();
  const estado = jest.spyOn(document, 'visibilityState', 'get');
  const ausentarse = (minutos: number) => {
    for (const [ahora, espera] of [['hidden', minutos * 60_000], ['visible', 1000]] as const) {
      estado.mockReturnValue(ahora);
      document.dispatchEvent(new Event('visibilitychange'));
      jest.advanceTimersByTime(espera);
    }
  };
  mockVisor.alEstrenar();
  jest.advanceTimersByTime(1000);
  expect(pedir.mock.calls).toEqual([['saludar']]);
  // Un momento fuera, o un lienzo nuevo, no es volver.
  ausentarse(1);
  mockVisor.alEstrenar();
  jest.advanceTimersByTime(1000);
  expect(pedir).toHaveBeenCalledTimes(1);
  ausentarse(10);
  expect(pedir).toHaveBeenCalledTimes(2);

  jest.useRealTimers();
  estado.mockRestore();
  await act(async () => useEnEscena.setState({ plato: null }));
});

it('sus botones llevan a elegir sitio y a hacer una foto', async () => {
  await pulsar('Cambiar de sitio. Ahora: Estudio');
  await pulsar('Hacer una foto');
  expect(mockIr.mock.calls).toEqual([['/sitio'], ['/foto']]);
});

it('si otra pestaña bloquea los datos, lo explica mientras dure', async () => {
  await act(async () => useInicio.setState({ listo: false, bloqueada: true }));
  expect(texto()).toContain('Cierra las demás pestañas');
  await act(async () => useInicio.setState({ listo: true, bloqueada: false }));
  expect(texto()).not.toContain('Cierra las demás pestañas');
});

it('si no se puede leer lo guardado, lo dice hasta que se consigue', async () => {
  const leer = jest.spyOn(IDBObjectStore.prototype, 'getAll').mockImplementation(() => {
    throw new DOMException('pasajero', 'UnknownError');
  });
  await act(async () => leerGuardado());
  expect(texto()).toContain('No se ha podido leer lo guardado');
  leer.mockRestore();
  await pulsar('Reintentar');
  expect(texto()).not.toContain('No se ha podido leer');
  expect(useOutfits.getState().leidos).toBe(true);
});
