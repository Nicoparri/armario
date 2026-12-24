import type { Ambiente } from '@/ambientes/tipos';
import { articulosDe } from '@/catalog/vestir';
import { useVestidor } from '@/estado/vestidor';
import { useOscuro } from '@/hooks/use-media';
import { crearPapel, tonoDe } from '@/theme/papel';
import { rutaPublica } from '@/utils/ruta-publica';
import estilos from './vista-de-sitio.module.css';

/** Un sitio en pequeño, sin el avatar. Ocupa todo el hueco que le den. */
export function VistaDeSitio({ ambiente }: { ambiente: Ambiente }) {
  return ambiente.miniatura ? (
    <img
      className={estilos.vista}
      src={rutaPublica(ambiente.miniatura)}
      alt=""
      decoding="async"
      draggable={false}
    />
  ) : (
    <Plato id={ambiente.id} />
  );
}

/** Los platós no son una foto: se dibujan igual que en grande, con los colores que tengan ahora. */
function Plato({ id }: { id: string }) {
  const oscuro = useOscuro();
  const tono = useVestidor((estado) => tonoDe(articulosDe(estado.puesto).articulos));
  const { centro, borde } = crearPapel(tono, oscuro);
  return (
    <span
      className={`${estilos.vista} ${id === 'estudio' ? estilos.papel : estilos.focos}`}
      style={{ '--centro': centro, '--borde': borde }}
    />
  );
}
