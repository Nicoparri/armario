import type { DatosAmbiente } from './datos';
import azotea from '@/ambientes/datos/azotea.json';
import callejon from '@/ambientes/datos/callejon.json';
import loft from '@/ambientes/datos/loft.json';
import metro from '@/ambientes/datos/metro.json';
import navidad from '@/ambientes/datos/navidad.json';
import neon from '@/ambientes/datos/neon.json';
import nieve from '@/ambientes/datos/nieve.json';
import noche from '@/ambientes/datos/noche.json';
import otono from '@/ambientes/datos/otono.json';
import pasarela from '@/ambientes/datos/pasarela.json';
import playa from '@/ambientes/datos/playa.json';
import plaza from '@/ambientes/datos/plaza.json';

/** Los ambientes con panorama. Los genera `tools/blender/ambientes.py`. */
const TODOS = {
  azotea,
  callejon,
  loft,
  metro,
  navidad,
  neon,
  nieve,
  noche,
  otono,
  pasarela,
  playa,
  plaza,
};

export const DATOS = TODOS as unknown as Partial<Record<string, DatosAmbiente>>;
