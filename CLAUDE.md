# Armario digital

Web instalable (PWA) para iPhone y ordenador: un maniquí 3D con mis proporciones y mi cara escaneada, un catálogo fijo de ropa, calzado y accesorios, y outfits guardados en el dispositivo.
Expo SDK 58 (solo web en la v1), TypeScript estricto, Expo Router, three.js con React Three Fiber, IndexedDB. Publicada en GitHub Pages con GitHub Actions, en `/armario`.

Lee antes de trabajar: `docs/especificacion.md`, `docs/arquitectura.md`, `docs/plan.md`.

## Reglas de privacidad (el repositorio y la web son PÚBLICOS)
- Todo lo personal vive en `privado/` (fotos, escaneo, medidas, mi cabeza) y nunca entra en git ni en `public/`.
- Los scripts leen las medidas de `privado/medidas.json`. Nada de medidas, rutas con mi usuario ni datos personales escritos en el código, los tests o los documentos. Única excepción aceptada: las proporciones del maniquí público, de las que se pueden deducir mis medidas.
- El maniquí público lleva un tono de piel neutro; el mío solo va dentro de `mi-cabeza.glb`.
- Puedes abrir mis fotos y las imágenes de revisión de `privado/`. No las envíes a ningún otro servicio.
- Las texturas se exportan sin metadatos (EXIF).
- La web se publica solo con el flujo manual de GitHub Actions, nunca desde el portátil.
- Antes de cada `git push` o despliegue, revisa `git status` y el contenido de `dist/` de una exportación local, y pide mi confirmación.

## Reglas de trabajo
- Una tarea del plan cada vez: plan corto, test, implementación, verificación, commit. Para al terminar y espera mi visto bueno.
- Si falta un dato o una decisión, pregunta antes de suponer.
- Modifica el código existente en lugar de duplicarlo.
- No afirmes que algo funciona sin haberlo ejecutado. Lo que solo se puede ver en el iPhone, pídeme que lo compruebe.
- Instala paquetes con `npx expo install` y consulta la documentación del SDK 58.
- Conventional Commits en español. Interfaz en español.

## Reglas técnicas
- Sin servidor, cuentas, claves ni llamadas a terceros. Nada se descarga de un CDN: sin decodificador Draco remoto ni fuentes remotas. No uses drei (motivo en `docs/arquitectura.md`).
- Cumple el contrato de modelos de `docs/arquitectura.md`.
- Toda ruta a un archivo de `public/` pasa por una única función que añade el `baseUrl`.
- El catálogo es de solo lectura y sus identificadores no se reutilizan.
- Los modelos se generan con los scripts de `tools/blender/` y deben poder regenerarse.

## Comandos
- `npm start`: servidor de desarrollo (sin el prefijo `/armario`).
- `npm run lint`, `npm run typecheck`, `npm test`, `npm run doctor`: las comprobaciones de la CI. No uses `npm run -s` con `doctor`: da errores falsos.
- `npm run build`: exporta la web a `dist/` y genera el service worker. Falla si algún archivo no se podría usar sin conexión.
- Modelos: `blender --background --factory-startup --python tools/blender/<script>.py`.
- Paquetes de desarrollo: `npx expo install <paquete> "--" --dev` (forma de la documentación para Windows).
