import { useState } from 'react';

import { CATALOGO } from '@/catalog/catalogo';
import { HUECOS, type Hueco } from '@/catalog/tipos';
import { articulosDe, huecoDe, llevaPuesto } from '@/catalog/vestir';
import { Boton } from '@/components/boton';
import { DialogoGuardar } from '@/components/dialogo-guardar';
import { Ficha } from '@/components/ficha';
import { useOutfits } from '@/estado/outfits';
import { hayRopa, useVestidor } from '@/estado/vestidor';
import { useTitulo } from '@/hooks/use-titulo';
import estilos from './vestidor.module.css';

const NOMBRES: Record<Hueco, string> = {
  exterior: 'Abrigo',
  superior: 'Arriba',
  cuerpo: 'Entero',
  inferior: 'Abajo',
  calzado: 'Calzado',
  cabeza: 'Cabeza',
  cara: 'Gafas',
  muneca_izq: 'Reloj',
  muneca_der: 'Pulsera',
};

const GRUPOS = HUECOS.map((hueco) => ({
  hueco,
  articulos: CATALOGO.filter((articulo) => huecoDe(articulo) === hueco),
})).filter(({ articulos }) => articulos.length > 0);

/** Qué lleva puesto, en una línea, y si queda algo por guardar. */
function useResumen() {
  const { puesto, outfitId } = useVestidor();
  const abierto = useOutfits(({ outfits }) => outfits.find(({ id }) => id === outfitId));
  const cuantos = articulosDe(puesto).articulos.length;

  if (!hayRopa(puesto)) {
    return { titulo: '¿Qué te pones?', detalle: 'Toca una prenda para probártela', guardar: false };
  }
  if (!abierto) {
    const detalle = cuantos === 1 ? '1 artículo puesto' : `${cuantos} artículos puestos`;
    return { titulo: 'Outfit nuevo', detalle, guardar: true };
  }
  const igual = llevaPuesto(puesto, abierto.articulos);
  return {
    titulo: abierto.nombre,
    detalle: igual ? 'Guardado' : 'Con cambios sin guardar',
    guardar: !igual,
    abierto,
  };
}

export function Vestidor() {
  useTitulo('Vestidor');
  const { titulo, detalle, guardar, abierto } = useResumen();
  const [guardando, setGuardando] = useState(false);

  return (
    <>
      <header className={estilos.cabecera}>
        <div>
          <h1 tabIndex={-1}>{titulo}</h1>
          <p>{detalle}</p>
        </div>
        {guardar && (
          <Boton tipo="principal" onClick={() => setGuardando(true)}>
            Guardar
          </Boton>
        )}
      </header>

      <div className={estilos.riel}>
        {GRUPOS.map(({ hueco, articulos }) => (
          <section key={hueco} className={estilos.grupo} aria-label={NOMBRES[hueco]}>
            <h2>{NOMBRES[hueco]}</h2>
            <ul>
              {articulos.map((articulo) => (
                <li key={articulo.id}>
                  <Ficha articulo={articulo} />
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>

      {guardando && <DialogoGuardar abierto={abierto} alCerrar={() => setGuardando(false)} />}
    </>
  );
}
