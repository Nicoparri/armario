import type { Articulo } from '@/catalog/tipos';
import { huecoDe } from '@/catalog/vestir';
import { useOscuro } from '@/hooks/use-media';
import { crearPapel, tonoDe } from '@/theme/papel';
import { rutaPublica } from '@/utils/ruta-publica';
import estilos from './conjunto.module.css';

/** Las prendas de un outfit colocadas sobre su papel, como en una foto desde arriba. */
export function Conjunto({ articulos }: { articulos: readonly Articulo[] }) {
  const { ficha } = crearPapel(tonoDe(articulos), useOscuro());
  return (
    <span className={estilos.conjunto} style={{ '--ficha': ficha }} data-solo={articulos.length === 1}>
      {articulos.map((articulo) => (
        <img
          key={articulo.id}
          data-hueco={huecoDe(articulo)}
          src={rutaPublica(articulo.thumb)}
          alt=""
          decoding="async"
          draggable={false}
        />
      ))}
    </span>
  );
}
