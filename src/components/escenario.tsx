import { router } from 'expo-router';
import { useEffect, useMemo } from 'react';

import { AMBIENTE_INICIAL, buscarAmbiente } from '@/ambientes/ambientes';
import { buscarArticulo, CATALOGO } from '@/catalog/catalogo';
import type { Hueco } from '@/catalog/tipos';
import { articulosDe, type Puesto } from '@/catalog/vestir';
import { avisar } from '@/estado/avisos';
import { useCabeza } from '@/estado/cabeza';
import { dejarDeMirar, mirar, useEscena } from '@/estado/escena';
import { useInicio } from '@/estado/inicio';
import { preferir, usePreferencias } from '@/estado/preferencias';
import { hayRopa, ofrecerVolver, quitar, quitarTodo, useVestidor } from '@/estado/vestidor';
import { useAmbiente } from '@/hooks/use-ambiente';
import { useOscuro } from '@/hooks/use-media';
import { useQuieto } from '@/hooks/use-quieto';
import { useRetenido } from '@/hooks/use-retenido';
import { crearPapel, tonoDe } from '@/theme/papel';
import { rutaPublica } from '@/utils/ruta-publica';
import { describirAvatar } from '@/viewer/avatar';
import { platoActual, useEnEscena } from '@/viewer/en-escena';
import { PUNTOS } from '@/viewer/puntos';
import { Visor } from '@/viewer/visor';
import { BotonIcono } from './boton';
import estilos from './escenario.module.css';
import { VistaDeSitio } from './vista-de-sitio';

const MODELOS = CATALOGO.map(({ model }) => rutaPublica(model));

const decirRopa = (puesto: Puesto) =>
  articulosDe(puesto)
    .articulos.map(({ name }) => name)
    .join(', ') || 'nada, solo la ropa interior';

/** Lo que no se ha podido cargar se quita: si no, saldría como puesto sin estarlo. */
function retirarFallos(ids: string[]) {
  const nombres = ids.map((id) => buscarArticulo(id)?.name ?? 'tu cabeza');
  const texto = `No se ha podido cargar: ${nombres.join(', ')}.`;
  if (!ids.some(buscarArticulo)) {
    avisar(texto);
    return;
  }
  const anterior = useVestidor.getState();
  quitar(ids);
  ofrecerVolver(anterior, texto, 'Reintentar');
}

/** El estudio no tiene archivos: siempre se puede volver a él. */
function volverAlEstudio(id: string) {
  preferir({ ambiente: AMBIENTE_INICIAL });
  avisar(`No se ha podido abrir «${buscarAmbiente(id)?.nombre ?? id}».`, {
    texto: 'Reintentar',
    alPulsar: () => preferir({ ambiente: id }),
  });
}

function desvestir() {
  const anterior = useVestidor.getState();
  quitarTodo();
  mirar(null);
  ofrecerVolver(anterior, 'Avatar sin ropa', 'Deshacer');
}

/** Enseña de cerca la parte tocada, y él se la mira. Otra vez en la misma, o fuera, se ve entero. */
function tocarAvatar(hueco: Hueco | null) {
  if (!hueco || hueco === useEscena.getState().hueco) {
    mirar(null);
    return;
  }
  mirar(hueco);
  platoActual()?.pedir(PUNTOS[hueco].reaccion);
}

const UN_RATO = 5 * 60_000;
/** Desde cuándo no se ve la app: antes de abrirla, desde siempre. */
let ausente = -Infinity;

/** Al abrir la app, y al volver a ella después de un rato. */
function saludar() {
  setTimeout(() => {
    const plato = platoActual();
    // Si no lo hay, se está montando otro lienzo: saludará al estrenarlo.
    if (!plato || Date.now() - ausente < UN_RATO) return;
    ausente = Infinity;
    plato.pedir('saludar');
  }, 700);
}

function useSaludoAlVolver() {
  useEffect(() => {
    const cambiar = () => {
      if (document.visibilityState === 'visible') saludar();
      else ausente = Date.now();
    };
    document.addEventListener('visibilitychange', cambiar);
    return () => document.removeEventListener('visibilitychange', cambiar);
  }, []);
}

