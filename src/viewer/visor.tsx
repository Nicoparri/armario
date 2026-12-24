import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Component, useEffect, useEffectEvent, useRef, useState, type ReactNode } from 'react';
import { NeutralToneMapping, type PerspectiveCamera } from 'three';

import type { Hueco } from '@/catalog/tipos';
import { Boton } from '@/components/boton';
import type { Papel } from '@/theme/papel';
import { enfocarTitulo } from '@/utils/foco';
import { cargarAvatar, urlsDe, type Avatar, type AvatarCargado } from './avatar';
import { useEnEscena } from './en-escena';
import { escucharGestos } from './gestos';
import { Mirador } from './mirador';
import { cerrarSobrantes, precargar } from './modelos';
import type { Pose } from './movimiento/posturas';
import type { Margenes } from './orbita';
import { Plato } from './plato';
import { Ritmo } from './ritmo';
import estilos from './visor.module.css';

type Props = {
  /** Uno, o dos para compararlos. */
  avatares: readonly Avatar[];
  /** Lo que van a llevar en un momento: se va preparando. */
  proximos: readonly Avatar[];
  ambiente: string;
  papel: Papel;
  /** Lo que tapa la interfaz por cada lado. */
  margenes: Margenes;
  /** `null`: se mueve a su aire. */
  pose: Pose | null;
  /** Sin animaciones. */
  quieto: boolean;
  /** Algo lo tapa por completo: deja de pintar. */
  oculto: boolean;
  /** Descripción para lectores de pantalla. */
  etiqueta: string;
  /** Modelos que conviene tener abiertos antes de que se pidan. */
  siguientes: string[];
  /** Recibe los identificadores de las piezas que no se han podido cargar. */
  alFallar: (ids: string[]) => void;
  alFallarAmbiente: (id: string) => void;
  /** Se ha tocado una parte de un avatar, o al lado. Sin él, dos toques acercan a lo señalado. */
  alTocar?: (tocado: { cual: number; hueco: Hueco } | null) => void;
  /** Se ha alejado a mano hasta verlo entero. */
  alAlejarse: () => void;
  /** Ya se ve. */
  alEstrenar: () => void;
};

export function Visor(props: Props) {
  const [montaje, setMontaje] = useState(0);
  const [visible, setVisible] = useState(false);
  const { cargados, fallo, reintentar } = useCargados(props.avatares, props.alFallar);
  const [mirador] = useState(() => new Mirador());
  const zona = useRef<HTMLDivElement>(null);
  usePrecarga(props.siguientes, cargados !== null);

  if (fallo && !cargados) {
    return <Fallo alReintentar={reintentar}>No se ha podido cargar el avatar.</Fallo>;
  }

  return (
    <CapturaErrores>
      {!visible && (
        <p className={estilos.aviso} role="status">
          Preparando el avatar…
        </p>
      )}
      <div
        ref={zona}
        className={estilos.zona}
        data-listo={visible}
        role="application"
        aria-roledescription="avatar 3D"
        aria-label={props.etiqueta}
        tabIndex={0}
      >
        <Canvas
          key={montaje}
          dpr={[1, 2]}
          frameloop="demand"
          shadows="percentage"
          resize={{ scroll: false, debounce: 0 }}
          // Opaco: si no, la página se vería a través del borde suavizado del pelo.
          gl={{ alpha: false, toneMapping: NeutralToneMapping }}
        >
          <Escena
            {...props}
            cargados={cargados}
            mirador={mirador}
            zona={zona}
            alEstrenar={() => {
              setVisible(true);
              props.alEstrenar();
            }}
          />
          <VigilarContexto alPerderlo={() => setMontaje((n) => n + 1)} />
        </Canvas>
      </div>
    </CapturaErrores>
  );
}

