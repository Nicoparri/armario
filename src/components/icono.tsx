const TRAZOS = {
  puesto: 'M5 12.5l4.5 4.5L19 7.5',
  frente: 'M4 12a8 8 0 1 0 2.6-5.9M4 4.5v4h4',
  percha: 'M9.6 6.6a2.4 2.4 0 1 1 3.6 2.1c-.8.4-1.2.9-1.2 1.7v.4l8.4 5.6c.9.6.5 2.1-.7 2.1H4.3c-1.2 0-1.6-1.5-.7-2.1L12 10.8',
  opciones: 'M5.5 12h.01M12 12h.01M18.5 12h.01',
  cerrar: 'M6 6l12 12M18 6L6 18',
  compartir: 'M12 15V3.5M8 7l4-3.8L16 7M7 11H5.5v9h13v-9H17',
  desplegar: 'M7 10l5 5 5-5',
} as const;

type Props = { nombre: keyof typeof TRAZOS };

export function Icono({ nombre }: Props) {
  return (
    <svg
      aria-hidden="true"
      width="1.375em"
      height="1.375em"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={nombre === 'opciones' ? 2.6 : 1.7}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={TRAZOS[nombre]} />
    </svg>
  );
}
