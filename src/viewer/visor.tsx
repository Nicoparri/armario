import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Component, useEffect, useEffectEvent, useRef, useState, type ReactNode } from 'react';
import { NeutralToneMapping, type PerspectiveCamera } from 'three';

import { Boton } from '@/components/boton';
import type { Papel } from '@/theme/papel';
import { enfocarTitulo } from '@/utils/foco';
import { cargarAvatar, componer, medirApoyo, urlsDe, type Avatar, type AvatarCargado } from './avatar';
import { FondoDePapel, SombraDeContacto } from './escenografia';
import { Estudio } from './estudio';
import { escucharGestos } from './gestos';
import { Mirador } from './mirador';
import { cerrarSobrantes, precargar } from './modelos';
import { CAMPO_DE_VISION } from './orbita';
import estilos from './visor.module.css';

type Props = {
  avatar: Avatar;
  papel: Papel;
  /** Descripción para lectores de pantalla. */
  etiqueta: string;
  /** Al cambiar, la cámara vuelve a la vista inicial. */
  reinicios: number;
  sinMovimiento: boolean;
  /** Modelos que conviene tener abiertos antes de que se pidan. */
  siguientes: string[];
  /** Recibe los identificadores de las piezas que no se han podido cargar. */
  alFallar: (ids: string[]) => void;
};

export function Visor(props: Props) {
  const [montaje, setMontaje] = useState(0);
  const { cargado, fallo, reintentar } = useAvatarCargado(props.avatar, props.alFallar);
  const [mirador] = useState(() => new Mirador());
  const zona = useRef<HTMLDivElement>(null);
  usePrecarga(props.siguientes, cargado !== null);

  if (fallo && !cargado) {
    return <Fallo alReintentar={reintentar}>No se ha podido cargar el avatar.</Fallo>;
  }

  return (
    <CapturaErrores>
      {!cargado && (
        <p className={estilos.aviso} role="status">
          Preparando el avatar…
        </p>
      )}
      <div
        ref={zona}
        className={estilos.zona}
        data-listo={cargado !== null}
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
          camera={{ fov: CAMPO_DE_VISION }}
          // Opaco: si no, la página se vería a través del borde suavizado del pelo.
          gl={{ alpha: false, toneMapping: NeutralToneMapping }}
        >
          <Estudio />
          <Escena {...props} cargado={cargado} mirador={mirador} zona={zona} />
          <VigilarContexto alPerderlo={() => setMontaje((n) => n + 1)} />
        </Canvas>
      </div>
    </CapturaErrores>
  );
}

/** Mantiene lo anterior hasta que todo lo nuevo está cargado: al cambiar de prenda nada parpadea. */
function useAvatarCargado(avatar: Avatar, alFallar: Props['alFallar']) {
  const [intento, setIntento] = useState(0);
  const [cargado, setCargado] = useState<AvatarCargado | null>(null);
  const [fallo, setFallo] = useState(false);
  const avisar = useEffectEvent(alFallar);

  useEffect(() => {
    let vigente = true;
    cargarAvatar(avatar).then(
      (resultado) => {
        if (!vigente) return;
        setCargado(resultado.cargado);
        setFallo(false);
        if (resultado.fallos.length) avisar(resultado.fallos);
      },
      () => {
        if (vigente) setFallo(true);
      },
    );
    return () => {
      vigente = false;
    };
  }, [avatar, intento]);

  const reintentar = () => {
    setFallo(false);
    setIntento((n) => n + 1);
  };
  return { cargado, fallo, reintentar };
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
  cargado: AvatarCargado | null;
  mirador: Mirador;
  zona: React.RefObject<HTMLDivElement | null>;
};

function Escena({ cargado, papel, reinicios, sinMovimiento, mirador, zona }: PropsEscena) {
  const escena = useThree((estado) => estado.scene);
  const invalidar = useThree((estado) => estado.invalidate);
  const [fondo] = useState(() => new FondoDePapel());
  const [sombra] = useState(() => new SombraDeContacto());

  useEffect(() => {
    if (!cargado) return;
    const figura = componer(cargado);
    sombra.colocar(medirApoyo(figura));
    escena.add(figura, sombra);
    cerrarSobrantes(urlsDe(cargado.avatar));
    invalidar();
    return () => {
      escena.remove(figura, sombra);
    };
  }, [cargado, escena, invalidar, sombra]);

  useEffect(() => {
    fondo.poner(papel);
    invalidar();
  }, [fondo, papel, invalidar]);

  useEffect(() => {
    if (!zona.current) return;
    return escucharGestos(zona.current, mirador, () => invalidar());
  }, [zona, mirador, invalidar]);

  useEffect(() => {
    mirador.atender(reinicios);
    invalidar();
  }, [mirador, reinicios, invalidar]);

  useFrame(({ camera, size, invalidate }, delta) => {
    // Tras un rato en reposo el primer intervalo es enorme y daría un salto.
    const segundos = Math.min(delta, 1 / 30);
    const aspecto = size.width / size.height;
    const gira = mirador.avanzar(camera as PerspectiveCamera, aspecto, segundos, sinMovimiento);
    const pinta = fondo.avanzar(aspecto, segundos, sinMovimiento);
    if (gira || pinta) invalidate();
    // Antes que las luces, que siguen a la cámara.
  }, -1);

  return <primitive object={fondo} />;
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