/** Mantiene lo anterior hasta que todo lo nuevo está cargado: al cambiar de prenda nada parpadea. */
function useCargados(avatares: readonly Avatar[], alFallar: Props['alFallar']) {
  const [intento, setIntento] = useState(0);
  const [cargados, setCargados] = useState<AvatarCargado[] | null>(null);
  const [fallo, setFallo] = useState(false);
  const avisar = useEffectEvent(alFallar);

  useEffect(() => {
    let vigente = true;
    Promise.all(avatares.map(cargarAvatar)).then(
      (resultados) => {
        if (!vigente) return;
        // El que no ha cambiado sigue siendo el mismo objeto: así no se vuelve a vestir.
        setCargados((antes) =>
          resultados.map(({ cargado }) => {
            const igual = antes?.find(({ avatar }) => avatar === cargado.avatar);
            return igual ?? cargado;
          }),
        );
        setFallo(false);
        const fallos = [...new Set(resultados.flatMap((resultado) => resultado.fallos))];
        if (fallos.length) avisar(fallos);
      },
      () => {
        if (vigente) setFallo(true);
      },
    );
    return () => {
      vigente = false;
    };
  }, [avatares, intento]);

  const reintentar = () => {
    setFallo(false);
    setIntento((n) => n + 1);
  };
  return { cargados, fallo, reintentar };
}

function usePrecarga(urls: string[], listo: boolean) {
  useEffect(() => {
    if (!listo) return;
    const cancelacion = new AbortController();
    precargar(urls, cancelacion.signal);
    return () => cancelacion.abort();
  }, [urls, listo]);
}

type PropsEscena = Props & {
  cargados: AvatarCargado[] | null;
  mirador: Mirador;
  zona: React.RefObject<HTMLDivElement | null>;
};

const ACTIVIDAD = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchmove'] as const;

function Escena(props: PropsEscena) {
  const { avatares, proximos, cargados, ambiente, papel, margenes, pose, quieto, oculto } = props;
  const { mirador, zona } = props;
  const leer = useThree((estado) => estado.get);
  const invalidar = useThree((estado) => estado.invalidate);
  const [ritmo] = useState(
    () => new Ritmo(window.matchMedia('(pointer: coarse)').matches, window.devicePixelRatio),
  );
  const [plato] = useState(() => {
    const { gl, scene, camera, invalidate } = leer();
    return new Plato(gl, scene, camera as PerspectiveCamera, mirador, () => invalidate());
  });
  const estrenado = useRef(false);
  const fallarAmbiente = useEffectEvent(props.alFallarAmbiente);
  const alejarse = useEffectEvent(props.alAlejarse);
  const tocar = useEffectEvent((punto: { x: number; y: number }, seguido: boolean) => {
    // El primero de los dos ya ha hecho lo suyo.
    if (props.alTocar) {
      if (!seguido) props.alTocar(plato.tocado(punto));
    } else if (seguido) {
      mirador.alternarZoom(punto.y);
    }
  });

  useEffect(() => {
    useEnEscena.setState({ plato });
    return () => {
      useEnEscena.setState({ plato: null, ambiente: null });
      plato.liberar();
    };
  }, [plato]);

  useEffect(() => {
    plato.aquietar(quieto);
    if (!oculto) invalidar();
  }, [plato, quieto, oculto, invalidar]);

  useEffect(() => {
    if (!cargados) return;
    const cancelacion = new AbortController();
    const { signal } = cancelacion;
    plato.vestir(cargados, signal).then(() => {
      if (signal.aborted) return;
      cerrarSobrantes(new Set(cargados.flatMap(({ avatar }) => [...urlsDe(avatar)])));
    });
    return () => cancelacion.abort();
  }, [plato, cargados]);

  useEffect(() => {
    if (proximos === avatares) return;
    // Si algo falla, se sabrá al ponérselo.
    Promise.all(proximos.map(cargarAvatar)).then(
      (resultados) => plato.estrenar(resultados.map(({ cargado }) => cargado)),
      () => {},
    );
  }, [plato, avatares, proximos]);

  useEffect(() => plato.tenir(papel), [plato, papel]);

  useEffect(() => {
    const cancelacion = new AbortController();
    const { signal } = cancelacion;
    plato.poner(ambiente, signal).then(
      () => {
        if (!signal.aborted) useEnEscena.setState({ ambiente });
      },
      () => {
        if (!signal.aborted) fallarAmbiente(ambiente);
      },
    );
    return () => cancelacion.abort();
  }, [plato, ambiente]);

  useEffect(() => plato.adoptar(pose), [plato, pose]);

  useEffect(() => {
    mirador.tapar(margenes, !estrenado.current);
    invalidar();
  }, [mirador, margenes, invalidar]);

  useEffect(() => {
    if (!zona.current) return;
    return escucharGestos(zona.current, mirador, {
      alCambiar: () => {
        if (mirador.entero) alejarse();
        invalidar();
      },
      alTocar: (punto, seguido) => tocar(punto, seguido),
    });
  }, [zona, mirador, invalidar]);

  // Si llevaba un rato descansando, vuelve a moverse en cuanto alguien usa la app o vuelve a ella.
  useEffect(() => {
    const despertar = () => {
      const ahora = performance.now();
      const descansaba = ritmo.descansa(ahora);
      ritmo.tocar(ahora);
      if (descansaba) invalidar();
    };
    const alVolver = () => {
      if (document.visibilityState === 'visible') despertar();
    };
    despertar();
    const escuchas = new AbortController();
    const { signal } = escuchas;
    for (const tipo of ACTIVIDAD) window.addEventListener(tipo, despertar, { signal, passive: true });
    document.addEventListener('visibilitychange', alVolver, { signal });
    return () => escuchas.abort();
  }, [ritmo, invalidar]);

  // Con prioridad, para que React Three Fiber no pinte por su cuenta: aquí hay pases previos.
  useFrame(({ gl, size, setDpr, invalidate }) => {
    if (oculto) return;
    const ahora = performance.now();
    const segundos = ritmo.marcar(ahora, plato.conPrisa);
    if (!segundos) {
      invalidate();
      return;
    }
    if (gl.getPixelRatio() !== ritmo.resolucion) setDpr(ritmo.resolucion);
    mirador.medir({ ancho: size.width, alto: size.height });
    const sigue = plato.avanzar(segundos);
    if (plato.pintar() && !estrenado.current) {
      estrenado.current = true;
      props.alEstrenar();
    }
    if (sigue && !ritmo.descansa(ahora)) invalidate();
  }, 1);

  return null;
}

