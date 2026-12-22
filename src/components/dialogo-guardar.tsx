import type { Outfit } from '@/db/outfits';
import { cambiarOutfit, crearOutfit } from '@/estado/outfits';
import { useVestidor } from '@/estado/vestidor';
import { useTarea } from '@/hooks/use-tarea';
import { Boton } from './boton';
import { CampoNombre } from './campo-nombre';
import { Dialogo } from './dialogo';
import estilos from './dialogo-guardar.module.css';

type Props = {
  /** Outfit que se estaba cambiando, si lo hay. */
  abierto?: Outfit;
  alCerrar: () => void;
};

export function DialogoGuardar({ abierto, alCerrar }: Props) {
  const puesto = useVestidor((estado) => estado.puesto);
  const { hacer, ocupado, error } = useTarea(alCerrar);

  const crear = (nombre: string) => hacer(() => crearOutfit(nombre, puesto), `«${nombre}» guardado`);

  if (!abierto) {
    return (
      <Dialogo titulo="Guardar outfit" alCerrar={alCerrar} error={error} conTeclado>
        <CampoNombre alEnviar={crear}>
          <Boton tipo="principal" enviar ocupado={ocupado}>
            Guardar
          </Boton>
        </CampoNombre>
      </Dialogo>
    );
  }

  const actualizar = () =>
    hacer(() => cambiarOutfit(abierto.id, { articulos: puesto }), `«${abierto.nombre}» actualizado`);
  return (
    <Dialogo titulo="Guardar cambios" alCerrar={alCerrar} error={error} conTeclado>
      <Boton tipo="principal" ocupado={ocupado} onClick={actualizar}>
        Actualizar «{abierto.nombre}»
      </Boton>
      <details
        className={estilos.otro}
        onToggle={({ currentTarget }) => {
          if (currentTarget.open) currentTarget.querySelector('input')?.focus();
        }}
      >
        <summary>Guardar como outfit nuevo</summary>
        <CampoNombre alEnviar={crear}>
          <Boton enviar ocupado={ocupado}>
            Guardar nuevo
          </Boton>
        </CampoNombre>
      </details>
    </Dialogo>
  );
}
