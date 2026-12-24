export type Grupo = 'estudio' | 'ciudad' | 'naturaleza' | 'espectaculo';

export const GRUPOS: Record<Grupo, string> = {
  estudio: 'Estudio',
  ciudad: 'Ciudad',
  naturaleza: 'Naturaleza',
  espectaculo: 'Espectáculo',
};

/** Un sitio en el que ver al avatar. Cómo se dibuja está en `src/viewer/ambientes/`. */
export type Ambiente = {
  /** No se reutiliza: se guarda con cada outfit. */
  id: string;
  nombre: string;
  grupo: Grupo;
  /** Una frase corta: la leen los lectores de pantalla y se ve al elegirlo. */
  descripcion: string;
  /** Color de los textos y controles que van encima. `sistema`: como el modo claro u oscuro. */
  tinta: 'clara' | 'oscura' | 'sistema';
  /** Color vivo del sitio, para los detalles de la interfaz. `#rrggbb`, legible sobre cristal oscuro. */
  acento: string;
  /** Color medio de la parte de arriba, para la barra de estado y mientras carga. */
  fondo: string;
  /** Ruta dentro de `public/`, sin `baseUrl`. Los platós no son una foto, y no tienen. */
  miniatura: string | null;
};
