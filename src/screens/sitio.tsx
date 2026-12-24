import { useEffect, useRef } from 'react';

import { AMBIENTES } from '@/ambientes/ambientes';
import { GRUPOS, type Ambiente, type Grupo } from '@/ambientes/tipos';
import { Boton } from '@/components/boton';
import { Panel } from '@/components/panel';
import { Rotulo } from '@/components/rotulo';
import { VistaDeSitio } from '@/components/vista-de-sitio';
import { preferir, usePreferencias } from '@/estado/preferencias';
import { useALaVista } from '@/hooks/use-a-la-vista';
import { useAmbiente } from '@/hooks/use-ambiente';
import { estaQuieto } from '@/hooks/use-quieto';
import { useTitulo } from '@/hooks/use-titulo';
import { volver } from '@/utils/volver';
import estilos from './sitio.module.css';

const POR_GRUPO = (Object.keys(GRUPOS) as Grupo[])
  .map((grupo) => ({ grupo, sitios: AMBIENTES.filter((sitio) => sitio.grupo === grupo) }))
  .filter(({ sitios }) => sitios.length > 0);

/** Elegir dónde está el avatar, viéndolo ya en cada sitio. */
export function Sitio() {
  useTitulo('Sitio');
  const actual = useAmbiente();
  const elegido = usePreferencias((estado) => estado.ambiente);
  const tira = useRef<HTMLDivElement>(null);
  const grupos = useALaVista(actual.grupo);

  const irA = (grupo: string, behavior: ScrollBehavior) => {
    const destino = tira.current?.querySelector<HTMLElement>(`[data-grupo="${grupo}"]`);
    if (destino) tira.current?.scrollTo({ left: destino.offsetLeft - 12, behavior });
  };
  // Al llegar, a la vista el que hay puesto.
  useEffect(() => {
    const puesto = tira.current?.querySelector('[aria-pressed="true"]');
    puesto?.scrollIntoView({ block: 'nearest', inline: 'center' });
  }, []);

  return (
    <>
      <Rotulo titulo={actual.nombre} detalle={actual.descripcion} />
      <Panel reparto="flota">
        <div className={estilos.mandos}>
          <div ref={grupos} className={estilos.grupos} role="group" aria-label="Tipos de sitio">
            {POR_GRUPO.map(({ grupo }) => (
              <button
                key={grupo}
                type="button"
                aria-current={actual.grupo === grupo}
                onClick={() => irA(grupo, estaQuieto() ? 'auto' : 'smooth')}
              >
                {GRUPOS[grupo]}
              </button>
            ))}
          </div>
          <Boton tipo="principal" onClick={volver}>
            Hecho
          </Boton>
        </div>
        <div ref={tira} className={estilos.tira}>
          {POR_GRUPO.map(({ grupo, sitios }) => (
            <section key={grupo} data-grupo={grupo}>
              <h2>{GRUPOS[grupo]}</h2>
              <ul>
                {sitios.map((sitio) => (
                  <li key={sitio.id}>
                    <Ventana
                      sitio={sitio}
                      puesto={elegido === sitio.id}
                      abriendo={elegido === sitio.id && actual.id !== sitio.id}
                    />
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </Panel>
    </>
  );
}

type Props = { sitio: Ambiente; puesto: boolean; abriendo: boolean };

function Ventana({ sitio, puesto, abriendo }: Props) {
  return (
    <button
      type="button"
      className={estilos.ventana}
      style={{ '--suyo': sitio.acento, '--suyo-fondo': sitio.fondo }}
      aria-pressed={puesto}
      aria-busy={abriendo}
      aria-label={`${sitio.nombre}. ${sitio.descripcion}`}
      onClick={() => preferir({ ambiente: sitio.id })}
    >
      <span className={estilos.vista}>
        <VistaDeSitio ambiente={sitio} />
      </span>
      {sitio.nombre}
    </button>
  );
}
