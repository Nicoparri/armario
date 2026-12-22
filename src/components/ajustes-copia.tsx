import { useState } from 'react';

import { CopiaNoValida, type Contenido } from '@/db/copia';
import { avisar } from '@/estado/avisos';
import { abrirCopia, exportarCopia, restaurarCopia } from '@/estado/copia';
import estilos from './ajustes.module.css';
import { Boton } from './boton';
import { Dialogo } from './dialogo';
import { SelectorArchivo } from './selector-archivo';

const resumir = ({ outfits, cabeza }: Contenido) => {
  const cuantos = outfits.length === 1 ? '1 outfit' : `${outfits.length} outfits`;
  return `${cuantos} y ${cabeza ? 'tu cabeza' : 'ninguna cabeza'}`;
};

export function AjustesCopia() {
  const [ocupado, setOcupado] = useState<'guardar' | 'abrir' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [porRestaurar, setPorRestaurar] = useState<Contenido | null>(null);

  async function guardar() {
    setOcupado('guardar');
    setError(null);
    try {
      await exportarCopia();
    } catch {
      setError('No se ha podido crear la copia.');
    }
    setOcupado(null);
  }

  async function abrir(archivo: File) {
    setOcupado('abrir');
    setError(null);
    try {
      setPorRestaurar(await abrirCopia(archivo));
    } catch (motivo) {
      setError(motivo instanceof CopiaNoValida ? motivo.message : 'No se ha podido leer el archivo.');
    }
    setOcupado(null);
  }

  async function restaurar(contenido: Contenido) {
    setPorRestaurar(null);
    try {
      await restaurarCopia(contenido);
      avisar(`Recuperado: ${resumir(contenido)}`);
    } catch {
      setError('No se ha podido restaurar. Todo sigue como estaba.');
    }
  }

  return (
    <>
      <p>
        Un archivo con tus outfits y tu cabeza, para llevarlos a otro dispositivo o recuperarlos si
        borras la app.
      </p>
      {error && (
        <p role="alert" className={estilos.error}>
          {error}
        </p>
      )}
      <div className={estilos.acciones}>
        <Boton ocupado={ocupado === 'guardar'} onClick={guardar}>
          Guardar copia
        </Boton>
        <SelectorArchivo etiqueta="Archivo de la copia" ocupado={ocupado === 'abrir'} alElegir={abrir}>
          Restaurar copia
        </SelectorArchivo>
      </div>
      {porRestaurar && (
        <Dialogo titulo="¿Restaurar esta copia?" alCerrar={() => setPorRestaurar(null)}>
          <p>
            Tiene {resumir(porRestaurar)}. Reemplaza todos los outfits y la cabeza que hay ahora en este
            dispositivo.
          </p>
          <Boton tipo="principal" onClick={() => restaurar(porRestaurar)}>
            Restaurar
          </Boton>
          <Boton onClick={() => setPorRestaurar(null)}>Cancelar</Boton>
        </Dialogo>
      )}
    </>
  );
}