/** iOS puede descartar el contexto WebGL en segundo plano: se vuelve a montar el lienzo al volver. */
function VigilarContexto({ alPerderlo }: { alPerderlo: () => void }) {
  const lienzo = useThree((estado) => estado.gl.domElement);

  useEffect(() => {
    let perdido = false;
    const recuperar = () => {
      if (perdido && document.visibilityState === 'visible') alPerderlo();
    };
    const perder = () => {
      perdido = true;
      recuperar();
    };
    lienzo.addEventListener('webglcontextlost', perder);
    document.addEventListener('visibilitychange', recuperar);
    return () => {
      lienzo.removeEventListener('webglcontextlost', perder);
      document.removeEventListener('visibilitychange', recuperar);
    };
  }, [lienzo, alPerderlo]);

  return null;
}

function Fallo({ children, alReintentar }: { children: ReactNode; alReintentar: () => void }) {
  return (
    <div className={estilos.aviso} role="alert">
      <p>{children}</p>
      <Boton
        onClick={() => {
          enfocarTitulo();
          alReintentar();
        }}
      >
        Reintentar
      </Boton>
    </div>
  );
}

/** WebGL puede fallar solo un momento, por ejemplo con el equipo saturado. */
class CapturaErrores extends Component<{ children: ReactNode }, { fallo: boolean }> {
  state = { fallo: false };

  static getDerivedStateFromError() {
    return { fallo: true };
  }

  render() {
    if (!this.state.fallo) return this.props.children;
    return (
      <Fallo alReintentar={() => this.setState({ fallo: false })}>
        No se ha podido mostrar el avatar en 3D.
      </Fallo>
    );
  }
}
