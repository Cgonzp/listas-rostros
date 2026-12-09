# Listas por Rostro v3 — Especificación del proyecto

| | |
|---|---|
| **Estado** | Borrador aprobado para iniciar el Hito 1 |
| **Naturaleza** | Proyecto de portafolio, sin fines comerciales ni despliegue público |
| **Origen** | Reescritura de la v1 (PHP, 2024) y de la v2 (PHP endurecido). Ver `docs/AUDITORIA.md` |
| **Idea central** | Control de asistencia por reconocimiento facial **con detección de vida** |

---

## 1. Objetivos y no objetivos

### Objetivos
1. Construir un sistema de asistencia por rostro **bien diseñado y bien documentado**, pensado para ser leído en un portafolio.
2. Que cualquiera pueda **clonar el repo y levantarlo con un comando** (`docker compose up`).
3. Resolver la debilidad de las versiones anteriores: la **suplantación** (una foto marcando presente a otra persona), con una capa de detección de vida y siendo honestos sobre sus límites.
4. Practicar y mostrar: arquitectura por capas, puertos y adaptadores, migraciones, pruebas automáticas, CI y privacidad por diseño.

### No objetivos (decisiones deliberadas)
- **No habrá demo pública ni despliegue en la nube.** El proyecto se ejecuta localmente con Docker. Evita recibir rostros reales de desconocidos (riesgo de privacidad y abuso). La evidencia visual del README serán un GIF/video grabado con datos propios o sintéticos.
- No es un producto comercial, ni multi-institución, ni cumple una norma legal específica por sí mismo.
- No busca competir en precisión con sistemas biométricos industriales.

---

## 2. Alcance funcional

### Entra
| Área | Funcionalidad |
|---|---|
| **Cuentas** | Registro de estudiantes con consentimiento explícito. Roles: `estudiante`, `profesor`, `administrador`. Inicio/cierre de sesión. |
| **Enrolamiento facial** | Captura guiada desde el navegador, validación de calidad (un solo rostro, nitidez, iluminación mínima) y generación del *embedding*. |
| **Académico** | Materias, matrículas (solicitud + aprobación), clases (sesiones de asistencia). |
| **Asistencia** | Registro automático por reconocimiento, **idempotente** (un estudiante, una asistencia por clase). Marcado manual con motivo. |
| **Detección de vida** | Desafío aleatorio (parpadeo o giro de cabeza) antes de aceptar un reconocimiento. |
| **Modo quiosco** | Pantalla de aula donde los estudiantes se acercan a la cámara y quedan registrados, controlada por una sesión de clase del profesor. |
| **Seguimiento** | Vista en vivo de la asistencia para el profesor. Historial para el estudiante. Reporte exportable a CSV. |
| **Auditoría** | Bitácora de acciones sensibles (marcados manuales, cambios de matrícula, borrados). |
| **Privacidad** | Consentimiento registrado, borrado de datos biométricos a solicitud, retención configurable. |

### No entra (a propósito)
Notificaciones por correo, aplicación móvil nativa, integración con calendarios o sistemas académicos, analítica avanzada, multi-institución, recuperación de contraseña por correo, múltiples idiomas.

> Dejar claro qué se excluyó, y por qué, forma parte del diseño. Si el tiempo lo permite, lo siguiente por prioridad: recuperación de contraseña, detección de suplantación pasiva en servidor, SSE en vez de polling.

---

## 3. Stack tecnológico

