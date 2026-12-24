/** @jest-environment node */
import { PerspectiveCamera, Scene, type WebGLRenderer } from 'three';

import type { EscenaAmbiente } from './ambientes/contrato';
import { fotografiar } from './fotos';

it('sin tarjeta gráfica falla, en lugar de dar una foto negra', async () => {
  // Como en Safari: no hay errores al pintar ni al leer, y los píxeles se quedan a cero.
  const renderer = {
    setRenderTarget() {},
    render() {},
    readRenderTargetPixelsAsync: async () => {},
    getContext: () => ({ isContextLost: () => true }),
  } as unknown as WebGLRenderer;
  const ambiente = { preparar() {} } as unknown as EscenaAmbiente;
  const toma = { renderer, escena: new Scene(), camara: new PerspectiveCamera(), ambiente };
  await expect(fotografiar(toma, { ancho: 4, alto: 4 }, 0.9)).rejects.toThrow('contexto WebGL');
});
