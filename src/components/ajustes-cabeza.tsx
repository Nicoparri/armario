import { useState } from 'react';

import { avisar } from '@/estado/avisos';
import { importarCabeza, quitarCabeza, useCabeza } from '@/estado/cabeza';
import { enfocarTitulo } from '@/utils/foco';
import estilos from './ajustes.module.css';
import { Boton } from './boton';
import { Dialogo } from './dialogo';
import { SelectorArchivo } from './selector-archivo';

export function AjustesCabeza() {
  const cabeza = useCabeza((estado) => estado.cabeza);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmando, setConfirmando] = useState(false);

  async function importar(archivo: File) {
    setOcupado(true);
    try {
      const motivo = await importarCabeza(archivo);
      setError(motivo);
      if (!motivo) avisar('El avatar ya lleva tu cabeza');
    } finally {
      setOcupado(false);
    }
  }

  async function quitar() {
    setConfirmando(false);
    try {
      await quitarCabeza();
      // El botón al que ha vuelto el foco al cerrarse el diálogo desaparece con la cabeza.
      enfocarTitulo();
      setError(null);
    } catch {
      setError('No se ha podido quitar. Cierra la app, vuelve a abrirla y repítelo.');
    }
  }

  return (
    <>
      <p>
        {cabeza ? (
          `El avatar usa «${cabeza.nombre}» y su tono de piel.`
        ) : (
          <>
            El avatar lleva una cara genérica. Importa tu archivo{' '}
            <span className={estilos.archivo}>mi-cabeza.glb</span> para verte a ti, con tu tono de piel.
          </>
        )}
      </p>
      {error && (
        <p role="alert" className={estilos.error}>
          {error} {cabeza && 'Se mantiene la anterior.'}
        </p>
      )}
      <div className={estilos.acciones}>
        <SelectorArchivo etiqueta="Archivo de la cabeza" ocupado={ocupado} alElegir={importar}>
          {cabeza ? 'Cambiar cabeza' : 'Importar cabeza'}
        </SelectorArchivo>
        {cabeza && <Boton onClick={() => setConfirmando(true)}>Quitar</Boton>}
      </div>
      {confirmando && (
        <Dialogo titulo="¿Quitar tu cabeza?" alCerrar={() => setConfirmando(false)}>
          <p>El avatar vuelve a la cara genérica. Para recuperarla tendrás que importar el archivo.</p>
          <Boton tipo="peligro" onClick={quitar}>
            Quitar
          </Boton>
          <Boton onClick={() => setConfirmando(false)}>Cancelar</Boton>
        </Dialogo>
      )}
    </>
  );
}