| Capa | Elección | Motivo principal |
|---|---|---|
| **Frontend** | React + TypeScript (Vite) | Demandado en el mercado; la cámara en el navegador es parte esencial |
| Enrutado / datos | React Router + TanStack Query | Estándar actual para SPA con caché de datos del servidor |
| Estilos | Tailwind CSS | Rapidez y consistencia; sin diseñar un sistema propio |
| Cámara y vida | MediaPipe (Face Landmarker) en el navegador | Detección de rostro y gestos sin enviar video continuo |
| **Backend** | Python + FastAPI | Tipado, OpenAPI automático, asíncrono |
| Validación | Pydantic v2 | Contratos de entrada/salida explícitos |
| ORM / migraciones | SQLAlchemy 2.x + Alembic | Esquema versionado y reproducible |
| Contraseñas | Argon2id (`argon2-cffi`) | Algoritmo recomendado actualmente para almacenar contraseñas |
| **Reconocimiento** | InsightFace (ONNX Runtime, CPU) | Más preciso y moderno que dlib; no requiere GPU |
| **Base de datos** | PostgreSQL + extensión **pgvector** | Una sola fuente de verdad para datos y vectores |
| **Infra** | Docker Compose | Un comando para todo el sistema |
| **Calidad** | pytest · Ruff · mypy · ESLint · Prettier · Vitest | Pruebas y análisis estático en cada cambio |
| **CI** | GitHub Actions | Lint + pruebas en cada push |
| Gestión de dependencias | `uv` (Python) y `pnpm` (Node) | Rápidas y con archivos de bloqueo reproducibles |

**Versiones:** se fijan al iniciar el Hito 1 (Postgres, Python, Node, librerías) y se consignan en los archivos de bloqueo y en el compose. No se asumen aquí para no documentar datos sin verificar.

### 3.1 Notas sobre la elección de la base de datos
- **PostgreSQL en Docker**, usando una imagen que incluya **pgvector** (p. ej. `pgvector/pgvector`; confirmar la etiqueta de versión al iniciar).
- **Honestidad técnica:** con ~40 estudiantes por clase, comparar *embeddings* en memoria (NumPy) sería igual de rápido. Se elige pgvector por **coherencia** (datos y búsqueda en un solo lugar, filtrado por matrícula en SQL) y como **ejercicio de aprendizaje**, no por necesidad de rendimiento. Debe decirse así en el README.
- Métrica de distancia: **coseno**. El umbral de aceptación **no se fija a priori**: se calibra con pruebas (ver §8).

---

## 4. Arquitectura

### 4.1 Estilo
**Monolito modular** con capas simples. Se descarta explícitamente microservicios: sería sobreingeniería para este tamaño.

```
HTTP  →  routers  →  services  →  repositories  →  PostgreSQL
                        │
                        └──→  puertos (interfaces)  →  adaptadores
                                 FaceRecognizer         InsightFace | Fake (tests)
                                 Clock                  Reloj real | Fijo (tests)
```

- **routers:** solo HTTP (validación, códigos de estado). Sin lógica de negocio.
- **services:** reglas de negocio (matrícula, registro de asistencia, desafíos de vida).
- **repositories:** único lugar con SQL/ORM.
- **puertos y adaptadores:** `FaceRecognizer` es una interfaz con dos implementaciones: **InsightFace** (real) y **Fake** (determinista, para pruebas). Permite probar toda la lógica de asistencia sin cámara, sin modelos y en milisegundos.

### 4.2 Estructura del repositorio (monorepo)
```
listas-rostros/
├── apps/
│   ├── api/                 FastAPI: routers/ services/ repositories/ domain/ adapters/ tests/
│   └── web/                 React + TS: features/ components/ lib/
├── docs/                    ESPECIFICACION.md · ADR/ · AUDITORIA.md (histórico)
├── docker-compose.yml
├── Makefile                 atajos: up, down, test, lint, migrate
├── .github/workflows/ci.yml
└── README.md
```

### 4.3 Flujo de reconocimiento con detección de vida
1. El profesor abre una clase en **modo quiosco**; el servidor emite un token de corta duración limitado a esa sesión.
2. El navegador del aula detecta un rostro y solicita un **desafío** (p. ej. «parpadea», «gira a la izquierda»). El servidor genera el desafío, **aleatorio, de un solo uso y con caducidad**.
3. MediaPipe verifica el gesto en el navegador y se envían al servidor unos pocos fotogramas JPEG junto con el identificador del desafío.
4. El servidor valida que el desafío sea vigente, calcula el *embedding* en memoria, lo compara solo contra los **matriculados de esa clase** y, si supera el umbral y el margen, registra la asistencia (`INSERT … ON CONFLICT DO NOTHING`).
5. Los fotogramas **no se guardan**: se procesan en memoria y se descartan.

