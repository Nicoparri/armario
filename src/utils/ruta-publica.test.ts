import app from '../../app.json';
import { rutaPublica } from './ruta-publica';

const baseOriginal = process.env.EXPO_BASE_URL;

afterEach(() => {
  jest.replaceProperty(process, 'env', { ...process.env, NODE_ENV: 'test' });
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

  it('no lo añade con el servidor de desarrollo, que sirve desde la raíz', () => {
    jest.replaceProperty(process, 'env', {
      ...process.env,
      NODE_ENV: 'development',
      EXPO_BASE_URL: '/armario',
    });
    expect(rutaPublica('models/maniqui.glb')).toBe('/models/maniqui.glb');
  });

  it('sirve desde la raíz cuando no hay prefijo', () => {
    process.env.EXPO_BASE_URL = '';
    expect(rutaPublica('manifest.json')).toBe('/manifest.json');
    delete process.env.EXPO_BASE_URL;
    expect(rutaPublica('manifest.json')).toBe('/manifest.json');
  });
});
