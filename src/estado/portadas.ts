import { create } from 'zustand';

import { articulosDe } from '@/catalog/vestir';
import { OutfitBorrado, type Outfit } from '@/db/outfits';
import * as guardadas from '@/db/portadas';
import type { ArchivoPortada } from '@/db/portadas';
import { huellaDe } from '@/utils/huella';

export type Portada = {
  /** Temporal: deja de valer en cuanto la portada cambia o se borra. */
  url: string;
  firma: string;
  propia: boolean;
  /** De la imagen, para saber si es la misma. */
  huella: string;
};
type Portadas = Readonly<Record<string, Portada | undefined>>;
type Estado = { portadas: Portadas; leidas: boolean };

/**
 * La portada de cada outfit, por su identificador. Mientras no estén `leidas`, que falte alguna no
 * significa nada.
 */
export const usePortadas = create<Estado>(() => ({ portadas: {}, leidas: false }));

const actuales = () => usePortadas.getState().portadas;
const direcciones = (portadas: Portadas) => Object.values(portadas).flatMap((p) => p?.url ?? []);

/** Las sustituye todas a la vez y suelta las direcciones que ya no se usan. */
function cambiar(portadas: Portadas) {
  const anteriores = direcciones(actuales());
  usePortadas.setState({ portadas });
  const enUso = direcciones(portadas);
  for (const url of anteriores) if (!enUso.includes(url)) URL.revokeObjectURL(url);
}

/** Si es la misma de antes conserva su dirección: con otra, la imagen parpadearía. */
function abrir({ datos, tipo, firma, propia }: ArchivoPortada, anterior?: Portada): Portada {
  const huella = huellaDe(datos);
  if (anterior?.huella === huella && anterior.firma === firma && anterior.propia === propia) {
    return anterior;
  }
  return { url: URL.createObjectURL(new Blob([datos], { type: tipo })), firma, propia, huella };
}

/** La app funciona igual sin portadas: si no se pueden leer, no falla ni avisa. */
export async function cargarPortadas(): Promise<void> {
  let archivos: [string, ArchivoPortada][];
  try {
    archivos = await guardadas.leerPortadas();
  } catch {
    return;
  }
  const antes = actuales();
  cambiar(Object.fromEntries(archivos.map(([id, archivo]) => [id, abrir(archivo, antes[id])])));
  usePortadas.setState({ leidas: true });
}

/** Milisegundos. Si vuelve a fallar tan pronto, es que la imagen está mal: no se insiste. */
const TREGUA = 10_000;
const reabiertas = new Map<string, number>();

/**
 * Para cuando deja de verse. Con la app en segundo plano, Safari puede olvidar las direcciones de las
 * imágenes, aunque sigan en la base: hace falta otra.
 */
export async function reabrirPortada(id: string): Promise<void> {
  const ahora = performance.now();
  if (ahora - (reabiertas.get(id) ?? -Infinity) < TREGUA) return;
  reabiertas.set(id, ahora);
  const archivo = await guardadas.leerPortada(id).catch(() => undefined);
  if (archivo) cambiar({ ...actuales(), [id]: abrir(archivo) });
}

/** Para una portada que ya está en la base. */
export const mostrarPortada = (id: string, archivo: ArchivoPortada) =>
  cambiar({ ...actuales(), [id]: abrir(archivo, actuales()[id]) });

/** Para una portada que ya no está en la base. */
export function olvidarPortada(id: string) {
  const { [id]: _, ...resto } = actuales();
  cambiar(resto);
}

/**
 * Guarda la foto de un outfit. Con `propia`, la ha elegido el usuario: no caduca y las automáticas
 * no la sustituyen. Lanza `OutfitBorrado` si el outfit ya no existe.
 */
export async function guardarPortada(
  id: string,
  foto: Blob,
  firma: string,
  propia: boolean,
): Promise<void> {
  const datos = await foto.arrayBuffer();
  const queda = await guardadas.guardarPortada(id, { datos, tipo: foto.type, firma, propia });
  if (!queda) throw new OutfitBorrado();
  mostrarPortada(id, queda);
}

/** Es la forma de volver a la automática: al faltar, se hace otra. */
export async function quitarPortada(id: string): Promise<void> {
  await guardadas.borrarPortada(id);
  olvidarPortada(id);
}

/** Lo que sale en la foto además de la ropa. */
export type Condiciones = {
  /** Para los outfits que no tienen el suyo. */
  ambiente: string;
  /** Cambia con cada cabeza importada; `null` con la del maniquí. */
  cabeza: string | null;
  /** Cambia cuando el visor dibuja de otra manera: otra luz, otra pose, otros modelos. */
  visor: string;
};

/** Dos fotos con la misma firma son iguales. Lo que ya no está en el catálogo no sale en ellas. */
export const firmaDe = (
  { articulos, ambiente }: Pick<Outfit, 'articulos' | 'ambiente'>,
  condiciones: Condiciones,
) =>
  JSON.stringify([
    condiciones.visor,
    condiciones.cabeza,
    ambiente ?? condiciones.ambiente,
    articulosDe(articulos).articulos.map(({ id }) => id),
  ]);

/** Los outfits que necesitan una foto, porque no la tienen o porque ha caducado. */
export function porFotografiar(
  outfits: readonly Outfit[],
  { portadas, leidas }: Estado,
  condiciones: Condiciones,
): Outfit[] {
  if (!leidas) return [];
  return outfits.filter((outfit) => {
    const portada = portadas[outfit.id];
    return !portada || (!portada.propia && portada.firma !== firmaDe(outfit, condiciones));
  });
}
