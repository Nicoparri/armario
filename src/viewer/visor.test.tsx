import '@/pruebas/entorno';

import { crearPapel } from '@/theme/papel';
import { pintar, pulsar, texto } from '@/pruebas/pantalla';
import { SIN_MARGENES } from './orbita';
import { Visor } from './visor';

let mockSinWebGL = false;
jest.mock('@react-three/fiber', () => ({
  Canvas: () => {
    if (mockSinWebGL) throw new Error('Error creating WebGL context.');
    return 'lienzo';
  },
}));
jest.mock('./avatar', () => ({ cargarAvatar: () => new Promise(() => {}) }));

const visor = (
  <Visor
    avatares={[{ maniqui: 'maniqui.glb', cabeza: null, ocultos: [], piezas: [] }]}
    proximos={[]}
    ambiente="estudio"
    papel={crearPapel(null, false)}
    margenes={SIN_MARGENES}
    pose={null}
    quieto={false}
    oculto={false}
    etiqueta="Vista del avatar"
    siguientes={[]}
    alFallar={() => {}}
    alFallarAmbiente={() => {}}
    alAlejarse={() => {}}
    alEstrenar={() => {}}
  />
);

it('si WebGL falla un momento, se puede reintentar sin recargar la app', async () => {
  // React escribe en la consola cada error que recoge un componente.
  jest.spyOn(console, 'error').mockImplementation(() => {});
  mockSinWebGL = true;
  const cerrar = await pintar(visor);
  expect(texto()).toContain('No se ha podido mostrar el avatar en 3D.');

  mockSinWebGL = false;
  await pulsar('Reintentar');
  expect(texto()).toContain('lienzo');
  expect(texto()).not.toContain('No se ha podido');
  await cerrar();
});
