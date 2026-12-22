import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef } from 'react';
import { Object3D, PMREMGenerator, type Group } from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

/** Centro del cuerpo, adonde apunta el foco. */
const CENTRO = new Object3D();
CENTRO.position.set(0, 0.95, 0);
CENTRO.updateMatrixWorld();

/**
 * Luz de estudio: el reflejo de una sala generada en el dispositivo, luz de relleno, un foco que da
 * sombra y dos contraluces. Los focos giran con la cámara, como si fuera el avatar el que da la
 * vuelta: así se le ve igual de bien por detrás.
 */
export function Estudio() {
  const leerEstado = useThree((estado) => estado.get);
  const focos = useRef<Group>(null);

  useEffect(() => {
    const { gl, scene, invalidate } = leerEstado();
    const generador = new PMREMGenerator(gl);
    const sala = new RoomEnvironment();
    const entorno = generador.fromScene(sala, 0.04);
    scene.environment = entorno.texture;
    scene.environmentIntensity = 0.42;
    sala.dispose();
    generador.dispose();
    invalidate();
    return () => {
      scene.environment = null;
      entorno.dispose();
    };
  }, [leerEstado]);

  useFrame(({ camera, scene }) => {
    const giro = Math.atan2(camera.position.x, camera.position.z);
    focos.current?.rotation.set(0, giro, 0);
    scene.environmentRotation.set(0, giro, 0);
  });

  return (
    <>
      <hemisphereLight args={['#ffffff', '#d8d2cf', 0.6]} />
      <group ref={focos}>
        <directionalLight
          position={[-1.3, 3.2, 3.2]}
          intensity={1.8}
          color="#fffaf3"
          target={CENTRO}
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-radius={3}
          shadow-bias={-0.0004}
          shadow-normalBias={0.004}
        >
          <orthographicCamera attach="shadow-camera" args={[-0.85, 0.85, 1.15, -1.15, 2, 8]} />
        </directionalLight>
        <directionalLight position={[3, 1.6, 0.8]} intensity={0.4} color="#eaf1ff" />
        <directionalLight position={[-2.5, 2.4, -2.5]} intensity={0.9} color="#eaf1ff" />
      </group>
    </>
  );
}
