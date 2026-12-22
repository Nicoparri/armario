import { act, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';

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

/** Espera también a que termine lo que se guarda en la base. */
const reposar = () => new Promise((seguir) => setTimeout(seguir, 20));

export const pulsar = (nombre: string) =>
  act(async () => {
    boton(nombre).click();
    await reposar();
  });

export const escribir = (valor: string) =>
  act(async () => {
    const campo = zona.querySelector('input')!;
    // React solo se entera si se usa el método original del navegador.
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(campo, valor);
    campo.dispatchEvent(new Event('input', { bubbles: true }));
  });
