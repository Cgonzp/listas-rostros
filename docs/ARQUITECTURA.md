# Arquitectura y modelo de datos

Los diagramas describen el alcance actual del proyecto. La cámara y la detección de vida del Hito 4 siguen pendientes.

## Flujo de reconocimiento (especificación §4.3)

```mermaid
sequenceDiagram
    actor Estudiante
    participant Web as Navegador
    participant API as FastAPI
    participant Auth as Autorización y consentimiento
    participant FR as Puerto FaceRecognizer
    participant DB as PostgreSQL + pgvector
    Estudiante->>Web: Inicia sesión y acepta consentimiento
    Web->>API: POST /students/me/face (JPEG/PNG)
    API->>Auth: Verifica rol, sesión, CSRF y consentimiento
    API->>FR: embed(bytes)
    FR-->>API: vector 512D normalizado
    API->>DB: UPSERT face_embeddings + audit_log
    Note over Web,API: La foto se procesa en memoria y se descarta
    Note over Web,API: Liveness/challenge del Hito 4: no implementado todavía
    Estudiante->>Web: Solicita asistencia en una sesión abierta
    Web->>API: POST /class_sessions/{id}/attendance/facial
    API->>Auth: Comprueba curso, matrícula aprobada y umbral calibrado
    API->>FR: embed(imagen) y compara embeddings aprobados del curso
    FR-->>API: mejor distancia coseno y margen
    API->>DB: INSERT attendance ON CONFLICT DO NOTHING
    API->>DB: Escribe evento de auditoría
    API-->>Web: 201 creado / 200 duplicado / rechazo
```

Al activar el Hito 4, el desafío de gesto debe ser aleatorio, de un solo uso y con caducidad; MediaPipe comprobaría el gesto en el navegador. Esa capa sería disuasoria, no una garantía contra un cliente manipulado.

## Modelo de datos (especificación §4.4)

```mermaid
erDiagram
    USERS ||--o| STUDENT_PROFILES : tiene
    USERS ||--o{ USER_SESSIONS : inicia
    USERS ||--o{ CONSENTS : acepta
    USERS ||--o{ COURSES : imparte
    USERS ||--o{ AUDIT_LOG : origina
    STUDENT_PROFILES ||--o{ ENROLLMENTS : solicita
    COURSES ||--o{ ENROLLMENTS : recibe
    COURSES ||--o{ CLASS_SESSIONS : programa
    CLASS_SESSIONS ||--o{ ATTENDANCE : registra
    STUDENT_PROFILES ||--o{ ATTENDANCE : acredita
    STUDENT_PROFILES ||--o| FACE_EMBEDDINGS : enrola

    USERS {
        uuid id PK
        string email UK
        string role
        string display_name
    }
    STUDENT_PROFILES {
        uuid user_id PK,FK
        string student_number UK
        string display_name
    }
    COURSES {
        uuid id PK
        string code UK
        string name
        uuid professor_id FK
    }
    ENROLLMENTS {
        uuid id PK
        uuid student_id FK
        uuid course_id FK
        string status
    }
    CLASS_SESSIONS {
        uuid id PK
        uuid course_id FK
        datetime starts_at
        datetime ends_at
    }
    ATTENDANCE {
        uuid id PK
        uuid class_session_id FK
        uuid student_id FK
        string source
        float distance
        string reason
    }
    FACE_EMBEDDINGS {
        uuid student_id PK,FK
        vector embedding
        string model_version
        datetime created_at
    }
    CONSENTS {
        uuid id PK
        uuid user_id FK
        string text_version
        datetime consented_at
        datetime revoked_at
    }
    USER_SESSIONS {
        uuid id PK
        uuid user_id FK
        string token_hash
        datetime expires_at
    }
    AUDIT_LOG {
        uuid id PK
        uuid actor_user_id FK
        string action
        string entity_type
        datetime created_at
    }
```

`attendance` es único por `(class_session_id, student_id)`. `enrollments` es único por `(student_id, course_id)`. El borrado de una cuenta estudiante elimina sus datos dependientes por cascada; la auditoría de cuenta queda sin identidad porque su FK se convierte en `NULL`.
