import { PCFShadowMap, PerspectiveCamera, Scene, type WebGLRenderer } from 'three';

import { rutaPublica } from '@/utils/ruta-publica';
import { acabadoDe, type Acabado } from './acabados';
import { cargarImagen, cargarPanorama } from './cargar';
import { Contraluz } from './contraluz';
import type { EscenaAmbiente } from './contrato';
import type { DatosAmbiente } from './datos';
import { Entorno } from './entorno';
import { Estudio } from './estudio';
import { montarPanorama } from './panorama';
import { DATOS } from './registro';
import type { Sitio } from './sitio';

export type Archivos = { fondo: string; suelo: string | null; entorno: string };

const archivosDe = (id: string, { suelo }: DatosAmbiente): Archivos => {
  const ruta = (nombre: string) => rutaPublica(`ambientes/${id}/${nombre}`);
  return {
    fondo: ruta('fondo.webp'),
    suelo: suelo && ruta('suelo.webp'),
    entorno: ruta('entorno.hdr'),
  };
};

export async function abrirPanorama(
  id: string,
  archivos: Archivos,
  datos: DatosAmbiente,
  acabado: Acabado,
  renderer: WebGLRenderer,
  senal?: AbortSignal,
): Promise<Sitio> {
  const pedidos = [archivos.fondo, archivos.suelo].map((url) =>
    url ? cargarImagen(renderer, url, senal) : null,
  );
  try {
    const panorama = await cargarPanorama(archivos.entorno, senal);
    const [fondo, suelo] = await Promise.all(pedidos);
    senal?.throwIfAborted();
    return montarPanorama(renderer, {
      id,
      datos,
      acabado,
      texturas: { fondo: fondo!, suelo },
      entorno: new Entorno(renderer, panorama),
    });
  } catch (error) {
    // Lo que sí ha llegado, o llegue después, no se va a usar.
    for (const pedido of pedidos) pedido?.then((textura) => textura.dispose()).catch(() => {});
    throw error;
  }
}

/** Compila los sombreadores antes de enseñar el sitio, para que el cambio no dé un tirón. */
async function calentar(sitio: Sitio, renderer: WebGLRenderer): Promise<Sitio> {
  const escena = new Scene();
  sitio.montar(escena);
  await renderer.compileAsync(escena, new PerspectiveCamera());
  sitio.desmontar();
  return sitio;
}

/** Abre un ambiente. Falla si no existe o si no se han podido abrir sus archivos. */
export async function abrirAmbiente(
  id: string,
  renderer: WebGLRenderer,
  senal?: AbortSignal,
): Promise<EscenaAmbiente> {
  // El suelo lee el mapa de sombras como lo deja este tipo.
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  if (id === 'estudio') return calentar(new Estudio(renderer), renderer);
  if (id === 'contraluz') return calentar(new Contraluz(renderer), renderer);
  const datos = DATOS[id];
  if (!datos) throw new Error(`El ambiente «${id}» no tiene archivos en public/ambientes/${id}/`);
  const archivos = archivosDe(id, datos);
  return calentar(
    await abrirPanorama(id, archivos, datos, acabadoDe(id), renderer, senal),
    renderer,
  );
}
