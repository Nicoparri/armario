import '@/pruebas/entorno';

import { act } from 'react';

import { buscarArticulo } from '@/catalog/catalogo';
import { boton, pintar } from '@/pruebas/pantalla';
import { useEnEscena } from '@/viewer/en-escena';
import type { Plato } from '@/viewer/plato';
import { Etiquetas } from './etiquetas';

const ARTICULOS = [buscarArticulo('sudadera-nike-just-do-it')!];

it('las de la izquierda empiezan donde acaba el rótulo, aunque crezca con el nombre', async () => {
  let alCambiarDeTamano = () => {};
  const { ResizeObserver } = globalThis;
  globalThis.ResizeObserver = class {
    constructor(avisar: () => void) {
      alCambiarDeTamano = avisar;
    }
    observe() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
  const rotulo = { current: document.createElement('header') };
  const acabaEn = (bottom: number) => {
    rotulo.current.getBoundingClientRect = () => ({ bottom }) as DOMRect;
  };
  let alPintar = () => {};
  const plato = {
    quieto: true,
    mirador: { ventana: { x: 195, y: 300, ancho: 390, alto: 600 } },
    metro: () => 200,
    costuras: () => [{ x: 150, y: 90 }, { x: 240, y: 90 }],
    escuchar: (escucha: () => void) => {
      alPintar = escucha;
      return () => {};
    },
    alCambiar: () => alPintar(),
  };
  acabaEn(60);
  await act(async () => useEnEscena.setState({ plato: plato as unknown as Plato }));
  const cerrar = await pintar(<Etiquetas articulos={ARTICULOS} rotulo={rotulo} />);
  const etiqueta = boton(`Ver de cerca: ${ARTICULOS[0].name}`);
  const altura = () => Number(/, ([\d.]+)px/.exec(etiqueta.style.transform)![1]);

  alPintar();
  const conNombreCorto = altura();
  expect(conNombreCorto).toBeGreaterThan(60);
  acabaEn(210);
  alCambiarDeTamano();
  expect(altura()).toBeGreaterThan(210);
  acabaEn(60);
  alCambiarDeTamano();
  expect(altura()).toBe(conNombreCorto);

  await cerrar();
  globalThis.ResizeObserver = ResizeObserver;
  await act(async () => useEnEscena.setState({ plato: null }));
});
