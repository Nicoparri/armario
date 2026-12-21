import app from '../../app.json';
import { rutaPublica } from './ruta-publica';

const baseOriginal = process.env.EXPO_BASE_URL;

afterEach(() => {
  if (baseOriginal === undefined) delete process.env.EXPO_BASE_URL;
  else process.env.EXPO_BASE_URL = baseOriginal;
});

describe('rutaPublica', () => {
  it('añade el prefijo con el que se publica la web', () => {
    process.env.EXPO_BASE_URL = app.expo.experiments.baseUrl;
    expect(rutaPublica('models/maniqui.glb')).toBe('/armario/models/maniqui.glb');
  });

  it('acepta rutas que ya empiezan por barra', () => {
    process.env.EXPO_BASE_URL = '/armario';
    expect(rutaPublica('/thumbs/gorra.webp')).toBe('/armario/thumbs/gorra.webp');
  });

  it('sirve desde la raíz cuando no hay prefijo', () => {
    process.env.EXPO_BASE_URL = '';
    expect(rutaPublica('manifest.json')).toBe('/manifest.json');
    delete process.env.EXPO_BASE_URL;
    expect(rutaPublica('manifest.json')).toBe('/manifest.json');
  });
});
