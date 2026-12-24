import { act, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';

import { base } from '@/db/base';

const zona = document.body.appendChild(document.createElement('div'));

export async function pintar(contenido: ReactNode) {
  const raiz = createRoot(zona);
  await act(async () => raiz.render(contenido));
  return () => act(async () => raiz.unmount());
}

export const texto = () => zona.textContent ?? '';

const nombreDe = (elemento: Element) =>
  elemento.getAttribute('aria-label') ?? elemento.textContent ?? '';

export function boton(nombre: string): HTMLButtonElement {
  const encontrados = [...zona.querySelectorAll('button')].filter((b) => nombreDe(b).includes(nombre));
  // El de un diálogo abierto va después en el documento y es el que se puede pulsar.
  const elegido = encontrados.at(-1);
  if (!elegido) throw new Error(`No hay ningún botón «${nombre}» en: ${texto()}`);
  return elegido;
}

const unaVuelta = () => new Promise((seguir) => setTimeout(seguir));

/**
 * Espera a que termine lo que se guarda en la base: una lectura de todo va detrás de lo pendiente.
 * Con una espera fija, fallaría a veces con el ordenador cargado.
 */
async function reposar() {
  // Dos veces: al acabar de guardar se suele leer o guardar algo más.
  for (let i = 0; i < 2; i++) {
    await unaVuelta();
    const db = await base();
    await db.transaction(db.objectStoreNames).done;
  }
  await unaVuelta();
}

export const pulsar = (nombre: string) =>
  act(async () => {
    boton(nombre).click();
    await reposar();
  });

/** Sin esperar a nada, para lo que depende del tiempo que ha pasado. */
export const soloPulsar = (nombre: string) => act(async () => boton(nombre).click());

/** Sin decir en qué campo, en el primero. */
export const escribir = (valor: string, nombre?: string) =>
  act(async () => {
    const campos = [...zona.querySelectorAll('input')];
    const campo = nombre ? campos.find(({ labels }) => labels?.[0]?.textContent === nombre) : campos[0];
    if (!campo) throw new Error(`No hay ningún campo «${nombre}» en: ${texto()}`);
    // React solo se entera si se usa el método original del navegador.
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(campo, valor);
    campo.dispatchEvent(new Event('input', { bubbles: true }));
  });
