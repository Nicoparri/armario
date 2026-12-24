import { buscarArticulo } from '@/catalog/catalogo';
import { HUECOS } from '@/catalog/tipos';
import { huecoDe } from '@/catalog/vestir';
import { validarCabeza } from '@/viewer/validar-glb';
import { CLAVE_CABEZA, leerCabeza, type ArchivoCabeza } from './avatar';
import { enTransaccion } from './base';
import { limpiarEtiquetas } from './etiquetas';
import { LARGO_NOMBRE, leerOutfits, type Outfit } from './outfits';
import { CLAVES, leerPreferencias, reconocer, type Preferencias } from './preferencias';

const FORMATO = 'armario-copia';
/** La que se escribe. La 1 se sigue leyendo: es la de la 1.0, sin lo que se añadió después. */
const VERSION = 2;

export type Contenido = {
  outfits: Outfit[];
  cabeza: ArchivoCabeza | null;
  /** Solo si se ha elegido alguna. Lo que no trae la copia se queda como esté en el dispositivo. */
  preferencias?: Partial<Preferencias>;
};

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

export function escribirCopia({ outfits, cabeza, preferencias }: Contenido): string {
  return JSON.stringify({
    formato: FORMATO,
    version: VERSION,
    preferencias,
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

/** Tienen que ser justo las que habría guardado la app: limpiarlas no cambia nada. */
function sonEtiquetas(valor: unknown): valor is string[] {
  if (!Array.isArray(valor) || !valor.every((etiqueta) => typeof etiqueta === 'string'))
    return false;
  const limpias = limpiarEtiquetas(valor);
  return limpias.length === valor.length && limpias.every((etiqueta, i) => etiqueta === valor[i]);
}

/** Lo que se añadió en la versión 2. */
function leerDetalles({ favorito, etiquetas, ambiente }: Record<string, unknown>) {
  if (
    typeof favorito !== 'boolean' ||
    !sonEtiquetas(etiquetas) ||
    (ambiente !== null && !esTexto(ambiente))
  ) {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  return { favorito, etiquetas, ambiente };
}

/** Copia campo a campo: nada que no se conozca llega a la base. */
function leerOutfit(valor: unknown, version: number): Outfit {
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
  const detalles =
    version === 1 ? { favorito: false, etiquetas: [], ambiente: null } : leerDetalles(valor);
  return { id, nombre, creado, actualizado, articulos: Object.fromEntries(ordenados), ...detalles };
}

function leerPreferenciasCopiadas(valor: unknown): Partial<Preferencias> | undefined {
  if (valor === undefined) return undefined;
  if (!esObjeto(valor)) throw new CopiaNoValida(NO_ES_COPIA);
  const { ambiente, movimiento } = valor;
  const elegidas = reconocer(valor);
  if (
    (ambiente !== undefined && !esTexto(ambiente)) ||
    (movimiento !== undefined && !elegidas.movimiento)
  ) {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  return elegidas;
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
  const { version } = copia;
  if (version !== 1 && version !== VERSION) {
    throw new CopiaNoValida('La copia es de otra versión de Armario. Actualiza la app y repítelo.');
  }
  const outfits = copia.outfits.map((outfit) => leerOutfit(outfit, version));
  if (new Set(outfits.map(({ id }) => id)).size !== outfits.length) {
    throw new CopiaNoValida(NO_ES_COPIA);
  }
  return {
    outfits,
    cabeza: leerCabezaCopiada(copia.cabeza),
    preferencias: version === 1 ? undefined : leerPreferenciasCopiadas(copia.preferencias),
  };
}

export async function leerContenido(): Promise<Contenido> {
  const [outfits, cabeza, preferencias] = await Promise.all([
    leerOutfits(),
    leerCabeza(),
    leerPreferencias(),
  ]);
  return {
    outfits,
    cabeza: cabeza ?? null,
    preferencias: Object.keys(preferencias).length > 0 ? preferencias : undefined,
  };
}

/** Reemplaza todo en una sola transacción: si algo falla, el dispositivo se queda como estaba. */
export const reemplazarContenido = ({ outfits, cabeza, preferencias }: Contenido): Promise<void> =>
  enTransaccion(['outfits', 'avatar', 'portadas', 'preferencias'], async (tx) => {
    const tiendaOutfits = tx.objectStore('outfits');
    const avatar = tx.objectStore('avatar');
    await tiendaOutfits.clear();
    await avatar.clear();
    for (const outfit of outfits) await tiendaOutfits.put(outfit);
    if (cabeza) await avatar.put(cabeza, CLAVE_CABEZA);

    // Quedan las de los outfits que siguen. Si ahora llevan otra ropa, su firma ya no coincide.
    const portadas = tx.objectStore('portadas');
    const siguen = new Set(outfits.map(({ id }) => id));
    for (const id of await portadas.getAllKeys()) if (!siguen.has(id)) await portadas.delete(id);

    for (const clave of CLAVES) {
      const valor = preferencias?.[clave];
      if (valor) await tx.objectStore('preferencias').put(valor, clave);
    }
  });
