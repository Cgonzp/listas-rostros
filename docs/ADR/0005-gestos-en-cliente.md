# ADR 0005: Reconocimiento en servidor, gesto en cliente

- Estado: aceptado para el diseño; el flujo de cámara y liveness sigue pendiente (Hito 4).
- Decisión: calcular embeddings en el servidor; cuando se implemente, verificar el gesto con MediaPipe en el navegador y no enviar video continuo.
- Contrapartida: un cliente manipulado puede falsificar fotogramas; el gesto será una barrera disuasoria, no una garantía.
