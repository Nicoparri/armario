import { rutaPublica } from '@/utils/ruta-publica';

/**
 * La tipografía va en `public/` para funcionar sin conexión. Se declara desde aquí, y no en el CSS,
 * porque su dirección lleva el prefijo de publicación.
 */
export function cargarFuente() {
  if (typeof FontFace === 'undefined') return;
  const fuente = new FontFace('Anybody', `url(${rutaPublica('fuentes/anybody.woff2')}) format('woff2')`, {
    weight: '100 900',
    stretch: '50% 150%',
    // Con otra letra, los nombres a medida se saldrían de sus etiquetas.
    display: 'block',
  });
  document.fonts.add(fuente);
  // Si falla, se queda la del sistema.
  fuente.load().catch(() => {});
}
