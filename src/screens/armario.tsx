import { CATALOGO } from '@/catalog/catalogo';
import { filtrar, hayFiltros, SIN_FILTROS } from '@/catalog/filtros';
import { Boton } from '@/components/boton';
import { Panel } from '@/components/panel';
import { Perchero } from '@/components/perchero';
import { SelectorFiltros } from '@/components/selector-filtros';
import { filtrarPor, useFiltros } from '@/estado/filtros';
import { useTitulo } from '@/hooks/use-titulo';
import { enfocarTitulo } from '@/utils/foco';
import estilos from './armario.module.css';

export function Armario() {
  useTitulo('Ropa');
  const filtros = useFiltros();
  const articulos = filtrar(CATALOGO, filtros);
  const quitarFiltros = () => {
    enfocarTitulo();
    filtrarPor(SIN_FILTROS);
  };

  return (
    <Panel reparto="hoja">
      <header className={estilos.cabecera}>
        <h1 tabIndex={-1}>Armario</h1>
        <p role="status">{articulos.length === 1 ? '1 prenda' : `${articulos.length} prendas`}</p>
        {hayFiltros(filtros) && articulos.length > 0 && (
          <button type="button" onClick={quitarFiltros}>
            Quitar filtros
          </button>
        )}
      </header>

      <SelectorFiltros filtros={filtros} alCambiar={filtrarPor} />

      {articulos.length > 0 ? (
        <Perchero articulos={articulos} />
      ) : (
        <div className={estilos.vacio}>
          <h2>Nada encaja con esos filtros</h2>
          <p>Quita alguno para ver más ropa.</p>
          <Boton onClick={quitarFiltros}>Quitar filtros</Boton>
        </div>
      )}
    </Panel>
  );
}
