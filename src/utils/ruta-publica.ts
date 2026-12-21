/**
 * Única forma de construir la dirección de un archivo de `public/`.
 * Expo añade `experiments.baseUrl` a lo que genera él, pero no a estas rutas.
 */
export function rutaPublica(ruta: string): string {
  const base = process.env.EXPO_BASE_URL ?? '';
  return `${base}/${ruta.replace(/^\/+/, '')}`;
}
