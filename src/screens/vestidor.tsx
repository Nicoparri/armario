import { useMemo, useRef, useState } from 'react';

import { CATALOGO } from '@/catalog/catalogo';
import { HUECOS, type Hueco } from '@/catalog/tipos';
import { articulosDe, huecoDe, llevaPuesto } from '@/catalog/vestir';
import { Barra } from '@/components/barra';
import { Boton } from '@/components/boton';
import { DialogoGuardar } from '@/components/dialogo-guardar';
import { Etiquetas } from '@/components/etiquetas';
import { Panel } from '@/components/panel';
import { Rotulo } from '@/components/rotulo';
import { HUECO } from '@/components/secciones';
import { probarse } from '@/components/vuelo';
import { mirar, useEscena } from '@/estado/escena';
import { useOutfits } from '@/estado/outfits';
import { hayRopa, useVestidor } from '@/estado/vestidor';
import { useALaVista } from '@/hooks/use-a-la-vista';
import { PANTALLA_ANCHA, useMedia } from '@/hooks/use-media';
import { useRetenido } from '@/hooks/use-retenido';
import { useTitulo } from '@/hooks/use-titulo';
import { enfocarTitulo } from '@/utils/foco';
import estilos from './vestidor.module.css';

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
    const detalle = cuantos === 1 ? '1 prenda puesta' : `${cuantos} prendas puestas`;
    return { titulo: 'Outfit nuevo', detalle, guardar: true };
  }
  const igual = llevaPuesto(puesto, abierto.articulos);
  return {
    titulo: abierto.nombre,
    detalle: igual ? 'Guardado' : 'Con cambios sin guardar',
    costura: igual ? ('cosido' as const) : ('suelto' as const),
    guardar: !igual,
    abierto,
  };
}

export function Vestidor() {
  useTitulo('Vestidor');
  const { titulo, detalle, costura, guardar, abierto } = useResumen();
  const puesto = useVestidor((estado) => estado.puesto);
  const hueco = useEscena((estado) => estado.hueco);
  const volando = useEscena((estado) => estado.volando > 0);
  const ancha = useMedia(PANTALLA_ANCHA);
  const [guardando, setGuardando] = useState(false);
  const rotulo = useRef<HTMLElement>(null);

  const articulos = useMemo(() => articulosDe(puesto).articulos, [puesto]);
  const puestos = useRetenido(articulos, volando);
  const mirado = articulos.find((articulo) => huecoDe(articulo) === hueco);

  const botonGuardar = guardar && (
    <Boton tipo="principal" onClick={() => setGuardando(true)}>
      Guardar
    </Boton>
  );
  // En el móvil es la primera de las partes, «Todo».
  const botonEntero = ancha && hueco && (
    <Boton
      onClick={() => {
        enfocarTitulo();
        mirar(null);
      }}
    >
      Ver entero
    </Boton>
  );
  return (
    <>
      {mirado ? (
        <Rotulo titulo={mirado.name} detalle={HUECO[huecoDe(mirado)]}>
          <Boton
            onClick={() => {
              enfocarTitulo();
              probarse(mirado);
            }}
          >
            Quitar
          </Boton>
          {botonEntero}
        </Rotulo>
      ) : (
        <Rotulo ref={rotulo} titulo={titulo} detalle={detalle} costura={costura}>
          {botonEntero}
          {ancha && botonGuardar}
        </Rotulo>
      )}
      {!hueco && <Etiquetas articulos={puestos} rotulo={rotulo} />}

      <Panel reparto="flota">
        {ancha ? (
          GRUPOS.map((grupo) => (
            <section key={grupo.hueco} className={estilos.grupo}>
              <h2>{HUECO[grupo.hueco]}</h2>
              <Barra grupos={[grupo]} conNombres />
            </section>
          ))
        ) : (
          <>
            <div className={estilos.mandos}>
              <Partes elegida={hueco} />
              {botonGuardar}
            </div>
            <Barra grupos={GRUPOS} elegido={hueco} />
          </>
        )}
      </Panel>

      {guardando && <DialogoGuardar abierto={abierto} alCerrar={() => setGuardando(false)} />}
    </>
  );
}

/** Lleva la vista, y el perchero, a una parte del cuerpo. */
function Partes({ elegida }: { elegida: Hueco | null }) {
  const tira = useALaVista(elegida);
  return (
    <div ref={tira} className={estilos.partes} role="group" aria-label="Partes del cuerpo">
      {[null, ...GRUPOS.map(({ hueco }) => hueco)].map((hueco) => (
        <button
          key={hueco}
          type="button"
          aria-pressed={elegida === hueco}
          onClick={() => mirar(hueco)}
        >
          {hueco ? HUECO[hueco] : 'Todo'}
        </button>
      ))}
    </div>
  );
}
