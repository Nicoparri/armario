import { Canvas, useThree } from '@react-three/fiber';
import { Component, Suspense, useEffect, useState, type ReactNode } from 'react';
import { StyleSheet, Text, View, type ColorValue } from 'react-native';
import { Box3, NeutralToneMapping, type PerspectiveCamera } from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

import { encuadrar } from './encuadre';
import { Estudio } from './estudio';
import { useModelo } from './modelo';

type Props = {
  /** Dirección del GLB: de `rutaPublica` o de un archivo importado. */
  modelo: string;
  colorTexto: ColorValue;
  colorFondo: ColorValue;
};

export function Visor({ modelo, colorTexto, colorFondo }: Props) {
  const [montaje, setMontaje] = useState(0);
  const aviso = (texto: string) => (
    <View style={styles.aviso}>
      <Text style={{ color: colorTexto }}>{texto}</Text>
    </View>
  );

  return (
    <View style={styles.visor} role="img" aria-label="Modelo 3D. Arrastra para girarlo.">
      <CapturaErrores key={modelo} alternativa={aviso('No se ha podido mostrar el modelo.')}>
        <Suspense fallback={aviso('Cargando modelo…')}>
          <Precarga modelo={modelo} />
          <Canvas
            key={montaje}
            dpr={[1, 2]}
            frameloop="demand"
            camera={{ fov: 25 }}
            // Opaco: si no, la página se vería a través del borde suavizado del pelo.
            gl={{ alpha: false, toneMapping: NeutralToneMapping }}
          >
            <color attach="background" args={[String(colorFondo)]} />
            <Estudio />
            <Modelo modelo={modelo} />
            <VigilarContexto alPerderlo={() => setMontaje((n) => n + 1)} />
          </Canvas>
        </Suspense>
      </CapturaErrores>
    </View>
  );
}

/** Suspende fuera del lienzo para que «Cargando» y los errores se vean como texto normal. */
function Precarga({ modelo }: { modelo: string }) {
  useModelo(modelo);
  return null;
}

/** Muestra el modelo encuadrado de frente y permite girarlo y acercarlo. */
function Modelo({ modelo }: { modelo: string }) {
  const escena = useModelo(modelo);
  const leerEstado = useThree((estado) => estado.get);

  useEffect(() => {
    const { camera, gl, invalidate } = leerEstado();
    const controles = new OrbitControls(camera, gl.domElement);
    controles.enablePan = false;
    controles.addEventListener('change', () => invalidate());
    controles.target.copy(encuadrar(camera as PerspectiveCamera, new Box3().setFromObject(escena)));
    controles.minDistance = controles.getDistance() / 6;
    controles.maxDistance = controles.getDistance() * 1.5;
    controles.update();
    invalidate();
    return () => controles.dispose();
  }, [escena, leerEstado]);

  return <primitive object={escena} />;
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

class CapturaErrores extends Component<
  { alternativa: ReactNode; children: ReactNode },
  { fallo: boolean }
> {
  state = { fallo: false };

  static getDerivedStateFromError() {
    return { fallo: true };
  }

  render() {
    return this.state.fallo ? this.props.alternativa : this.props.children;
  }
}

const styles = StyleSheet.create({
  visor: { flex: 1, alignSelf: 'stretch' },
  aviso: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
});
