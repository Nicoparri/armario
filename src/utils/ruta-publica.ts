/**
 * Única forma de construir la dirección de un archivo de `public/`.
 * Expo añade `experiments.baseUrl` a lo que genera él, pero no a estas rutas. Su servidor de
 * desarrollo, en cambio, los sirve desde la raíz.
 */
export function rutaPublica(ruta: string): string {
  const base = process.env.NODE_ENV === 'development' ? '' : (process.env.EXPO_BASE_URL ?? '');
  return `${base}/${ruta.replace(/^\/+/, '')}`;
}