type Props = {
  /** La sección lo tapa por completo. */
  oculto: boolean;
  /** Con sus botones, y se puede tocar el avatar para mirar una prenda de cerca. */
  conMandos: boolean;
};

/** El avatar vestido, a toda pantalla y siempre montado: cambiar de sección no vuelve a cargarlo. */
export function Escenario({ oculto, conMandos }: Props) {
  const listo = useInicio((estado) => estado.listo);
  const puesto = useVestidor((estado) => estado.puesto);
  const { comparados, margenes, pose, volando } = useEscena();
  const plato = useEnEscena((estado) => estado.plato);
  const cabeza = useCabeza((estado) => estado.cabeza?.url ?? null);
  const elegido = usePreferencias((estado) => estado.ambiente);
  const oscuro = useOscuro();
  const quieto = useQuieto();
  useSaludoAlVolver();

  const conjuntos = useMemo(() => comparados ?? [puesto], [comparados, puesto]);
  const descritos = useMemo(
    () => conjuntos.map((conjunto) => describirAvatar(conjunto, cabeza)),
    [conjuntos, cabeza],
  );
  const avatares = useRetenido(descritos, volando > 0);
  const tono = tonoDe(articulosDe(puesto).articulos);
  const papel = useMemo(() => crearPapel(tono, oscuro), [tono, oscuro]);

  // Si iOS descarta el lienzo se monta otro, que tiene que seguir mirando a lo mismo.
  useEffect(() => plato?.mirar(useEscena.getState().hueco), [plato]);

  return (
    <section
      className={estilos.escenario}
      aria-label="Avatar"
      data-oculto={oculto}
      inert={oculto}
    >
      {listo ? (
        <Visor
          avatares={avatares}
          proximos={descritos}
          ambiente={elegido}
          papel={papel}
          margenes={margenes}
          pose={pose}
          quieto={quieto}
          oculto={oculto}
          etiqueta="Vista del avatar. Flechas para girar, más y menos para acercar, cero para volver al frente."
          siguientes={MODELOS}
          alFallar={retirarFallos}
          alFallarAmbiente={volverAlEstudio}
          alTocar={conMandos ? (tocado) => tocarAvatar(tocado?.hueco ?? null) : undefined}
          alAlejarse={dejarDeMirar}
          alEstrenar={saludar}
        />
      ) : (
        <p className={estilos.espera} role="status">
          Preparando el avatar…
        </p>
      )}
      <p className="solo-lectores" role="status">
        {comparados
          ? `Uno lleva: ${decirRopa(comparados[0])}. El otro: ${decirRopa(comparados[1])}.`
          : `Lleva puesto: ${decirRopa(puesto)}.`}
      </p>
      {conMandos && <Mandos conRopa={hayRopa(puesto)} />}
    </section>
  );
}

function Mandos({ conRopa }: { conRopa: boolean }) {
  const ambiente = useAmbiente();
  return (
    <div className={estilos.mandos}>
      <button
        type="button"
        className={estilos.sitio}
        aria-label={`Cambiar de sitio. Ahora: ${ambiente.nombre}`}
        title="Cambiar de sitio"
        onClick={() => router.navigate('/sitio')}
      >
        <VistaDeSitio ambiente={ambiente} />
      </button>
      <BotonIcono flota icono="camara" etiqueta="Hacer una foto" onClick={() => router.navigate('/foto')} />
      <BotonIcono
        flota
        icono="frente"
        etiqueta="Vista inicial"
        onClick={() => {
          mirar(null);
          platoActual()?.volver();
        }}
      />
      {conRopa && (
        <BotonIcono
          flota
          icono="percha"
          etiqueta="Quitar toda la ropa"
          onClick={({ currentTarget }) => {
            // Este botón desaparece: el foco pasa al de al lado.
            (currentTarget.previousElementSibling as HTMLElement).focus();
            desvestir();
          }}
        />
      )}
    </div>
  );
}
