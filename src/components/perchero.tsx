import { useRef } from 'react';

import type { Articulo } from '@/catalog/tipos';
import { useBalanceo } from '@/tejido/use-balanceo';
import { Percha } from './percha';
import estilos from './perchero.module.css';

/** Toda la ropa colgada, en tantas barras como hagan falta. */
export function Perchero({ articulos }: { articulos: readonly Articulo[] }) {
  const lista = useRef<HTMLUListElement>(null);
  useBalanceo(lista);
  return (
    <ul ref={lista} className={estilos.perchero}>
      {articulos.map((articulo) => (
        <li key={articulo.id}>
          <Percha articulo={articulo} conNombre />
        </li>
      ))}
    </ul>
  );
}
