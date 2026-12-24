import { AMBIENTE_INICIAL } from '@/ambientes/ambientes';
import { articulosDe } from '@/catalog/vestir';
import type { Outfit } from '@/db/outfits';
import { crearPapel, tonoDe } from '@/theme/papel';
import { cargarAvatar, describirAvatar, urlsDe } from '@/viewer/avatar';
import { platoActual } from '@/viewer/en-escena';
import { cerrarSobrantes } from '@/viewer/modelos';
import type { Plato } from '@/viewer/plato';
import { useCabeza } from './cabeza';
import { useEscena } from './escena';
import { useOutfits } from './outfits';
import { firmaDe, guardarPortada, porFotografiar, usePortadas, type Condiciones } from './portadas';
import { useVestidor } from './vestidor';

/** Hay que subirlo cuando cambian la luz, la pose o los modelos: las portadas se repiten. */
const VISOR = '1.1.0';

/** El doble de lo que ocupan en la pantalla del móvil, para que se vean nítidas. */
const MEDIDA = { ancho: 540, alto: 720 };

/** Entre una y otra, para que la app siga respondiendo. */
const PAUSA = 80;
const descansar = () => new Promise((seguir) => setTimeout(seguir, PAUSA));

const direccionDeLaCabeza = () => useCabeza.getState().cabeza?.url ?? null;

const condiciones = (): Condiciones => ({
  // Un outfit sin sitio propio se retrata siempre en el mismo: si no, cambiarían todos a la vez.
  ambiente: AMBIENTE_INICIAL,
  cabeza: useCabeza.getState().cabeza?.huella ?? null,
  visor: VISOR,
});

export const firmaActual = (outfit: Pick<Outfit, 'articulos' | 'ambiente'>) =>
  firmaDe(outfit, condiciones());

function cerrarModelos() {
  const conjuntos = useEscena.getState().comparados ?? [useVestidor.getState().puesto];
  const enUso = conjuntos.flatMap((puesto) => [
    ...urlsDe(describirAvatar(puesto, direccionDeLaCabeza())),
  ]);
  cerrarSobrantes(new Set(enUso));
}

async function retratar(outfit: Outfit) {
  const firma = firmaActual(outfit);
  const { cargado, fallos } = await cargarAvatar(
    describirAvatar(outfit.articulos, direccionDeLaCabeza()),
  );
  const plato = platoActual();
  // Sin alguna de sus prendas, no sería su foto.
  if (fallos.length > 0 || !plato) return;
  const foto = await plato.retratar(cargado, {
    ambiente: outfit.ambiente ?? AMBIENTE_INICIAL,
    papel: crearPapel(tonoDe(articulosDe(outfit.articulos).articulos), false),
    medida: MEDIDA,
  });
  await guardarPortada(outfit.id, foto, firma, false);
}

async function retratarTodos() {
  // Con otro plató se repiten los que han fallado: puede haber sido por perder la tarjeta gráfica.
  const intentados = new Map<string, Plato | null>();
  const siguiente = () =>
    porFotografiar(useOutfits.getState().outfits, usePortadas.getState(), condiciones()).find(
      (outfit) => intentados.get(outfit.id + firmaActual(outfit)) !== platoActual(),
    );
  for (let outfit = siguiente(); outfit && platoActual(); outfit = siguiente()) {
    intentados.set(outfit.id + firmaActual(outfit), platoActual());
    // Si falla, se sigue viendo el dibujo de sus prendas, y se intentará la próxima vez.
    await retratar(outfit).catch(() => {});
    cerrarModelos();
    await descansar();
  }
  platoActual()?.terminarRetratos();
}

let enMarcha: Promise<void> | null = null;

/** Hace, de una en una, las portadas que faltan o que han caducado. */
export function retratarPendientes(): Promise<void> {
  enMarcha ??= retratarTodos().finally(() => {
    enMarcha = null;
  });
  return enMarcha;
}
