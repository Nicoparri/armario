import { preferir, usePreferencias } from '@/estado/preferencias';
import { useMedia } from '@/hooks/use-media';
import estilos from './ajustes.module.css';

const OPCIONES = [
  { movimiento: 'auto', nombre: 'Con vida' },
  { movimiento: 'quieto', nombre: 'Quieto' },
] as const;

export function AjustesMovimiento() {
  const elegido = usePreferencias((estado) => estado.movimiento);
  const loPideElDispositivo = useMedia('(prefers-reduced-motion: reduce)');
  return (
    <>
      <p>
        {loPideElDispositivo
          ? 'Tu dispositivo tiene activado reducir el movimiento: el avatar se queda quieto.'
          : 'El avatar respira, cambia el peso de pierna y se mira la ropa. Quieto gasta menos batería.'}
      </p>
      <div className={estilos.elegir} role="group" aria-label="Movimiento del avatar">
        {OPCIONES.map(({ movimiento, nombre }) => (
          <button
            key={movimiento}
            type="button"
            aria-pressed={elegido === movimiento}
            onClick={() => preferir({ movimiento })}
          >
            {nombre}
          </button>
        ))}
      </div>
    </>
  );
}
