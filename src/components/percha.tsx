import type { Articulo } from '@/catalog/tipos';
import { estaPuesto, huecoDe } from '@/catalog/vestir';
import { useVestidor } from '@/estado/vestidor';
import { useCargando } from '@/hooks/use-cargando';
import { balancear } from '@/tejido/use-balanceo';
import { rutaPublica } from '@/utils/ruta-publica';
import { Gancho } from './gancho';
import estilos from './percha.module.css';
import { probarse } from './vuelo';

type Props = {
  articulo: Articulo;
  /** Con el nombre a la vista; si no, solo lo tienen los lectores de pantalla. */
  conNombre?: boolean;
};

/** Un artículo colgado en su barra: tocarlo lo pone y volver a tocarlo lo quita. */
export function Percha({ articulo, conNombre = false }: Props) {
  const puesto = useVestidor((estado) => estaPuesto(estado.puesto, articulo));
  const cargando = useCargando(rutaPublica(articulo.model), puesto);

  return (
    <button
      type="button"
      className={estilos.percha}
      aria-pressed={puesto}
      aria-busy={cargando}
      onClick={({ currentTarget }) => {
        probarse(articulo);
        balancear(currentTarget.firstElementChild!, puesto ? -1.5 : 2.4);
      }}
      // Como al pasar la mano por delante.
      onPointerEnter={({ currentTarget, pointerType, movementX }) => {
        if (pointerType === 'mouse') {
          balancear(currentTarget.firstElementChild!, movementX < 0 ? 0.7 : -0.7);
        }
      }}
    >
      <span className={estilos.colgado} data-cuelga>
        <Gancho hueco={huecoDe(articulo)} />
        <img
          src={rutaPublica(articulo.thumb)}
          data-articulo={articulo.id}
          alt=""
          loading="lazy"
          decoding="async"
          draggable={false}
        />
      </span>
      <span className={conNombre ? estilos.nombre : 'solo-lectores'}>{articulo.name}</span>
    </button>
  );
}
