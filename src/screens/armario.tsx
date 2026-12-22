import { CATALOGO } from '@/catalog/catalogo';
import { filtrar, hayFiltros, SIN_FILTROS } from '@/catalog/filtros';
import { Boton } from '@/components/boton';
import { Ficha } from '@/components/ficha';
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
    <>
      <header className={estilos.cabecera}>
        <h1 tabIndex={-1}>Armario</h1>
        {hayFiltros(filtros) && articulos.length > 0 && (
          <button type="button" onClick={quitarFiltros}>
            Quitar filtros
          </button>
        )}
        <p role="status">
          {articulos.length === 1 ? '1 artículo' : `${articulos.length} artículos`}
        </p>
      </header>

      <SelectorFiltros filtros={filtros} alCambiar={filtrarPor} />

      {articulos.length > 0 ? (
        <ul className={estilos.cuadricula}>
          {articulos.map((articulo) => (
            <li key={articulo.id}>
              <Ficha articulo={articulo} />
            </li>
          ))}
        </ul>
      ) : (
        <div className={estilos.vacio}>
          <h2>Nada encaja con esos filtros</h2>
          <p>Quita alguno para ver más ropa.</p>
          <Boton onClick={quitarFiltros}>Quitar filtros</Boton>
        </div>
      )}
    </>
  );
}
