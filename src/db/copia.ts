import { buscarArticulo } from '@/catalog/catalogo';
import { HUECOS } from '@/catalog/tipos';
import { huecoDe } from '@/catalog/vestir';
import { validarCabeza } from '@/viewer/validar-glb';
import { CLAVE_CABEZA, leerCabeza, type ArchivoCabeza } from './avatar';
import { base } from './base';
import { LARGO_NOMBRE, leerOutfits, type Outfit } from './outfits';

const FORMATO = 'armario-copia';
const VERSION = 1;

export type Contenido = { outfits: Outfit[]; cabeza: ArchivoCabeza | null };

/** Motivo por el que no se puede restaurar, listo para mostrarse. */
export class CopiaNoValida extends Error {}

const NO_ES_COPIA = 'El archivo no es una copia de seguridad de Armario o está dañado.';

function aBase64(datos: ArrayBuffer): string {
  const bytes = new Uint8Array(datos);
  const trozos: string[] = [];
  // Por trozos: pasar millones de argumentos de una vez desborda la pila.
  for (let i = 0; i < bytes.length; i += 0x8000) {
    trozos.push(String.fromCharCode(...bytes.subarray(i, i + 0x8000)));
  }
  return btoa(trozos.join(''));
}

function deBase64(texto: string): ArrayBuffer {
  const binario = atob(texto);
  const bytes = new Uint8Array(binario.length);
  for (let i = 0; i < binario.length; i++) bytes[i] = binario.charCodeAt(i);
  return bytes.buffer;
}

export function escribirCopia({ outfits, cabeza }: Contenido): string {
  return JSON.stringify({
    formato: FORMATO,
    version: VERSION,
    outfits,
    cabeza: cabeza && { nombre: cabeza.nombre, datos: aBase64(cabeza.datos) },
  });
}

const esObjeto = (valor: unknown): valor is Record<string, unknown> =>
  typeof valor === 'object' && valor !== null && !Array.isArray(valor);

const esTexto = (valor: unknown, maximo = 200): valor is string =>
  typeof valor === 'string' && valor.trim() !== '' && valor.length <= maximo;

const esFecha = (valor: unknown): valor is string =>
  esTexto(valor) && !Number.isNaN(Date.parse(valor));

/** Copia campo a campo: nada que no se conozca llega a la base. */
function leerOutfit(valor: unknown): Outfit {
  if (!esObjeto(valor) || !esObjeto(valor.articulos)) throw new CopiaNoValida(NO_ES_COPIA);
  const { id, nombre, creado, actualizado, articulos } = valor;
  const huecos = Object.entries(articulos);
  const correcto =
    huecos.length > 0 &&
    huecos.every(([hueco, a]) => (HUECOS as readonly string[]).includes(hueco) && esTexto(a));
  if (
    !esTexto(id) ||
    !esTexto(nombre, LARGO_NOMBRE) ||
    !esFecha(creado) ||
    !esFecha(actualizado) ||
    !correcto
  ) {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  // Cada artículo va a su hueco, diga lo que diga el archivo.
  const ordenados = huecos.map(([hueco, a]) => {
    const articulo = buscarArticulo(a as string);
    return [articulo ? huecoDe(articulo) : hueco, a];
  });
  return { id, nombre, creado, actualizado, articulos: Object.fromEntries(ordenados) };
}

function leerCabezaCopiada(valor: unknown): ArchivoCabeza | null {
  if (valor === null) return null;
  if (!esObjeto(valor) || !esTexto(valor.nombre) || typeof valor.datos !== 'string') {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  let datos: ArrayBuffer;
  try {
    datos = deBase64(valor.datos);
  } catch {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  const motivo = validarCabeza(datos);
  if (motivo) throw new CopiaNoValida(`La cabeza de la copia no se puede usar. ${motivo}`);
  return { nombre: valor.nombre, datos };
}

/** Comprueba el archivo entero antes de que se toque nada. Lanza `CopiaNoValida`. */
export function leerCopia(texto: string): Contenido {
  let copia: unknown;
  try {
    copia = JSON.parse(texto);
  } catch {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  if (!esObjeto(copia) || copia.formato !== FORMATO || !Array.isArray(copia.outfits)) {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  if (copia.version !== VERSION) {
    throw new CopiaNoValida('La copia es de otra versión de Armario. Actualiza la app y repítelo.');
  }
  const outfits = copia.outfits.map(leerOutfit);
  if (new Set(outfits.map(({ id }) => id)).size !== outfits.length) {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  return { outfits, cabeza: leerCabezaCopiada(copia.cabeza) };
}

export async function leerContenido(): Promise<Contenido> {
  const [outfits, cabeza] = await Promise.all([leerOutfits(), leerCabeza()]);
  return { outfits, cabeza: cabeza ?? null };
}

/** Reemplaza todo en una sola transacción: si algo falla, el dispositivo se queda como estaba. */
export async function reemplazarContenido({ outfits, cabeza }: Contenido): Promise<void> {
  const tx = (await base()).transaction(['outfits', 'avatar'], 'readwrite');
  const tiendaOutfits = tx.objectStore('outfits');
  const avatar = tx.objectStore('avatar');
  // Si falla antes de esperarla, su rechazo quedaría sin atender.
  tx.done.catch(() => {});
  try {
    await tiendaOutfits.clear();
    await avatar.clear();
    for (const outfit of outfits) await tiendaOutfits.put(outfit);
    if (cabeza) await avatar.put(cabeza, CLAVE_CABEZA);
    await tx.done;
  } catch (error) {
    try {
      tx.abort();
    } catch {
      // Ya la había anulado el navegador.
    }
    throw error;
  }
}
