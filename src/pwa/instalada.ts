/** Solo existe en Safari de iPhone y iPad. */
type NavegadorIOS = Navigator & { standalone?: boolean };

export const instaladaEnIOS = () => (navigator as NavegadorIOS).standalone === true;

export const MODO_INSTALADA = '(display-mode: standalone)';
