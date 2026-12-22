import type { Articulo } from '@/catalog/tipos';
import { estaPuesto } from '@/catalog/vestir';
import { tocar, useVestidor } from '@/estado/vestidor';
import { useCargando } from '@/hooks/use-cargando';
import { useOscuro } from '@/hooks/use-media';
import { crearPapel, tonoDe } from '@/theme/papel';
import { rutaPublica } from '@/utils/ruta-publica';
import estilos from './ficha.module.css';
import { Icono } from './icono';

/** Artículo del catálogo: tocarlo lo pone y volver a tocarlo lo quita. */
export function Ficha({ articulo }: { articulo: Articulo }) {
  const puesto = useVestidor((estado) => estaPuesto(estado.puesto, articulo));
  const cargando = useCargando(rutaPublica(articulo.model), puesto);
  const oscuro = useOscuro();
  const papel = puesto ? { '--ficha': crearPapel(tonoDe([articulo]), oscuro).ficha } : undefined;

  return (
    <button
      type="button"
      className={estilos.ficha}
      aria-pressed={puesto}
      aria-busy={cargando}
      onClick={() => tocar(articulo)}
    >
      <span className={estilos.papel} style={papel}>
        <img src={rutaPublica(articulo.thumb)} alt="" loading="lazy" decoding="async" draggable={false} />
        <span className={estilos.marca}>
          <Icono nombre="puesto" />
        </span>
      </span>
      <span className={estilos.nombre}>{articulo.name}</span>
    </button>
  );
}
