import { create } from 'zustand';

import { borrarCabeza, guardarCabeza, leerCabeza, type ArchivoCabeza } from '@/db/avatar';
import { pedirPersistencia } from '@/db/base';
import { cargarModelo, olvidarModelo } from '@/viewer/modelos';
import { DEMASIADO_GRANDE, TAMANO_MAXIMO, validarCabeza } from '@/viewer/validar-glb';

/** La dirección es temporal y solo existe en este dispositivo. */
export const useCabeza = create<{ cabeza: { nombre: string; url: string } | null }>(() => ({
  cabeza: null,
}));

const crearUrl = (datos: ArrayBuffer) =>
  URL.createObjectURL(new Blob([datos], { type: 'model/gltf-binary' }));

function soltar(url: string) {
  olvidarModelo(url);
  URL.revokeObjectURL(url);
}

function mostrar(cabeza: { nombre: string; url: string } | null) {
  const anterior = useCabeza.getState().cabeza;
  useCabeza.setState({ cabeza });
  // El visor sigue usando la anterior hasta que carga la nueva.
  if (anterior) setTimeout(() => soltar(anterior.url), 5000);
}

export async function cargarCabeza() {
  const archivo = await leerCabeza();
  mostrar(archivo ? { nombre: archivo.nombre, url: crearUrl(archivo.datos) } : null);
}

/** Un archivo puede cumplir el contrato y estar dañado por dentro: solo se sabe al abrirlo. */
async function abrir(datos: ArrayBuffer): Promise<string | null> {
  const url = crearUrl(datos);
  try {
    await cargarModelo(url);
    return url;
  } catch {
    soltar(url);
    return null;
  }
}

/** Para una cabeza que todavía no se va a mostrar. */
export async function sePuedeAbrir(datos: ArrayBuffer): Promise<boolean> {
  const url = await abrir(datos);
  if (url) soltar(url);
  return url !== null;
}

/** El máximo que admite la copia de seguridad. */
const LARGO_NOMBRE = 200;

/** Devuelve el motivo del rechazo, o `null` si ha quedado guardada. */
export async function importarCabeza(archivo: File): Promise<string | null> {
  // Antes de leerlo: un vídeo elegido por error no cabe en la memoria del móvil.
  if (archivo.size > TAMANO_MAXIMO) return DEMASIADO_GRANDE;
  let guardar: ArchivoCabeza;
  try {
    guardar = { nombre: archivo.name.slice(0, LARGO_NOMBRE), datos: await archivo.arrayBuffer() };
  } catch {
    return 'No se ha podido leer el archivo.';
  }
  const motivo = validarCabeza(guardar.datos);
  if (motivo) return motivo;

  const url = await abrir(guardar.datos);
  if (!url) return 'El modelo está dañado y no se puede abrir.';
  try {
    await guardarCabeza(guardar);
  } catch {
    soltar(url);
    return 'No se ha podido guardar en este dispositivo. Comprueba que queda espacio libre.';
  }
  mostrar({ nombre: guardar.nombre, url });
  pedirPersistencia();
  return null;
}

export async function quitarCabeza() {
  await borrarCabeza();
  mostrar(null);
}
