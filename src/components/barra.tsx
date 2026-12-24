import { useEffect, useRef } from 'react';

import type { Articulo, Hueco } from '@/catalog/tipos';
import { estaQuieto } from '@/hooks/use-quieto';
import { useBalanceo } from '@/tejido/use-balanceo';
import estilos from './barra.module.css';
import { Percha } from './percha';
import { HUECO } from './secciones';

type Grupo = { hueco: Hueco; articulos: readonly Articulo[] };
type Props = {
  grupos: readonly Grupo[];
  /** Se acerca a ese grupo y apaga los demás. */
  elegido?: Hueco | null;
  conNombres?: boolean;
};

/** Barra de un perchero, con luz, de la que cuelga la ropa. Si no cabe, se desliza. */
export function Barra({ grupos, elegido = null, conNombres }: Props) {
  const riel = useRef<HTMLDivElement>(null);
  useBalanceo(riel);
  // Puede ser una parte para la que no hay nada, como la cara: entonces no se apaga ninguno.
  const hayElegido = grupos.some(({ hueco }) => hueco === elegido);

  useEffect(() => {
    const elemento = riel.current;
    const grupo = elemento?.querySelector<HTMLElement>(`[data-hueco="${elegido}"]`);
    if (!elemento || !grupo) return;
    const left = grupo.offsetLeft - (elemento.clientWidth - grupo.offsetWidth) / 2;
    elemento.scrollTo({ left, behavior: estaQuieto() ? 'auto' : 'smooth' });
  }, [elegido]);

  return (
    <div className={estilos.barra}>
      <div ref={riel} className={estilos.riel}>
        {grupos.map(({ hueco, articulos }) => (
          <ul
            key={hueco}
            className={estilos.grupo}
            aria-label={HUECO[hueco]}
            data-hueco={hueco}
            data-apagado={hayElegido && elegido !== hueco}
          >
            {articulos.map((articulo) => (
              <li key={articulo.id}>
                <Percha articulo={articulo} conNombre={conNombres} />
              </li>
            ))}
          </ul>
        ))}
      </div>
    </div>
  );
}
