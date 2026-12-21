import { useLoader } from '@react-three/fiber';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

/** Sin decodificador Draco: habría que descargarlo o incluirlo, y los modelos no lo usan. */
export const useModelo = (url: string) => useLoader(GLTFLoader, url).scene;

export const olvidarModelo = (url: string) => useLoader.clear(GLTFLoader, url);