### 4.4 Modelo de datos (alto nivel)
`users` (rol) · `student_profiles` · `courses` · `enrollments` (UNIQUE estudiante+materia) · `class_sessions` · `attendance` (UNIQUE sesión+estudiante, con origen `facial|manual`, distancia y motivo) · `face_embeddings` (`vector`) · `consents` (versión del texto, fecha) · `audit_log`.

Reglas de integridad en la **base de datos**, no solo en el código: claves foráneas, restricciones `UNIQUE` y `CHECK`.

---

## 5. Seguridad

| Tema | Decisión |
|---|---|
| Sesión | Cookie **HttpOnly + SameSite** (no token en `localStorage`) con protección CSRF mediante cabecera |
| Contraseñas | Argon2id; longitud mínima; límite de intentos con bloqueo temporal |
| Autorización | Verificada **en el servidor** en cada endpoint: rol y pertenencia (un profesor solo ve sus materias; un estudiante solo ve lo suyo) |
| Entrada | Validación con Pydantic; consultas parametrizadas vía ORM |
| Cabeceras | CSP, `X-Content-Type-Options`, `Referrer-Policy`, CORS restringido al origen del frontend |
| Secretos | Solo en variables de entorno; `.env.example` versionado, `.env` ignorado |
| Imágenes | Se procesan en memoria; límites de tamaño y de tasa por usuario/dispositivo |
| Dependencias | Archivos de bloqueo + revisión automática de vulnerabilidades en CI (Dependabot) |
| Pruebas | Suite que ataca los vectores ya conocidos (acceso anónimo, IDOR, CSRF, fuerza bruta, subida maliciosa) |

---

## 6. Privacidad por diseño

- **Se guarda el *embedding*, no la foto.** Así no existe una carpeta de rostros que filtrar. Un *embedding* **sigue siendo un dato biométrico**: se protege igual y no debe describirse como «anónimo».
- **Contrapartida a documentar:** al no conservar la foto, si se cambia de modelo de reconocimiento hay que **volver a enrolar** a todos. Se acepta a cambio de menor riesgo.
- **Consentimiento** explícito, versionado y con fecha, previo a capturar el rostro.
- **Minimización:** solo nombre, correo y código estudiantil; sin cédula, dirección ni teléfono.
- **Borrado:** el estudiante puede eliminar sus *embeddings* y cuenta; el borrado queda en la bitácora sin conservar el dato.
- **Retención:** plazo configurable; al vencer, se eliminan los embeddings.
- **Aviso en el README:** el proyecto demuestra técnicas de privacidad por diseño, pero **no es una garantía de cumplimiento legal**. Cualquier uso con personas reales requiere política de tratamiento de datos y base legal propias (en Colombia, la Ley 1581 de 2012 trata el dato biométrico como sensible).

---

## 7. Detección de vida: alcance y límites reales

| Amenaza | Cubierta |
|---|---|
| Foto estática en un celular o impresa | Sí, el desafío de gesto la frustra |
| Video grabado de la persona **que casualmente hace el gesto pedido** | Parcial: el desafío es aleatorio y de un solo uso, lo que dificulta pero no elimina el riesgo |
| Video generado por IA o máscara realista | **No** |
| Cliente manipulado que envía fotogramas falsos | Parcial: el servidor valida desafío, vigencia y límites de tasa, pero **la verificación del gesto ocurre en el navegador**, por lo que no es una garantía |

**Conclusión que debe constar en el README:** la detección de vida es una **capa disuasoria**, no una garantía. Una mejora futura es sumar un modelo de detección de suplantación pasiva **en el servidor**. Esto es lo que debe verificarse en un prototipo antes de comprometerse: calidad del parpadeo con MediaPipe, latencia en CPU y comportamiento con poca luz.

---

## 8. Estrategia de pruebas

| Nivel | Herramienta | Qué cubre |
|---|---|---|
| Unitarias | pytest | Servicios y reglas de negocio con `FakeRecognizer` y `Clock` fijo |
| Integración | pytest + Postgres real en Docker | Repositorios, restricciones UNIQUE, migraciones |
| API / seguridad | pytest + httpx | Autorización, CSRF, IDOR, límites de tasa |
| Frontend | Vitest + Testing Library | Componentes y formularios |
| Calibración del reconocimiento | script reproducible | FAR/FRR con un conjunto propio de imágenes, para **elegir el umbral con datos** |

