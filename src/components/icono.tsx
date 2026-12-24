const TRAZOS = {
  puesto: 'M5 12.5l4.5 4.5L19 7.5',
  frente: 'M4 12a8 8 0 1 0 2.6-5.9M4 4.5v4h4',
  percha:
    'M9.6 6.6a2.4 2.4 0 1 1 3.6 2.1c-.8.4-1.2.9-1.2 1.7v.4l8.4 5.6c.9.6.5 2.1-.7 2.1H4.3c-1.2 0-1.6-1.5-.7-2.1L12 10.8',
  opciones: 'M5.5 12h.01M12 12h.01M18.5 12h.01',
  cerrar: 'M6 6l12 12M18 6L6 18',
  compartir: 'M12 15V3.5M8 7l4-3.8L16 7M7 11H5.5v9h13v-9H17',
  descargar: 'M12 3.5V15M8 11.3l4 3.8 4-3.8M4.5 19.5h15',
  desplegar: 'M7 10l5 5 5-5',
  volver: 'M19 12H5.5M11 6l-6 6 6 6',
  mas: 'M12 5.5v13M5.5 12h13',
  camara:
    'M3.5 8.2h3.9l1.7-2.7h5.8l1.7 2.7h3.9v10.3h-17zM12 10a3.2 3.2 0 1 0 0 6.4 3.2 3.2 0 0 0 0-6.4z',
  favorito:
    'M12 3.8l2.5 5.3 5.8.7-4.3 4 1.1 5.7L12 16.7l-5.1 2.8L8 13.8l-4.3-4 5.8-.7z',
  comparar: 'M12 3.5v17M8.5 7H4v10h4.5M15.5 7H20v10h-4.5',
  etiqueta: 'M12.5 4H20v7.5l-8.3 8.3-7.5-7.5zM16.2 7.8h.01',
  duplicar: 'M8.5 8.5h11v11h-11zM15.5 8.5v-4h-11v11h4',
  lapiz: 'M4.5 19.5l.9-4L16 4.9l3.1 3.1L8.5 18.6zM13.6 7.3l3.1 3.1',
  papelera: 'M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5h9l1-12.5',
  cambiar: 'M4 8.5h14.5M15 5l3.6 3.5L15 12M20 15.5H5.5M9 12l-3.6 3.5L9 19',
} as const;
export type NombreIcono = keyof typeof TRAZOS;

/** Los puntos sueltos se dibujan como trazos de largo cero: necesitan más grosor. */
const GRUESOS: Partial<Record<NombreIcono, number>> = { opciones: 2.6 };

export function Icono({ nombre, relleno = false }: { nombre: NombreIcono; relleno?: boolean }) {
  return (
    <svg
      aria-hidden="true"
      width="1.375em"
      height="1.375em"
      viewBox="0 0 24 24"
      fill={relleno ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth={GRUESOS[nombre] ?? 1.7}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={TRAZOS[nombre]} />
    </svg>
  );
}
