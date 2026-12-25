import 'fake-indexeddb/auto';
import { readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { deserialize, serialize } from 'node:v8';

import { lecturas } from './reposar';

/**
 * Lo que le falta a jsdom para probar pantallas. Se importa lo primero, antes que ningún
 * componente: las hojas de estilo se sustituyen al importarse este archivo.
 */
const FUENTES = resolve(__dirname, '..');
for (const ruta of readdirSync(FUENTES, { recursive: true, encoding: 'utf8' })) {
  if (ruta.endsWith('.css')) jest.doMock(resolve(FUENTES, ruta), () => ({}));
}

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
globalThis.structuredClone ??= (valor: unknown) => deserialize(serialize(valor));
Blob.prototype.arrayBuffer ??= function (this: Blob) {
  const lectura = new Promise<ArrayBuffer>((seguir, fallar) => {
    const lector = new FileReader();
    lector.onload = () => seguir(lector.result as ArrayBuffer);
    lector.onerror = () => fallar(lector.error);
    lector.readAsArrayBuffer(this);
  }).finally(() => lecturas.delete(lectura));
  lecturas.add(lectura);
  return lectura;
};
if (!('randomUUID' in crypto)) {
  Object.assign(crypto, { randomUUID: () => `id-${Math.random().toString(36).slice(2)}` });
}
window.matchMedia = (media: string) =>
  ({ media, matches: false, addEventListener() {}, removeEventListener() {} }) as never;
// Aquí nada ocupa sitio: ni cambia de tamaño ni se desplaza.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
globalThis.CSS ??= { escape: (texto: string) => texto } as typeof CSS;
Element.prototype.scrollTo ??= () => {};
Element.prototype.scrollIntoView ??= () => {};
// Como el navegador: al abrirse, el foco va a lo primero que se puede pulsar.
HTMLDialogElement.prototype.showModal = function () {
  this.open = true;
  this.querySelector('button')?.focus();
};
HTMLDialogElement.prototype.close = function () {
  this.open = false;
};