El README de reconocimiento debe incluir la **tabla de resultados de la calibración** y reconocer que el rendimiento de estos modelos puede variar con la iluminación, la cámara y las características de las personas.

---

## 9. Plan por hitos

| Hito | Contenido | Criterio de terminado |
|---|---|---|
| **1 · Base** | Monorepo, Docker Compose (api, web, db con pgvector), CI, esquema inicial y migraciones | `docker compose up` levanta todo; CI en verde |
| **2 · Núcleo** | Autenticación, roles, materias, matrículas, clases, auditoría | Pruebas de autorización pasando |
| **3 · Reconocimiento** | Puerto `FaceRecognizer`, adaptadores real y falso, enrolamiento, asistencia idempotente | Flujo completo probado con el `Fake`; calibración inicial |
| **4 · Cámara y vida** | Captura en el navegador, desafío de gesto, modo quiosco | Un estudiante real se registra de extremo a extremo |
| **5 · Pulido** | README con GIF, diagramas, ADR, exportación CSV, privacidad (borrado/retención) | Un revisor entiende y ejecuta el proyecto en 5 minutos |

**Si hay que recortar:** se recorta el Hito 4 (el más incierto), nunca las pruebas ni la documentación.

---

## 10. Decisiones registradas (ADR resumido)

| # | Decisión | Estado | Contrapartida principal |
|---|---|---|---|
| 1 | React + TypeScript en el frontend | Decidido | Curva de aprendizaje si se viene de PHP |
| 2 | FastAPI en el backend | Decidido | Se construye el panel de administración a mano |
| 3 | PostgreSQL + pgvector en Docker; sin nube | Decidido | Sin demo pública |
| 4 | Monolito modular con puertos y adaptadores | Decidido | Algo más de estructura que un script plano |
| 5 | Reconocimiento en el servidor, gestos en el navegador | Decidido | La verificación del gesto no es confiable por sí sola |
| 6 | Guardar embeddings, no fotos | Decidido | Reenrolamiento si cambia el modelo |
| 7 | Sesión por cookie HttpOnly + CSRF | Decidido | Requiere configurar CORS y CSRF con cuidado |
| 8 | Sin demo pública | Decidido | Menos visible; se compensa con GIF y video |
| 9 | InsightFace como motor | **Por verificar** | Revisar la licencia de los modelos preentrenados antes de publicar |
| 10 | MediaPipe para el gesto de vida | **Por verificar** | Validar precisión y latencia en un prototipo |
| 11 | Actualización en vivo por polling | Decidido | Menos elegante que SSE; más simple |

---

## 11. Riesgos y asuntos abiertos

| Riesgo / duda | Mitigación |
|---|---|
| Licencia de los modelos de InsightFace | Verificar antes de publicar; tener un plan B (otro modelo ONNX con licencia abierta) |
| Latencia del reconocimiento en CPU | Medir pronto; reducir resolución y frecuencia de envío |
| Precisión con poca luz o cámaras de baja calidad | Validación de calidad en el enrolamiento y calibración con datos propios |
| Alcance (el Hito 4 puede crecer) | Recortar ahí primero; mantener el resto sólido |
| Datos personales en el repo | `.gitignore` estricto, solo datos sintéticos de prueba, revisión del historial antes del primer push |

### Preguntas para resolver al iniciar
1. ¿Se conservará el repositorio anterior (v1/v2) como rama de archivo histórico?
2. ¿Qué imágenes se usarán para calibrar? Deben ser propias o sintéticas; **no** fotos de terceros.
3. ¿Se publicará el repo con un nombre y autor reales? (afecta `LICENSE` y el historial de commits).

---

## 12. Glosario
- **Embedding:** vector numérico que representa un rostro; dos fotos de la misma persona producen vectores cercanos.
- **FAR / FRR:** tasa de falsos aceptados / falsos rechazados.
- **Liveness (detección de vida):** comprobación de que hay una persona presente y no una foto o video.
- **Puerto / adaptador:** interfaz que define lo que la lógica necesita, y la implementación concreta que lo satisface.
- **Idempotente:** repetir la operación no cambia el resultado (registrar dos veces la asistencia deja una sola).
