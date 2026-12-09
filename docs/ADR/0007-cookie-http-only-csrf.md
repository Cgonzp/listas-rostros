# ADR 0007: Sesión HttpOnly con CSRF

- Estado: aceptado.
- Decisión: guardar el token de sesión en cookie HttpOnly/SameSite y exigir token CSRF en peticiones que cambian estado.
- Contrapartida: el frontend debe enviar credenciales y conservar el CSRF en memoria; CORS debe permitir solo el origen local definido.
