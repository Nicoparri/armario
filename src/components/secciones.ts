import type { Href } from 'expo-router';

import type { Hueco } from '@/catalog/tipos';

/**
 * Cómo se reparte la pantalla del móvil cada sección. `flota`: el avatar ocupa todo y los mandos van
 * encima. `hoja`: el avatar queda en la parte de arriba. `pagina`: lo tapa entero. En una pantalla
 * ancha todas van en una columna a la derecha y el avatar se ve siempre.
 */
export type Reparto = 'flota' | 'hoja' | 'pagina';

type Seccion = {
  reparto: Reparto;
  /** Con la navegación a la vista. Las demás se cierran para volver a donde se estaba. */
  principal?: string;
};

/** El armario no puede estar en `/armario`: es el prefijo de publicación y Expo Router lo quitaría. */
export const SECCIONES = {
  '/': { reparto: 'flota', principal: 'Vestidor' },
  '/ropa': { reparto: 'hoja', principal: 'Armario' },
  '/outfits': { reparto: 'pagina', principal: 'Outfits' },
  '/ajustes': { reparto: 'pagina', principal: 'Ajustes' },
  '/sitio': { reparto: 'flota' },
  '/foto': { reparto: 'flota' },
  '/comparar': { reparto: 'flota' },
} as const satisfies Partial<Record<Href & string, Seccion>>;
export type Ruta = keyof typeof SECCIONES;

export const PRINCIPALES = Object.entries(SECCIONES).flatMap(([ruta, seccion]) =>
  'principal' in seccion ? [{ ruta: ruta as Ruta, nombre: seccion.principal }] : [],
);

const DESCONOCIDA: Seccion = { reparto: 'pagina', principal: '' };

export const seccionDe = (ruta: string): Seccion =>
  (SECCIONES as Partial<Record<string, Seccion>>)[ruta] ?? DESCONOCIDA;

/** Cada hueco, como se nombra a quien se viste. */
export const HUECO: Record<Hueco, string> = {
  exterior: 'Abrigo',
  superior: 'Arriba',
  cuerpo: 'Entero',
  inferior: 'Abajo',
  calzado: 'Calzado',
  cabeza: 'Cabeza',
  cara: 'Gafas',
  muneca_izq: 'Reloj',
  muneca_der: 'Pulsera',
};
