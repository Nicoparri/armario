import { useEffect, type RefObject } from 'react';

import { estaQuieto } from '@/hooks/use-quieto';
import { Balanceo } from './balanceo';

/** Lo que cuelga lleva este atributo; el resto de la percha no se mueve. */
export const CUELGA = 'data-cuelga';
const AVISO = 'balancear';

/** Lo larga que es una percha, en píxeles: a más larga, menos se nota el tirón de la barra. */
const LARGO = 260;
/** Lo que se deja notar, por muy deprisa que se deslice. En píxeles por segundo cada segundo. */
const TIRON = 9000;

const balanceos = new WeakMap<Element, Balanceo>();
let siguiente = 0;

function balanceoDe(percha: Element): Balanceo {
  let balanceo = balanceos.get(percha);
  if (!balanceo) {
    // Repartidos con la razón áurea: dos vecinas nunca van a la vez.
    balanceo = new Balanceo((siguiente++ * 0.618) % 1);
    balanceos.set(percha, balanceo);
  }
  return balanceo;
}

/** Le da un golpe a una percha, en radianes por segundo. */
export function balancear(percha: Element, golpe: number) {
  if (estaQuieto()) return;
  balanceoDe(percha).empujar(golpe);
  percha.dispatchEvent(new CustomEvent(AVISO, { bubbles: true }));
}

/** Mueve las perchas de una barra cuando se desliza o se las toca. Paradas, no gasta nada. */
export function useBalanceo(barra: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const elemento = barra.current;
    if (!elemento) return;
    let cuadro = 0;
    let antes = 0;
    let lugar = elemento.scrollLeft;
    let velocidad = 0;

    const mover = (ahora: number) => {
      const segundos = Math.min(0.05, Math.max(0.001, (ahora - antes) / 1000));
      antes = ahora;
      const nueva = (elemento.scrollLeft - lugar) / segundos;
      const tiron = Math.max(-TIRON, Math.min(TIRON, (nueva - velocidad) / segundos)) / LARGO;
      lugar = elemento.scrollLeft;
      velocidad = nueva;
      let sigue = nueva !== 0;
      for (const percha of elemento.querySelectorAll<HTMLElement>(`[${CUELGA}]`)) {
        const balanceo = balanceoDe(percha);
        if (balanceo.avanzar(segundos, tiron)) sigue = true;
        percha.style.rotate = `${balanceo.grados.toFixed(2)}deg`;
      }
      cuadro = sigue ? requestAnimationFrame(mover) : 0;
    };
    const despertar = () => {
      if (cuadro || estaQuieto()) return;
      antes = performance.now();
      cuadro = requestAnimationFrame(mover);
    };

    // Recién colgadas, todavía se mueven.
    for (const percha of elemento.querySelectorAll(`[${CUELGA}]`)) balancear(percha, 0.9);
    despertar();
    elemento.addEventListener('scroll', despertar, { passive: true });
    elemento.addEventListener(AVISO, despertar);
    return () => {
      cancelAnimationFrame(cuadro);
      elemento.removeEventListener('scroll', despertar);
      elemento.removeEventListener(AVISO, despertar);
    };
  }, [barra]);
}
