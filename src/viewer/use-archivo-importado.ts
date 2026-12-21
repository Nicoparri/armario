import { useEffect, useState } from 'react';

import { borrarArchivo, guardarArchivo, leerArchivo, type ArchivoImportado } from '@/db/avatar';
import { olvidarModelo } from './modelo';
import { validarGlb } from './validar-glb';

type Importado = { nombre: string; url: string };

const crearUrl = ({ nombre, datos }: ArchivoImportado): Importado => ({
  nombre,
  url: URL.createObjectURL(new Blob([datos], { type: 'model/gltf-binary' })),
});

const NO_GUARDADO = 'No se ha podido guardar en este dispositivo.';

export function useArchivoImportado() {
  const [importado, setImportado] = useState<Importado | null>(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let vigente = true;
    leerArchivo()
      .then((archivo) => {
        if (vigente && archivo) setImportado(crearUrl(archivo));
      })
      .catch(() => {
        if (vigente) setError('No se ha podido leer lo guardado en este dispositivo.');
      })
      .finally(() => {
        if (vigente) setCargando(false);
      });
    return () => {
      vigente = false;
    };
  }, []);

  // Libera el modelo anterior cuando se cambia o se quita.
  const url = importado?.url;
  useEffect(() => {
    if (!url) return;
    return () => {
      olvidarModelo(url);
      URL.revokeObjectURL(url);
    };
  }, [url]);

  async function importar(archivo: File) {
    const datos = await archivo.arrayBuffer();
    const motivo = validarGlb(datos);
    if (motivo) {
      setError(motivo);
      return;
    }
    try {
      await guardarArchivo({ nombre: archivo.name, datos });
      // Pide al navegador que no borre los datos si falta espacio.
      await navigator.storage?.persist?.();
    } catch {
      setError(NO_GUARDADO);
      return;
    }
    setError(null);
    setImportado(crearUrl({ nombre: archivo.name, datos }));
  }

  async function quitar() {
    try {
      await borrarArchivo();
      setError(null);
      setImportado(null);
    } catch {
      setError(NO_GUARDADO);
    }
  }

  return { importado, cargando, error, importar, quitar };
}
