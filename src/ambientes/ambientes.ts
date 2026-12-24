import type { Ambiente } from './tipos';

/** En el orden en que se enseñan. Los colores salen de cada sitio. */
const SITIOS: Omit<Ambiente, 'miniatura'>[] = [
  {
    id: 'estudio',
    nombre: 'Estudio',
    grupo: 'estudio',
    descripcion: 'Papel continuo que toma el tono de lo que llevas.',
    tinta: 'sistema',
    acento: '#c9b8ff',
    fondo: '#d9dade',
  },
  {
    id: 'contraluz',
    nombre: 'Contraluz',
    grupo: 'estudio',
    descripcion: 'Dos focos entre la niebla y un suelo negro que refleja.',
    tinta: 'clara',
    acento: '#ffcf9e',
    fondo: '#0b0f16',
  },
  {
    id: 'loft',
    nombre: 'Loft',
    grupo: 'estudio',
    descripcion: 'Parqué, ventanales y motas de polvo al sol.',
    tinta: 'clara',
    acento: '#90dcc9',
    fondo: '#573c33',
  },
  {
    id: 'pasarela',
    nombre: 'Pasarela',
    grupo: 'espectaculo',
    descripcion: 'Líneas de luz, público en penumbra y destellos de cámaras.',
    tinta: 'clara',
    acento: '#e6ebff',
    fondo: '#101218',
  },
  {
    id: 'neon',
    nombre: 'Neón',
    grupo: 'espectaculo',
    descripcion: 'Tubos magenta y cian sobre el asfalto mojado.',
    tinta: 'clara',
    acento: '#ff6fd0',
    fondo: '#150b22',
  },
  {
    id: 'plaza',
    nombre: 'Plaza',
    grupo: 'ciudad',
    descripcion: 'Un cruce barroco a plena luz del día.',
    tinta: 'oscura',
    acento: '#f7c383',
    fondo: '#e3d0bf',
  },
  {
    id: 'callejon',
    nombre: 'Callejón',
    grupo: 'ciudad',
    descripcion: 'Persianas con grafiti y luz de tarde.',
    tinta: 'clara',
    acento: '#ffa14b',
    fondo: '#533323',
  },
  {
    id: 'azotea',
    nombre: 'Azotea',
    grupo: 'ciudad',
    descripcion: 'Rascacielos al anochecer, con las ventanas encendiéndose.',
    tinta: 'clara',
    acento: '#faafc2',
    fondo: '#6b6980',
  },
  {
    id: 'noche',
    nombre: 'Noche',
    grupo: 'ciudad',
    descripcion: 'Una plaza mojada, casas iluminadas y lluvia fina.',
    tinta: 'clara',
    acento: '#fbc865',
    fondo: '#1d244a',
  },
  {
    id: 'metro',
    nombre: 'Metro',
    grupo: 'ciudad',
    descripcion: 'Un andén simétrico y futurista, de luz blanca.',
    tinta: 'clara',
    acento: '#76c1ff',
    fondo: '#56585c',
  },
  {
    id: 'otono',
    nombre: 'Otoño',
    grupo: 'naturaleza',
    descripcion: 'Un bosque con el sol bajo y hojas que caen.',
    tinta: 'clara',
    acento: '#ee9b5f',
    fondo: '#567574',
  },
  {
    id: 'nieve',
    nombre: 'Nieve',
    grupo: 'naturaleza',
    descripcion: 'Un sendero nevado, luz azul y copos.',
    tinta: 'oscura',
    acento: '#b3cffc',
    fondo: '#aebfdb',
  },
  {
    id: 'playa',
    nombre: 'Playa',
    grupo: 'naturaleza',
    descripcion: 'Amanecer en la orilla, con el sol en el agua.',
    tinta: 'oscura',
    acento: '#ffa88d',
    fondo: '#cfc4d3',
  },
  {
    id: 'navidad',
    nombre: 'Navidad',
    grupo: 'naturaleza',
    descripcion: 'Una plaza nevada de noche, con el árbol encendido.',
    tinta: 'clara',
    acento: '#f6e4ac',
    fondo: '#263b2e',
  },
];

const PLATOS = ['estudio', 'contraluz'];

export const AMBIENTES: readonly Ambiente[] = SITIOS.map((sitio) => ({
  ...sitio,
  miniatura: PLATOS.includes(sitio.id) ? null : `ambientes/${sitio.id}/miniatura.webp`,
}));

export const AMBIENTE_INICIAL = 'estudio';

const POR_ID = new Map(AMBIENTES.map((ambiente) => [ambiente.id, ambiente]));

export const buscarAmbiente = (id: string | null | undefined): Ambiente | undefined =>
  POR_ID.get(id ?? '');
