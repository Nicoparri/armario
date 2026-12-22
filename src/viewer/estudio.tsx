import { useThree } from '@react-three/fiber';
import { useEffect } from 'react';
import { PMREMGenerator } from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

/** Luz de estudio: el reflejo de una sala generada en el dispositivo, luz de relleno, un foco y un contraluz. */
export function Estudio() {
  const leerEstado = useThree((estado) => estado.get);

  useEffect(() => {
    const { gl, scene, invalidate } = leerEstado();
    const generador = new PMREMGenerator(gl);
    const sala = new RoomEnvironment();
    const entorno = generador.fromScene(sala, 0.04);
    scene.environment = entorno.texture;
    scene.environmentIntensity = 0.35;
    sala.dispose();
    generador.dispose();
    invalidate();
    return () => {
      scene.environment = null;
      entorno.dispose();
    };
  }, [leerEstado]);

  return (
    <>
      <hemisphereLight args={['#ffffff', '#d5d3d1', 0.95]} />
      <directionalLight position={[1.2, 1.8, 4]} intensity={1.1} color="#fffdfa" />
      <directionalLight position={[-2.5, 2.5, -2.5]} intensity={0.7} color="#eaf1ff" />
    </>
  );
}
