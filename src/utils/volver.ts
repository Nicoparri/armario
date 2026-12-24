import { router } from 'expo-router';

/** Cierra una sección sin barra. Si se ha entrado por su dirección no hay nada detrás: va al vestidor. */
export const volver = () => (router.canGoBack() ? router.back() : router.replace('/'));
