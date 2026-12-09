import { useState, type FormEvent } from "react";
import { HealthCheck } from "./components/HealthCheck";
import { getCourses, getMe, loginUser, logoutUser, type Course, type UserProfile } from "./lib/api";

export default function App() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [courses, setCourses] = useState<Course[]>([]);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const token = await loginUser(email, password);
      const [profile, visibleCourses] = await Promise.all([getMe(), getCourses()]);
      setCsrfToken(token);
      setUser(profile);
      setCourses(visibleCourses);
      setPassword("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo iniciar sesión.");
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    if (!csrfToken) return;
    try {
      await logoutUser(csrfToken);
      setUser(null);
      setCourses([]);
      setCsrfToken(null);
      setError(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo cerrar la sesión.");
    }
  }

  const courseHeading = user?.role === "estudiante" ? "Mis cursos" : "Mis materias";

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="listas-rostros, inicio">
          <span className="brand-mark" aria-hidden="true">LR</span>
          <span>listas-rostros</span>
          <span className="sr-only">Sistema local de asistencia académica</span>
        </a>
        <div className="topbar-meta">
          <span className="local-badge"><span className="badge-dot" /> ENTORNO LOCAL</span>
          {user && <button className="quiet-button" onClick={signOut}>Cerrar sesión</button>}
        </div>
      </header>

      <section className="hero-layout">
        <div className="hero-copy">
          <p className="eyebrow">ASISTENCIA · PRIVACIDAD POR DISEÑO</p>
          <h1>Una forma más clara de tomar asistencia.</h1>
          <p className="intro">
            Proyecto de portafolio para explorar asistencia académica, reconocimiento facial
            opcional y manejo responsable de datos biométricos.
          </p>
          <HealthCheck />
          <div className="privacy-note">
            <span className="privacy-icon" aria-hidden="true">◈</span>
            <p><strong>Privacidad primero</strong><br />Se conserva el embedding, no la fotografía.</p>
          </div>
        </div>

        <section className="auth-card" aria-live="polite">
          {user ? (
            <div className="signed-in">
              <div className="avatar" aria-hidden="true">{user.display_name.slice(0, 1).toUpperCase()}</div>
              <p className="eyebrow">SESIÓN ACTIVA</p>
              <h2>Hola, {user.display_name.split(" ")[0]}.</h2>
              <p className="muted">{user.email}</p>
              <span className="role-tag">{user.role}</span>
              <div className="course-heading">
                <h3>{courseHeading}</h3>
                <span>{courses.length}</span>
              </div>
              {courses.length === 0 ? (
                <p className="empty-state">Todavía no hay materias para mostrar.</p>
              ) : (
                <ul className="course-list">
                  {courses.map((course) => (
                    <li key={course.id}>
                      <span className="course-symbol" aria-hidden="true">▦</span>
                      <span><strong>{course.name}</strong><small>{course.code}</small></span>
                      <span className="course-arrow" aria-hidden="true">↗</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : (
            <>
              <p className="eyebrow">PORTAL ACADÉMICO</p>
              <h2>Inicia sesión</h2>
              <p className="muted">Accede para consultar tus materias y cursos.</p>
              <form className="login-form" onSubmit={submit}>
                <label htmlFor="email">Correo electrónico</label>
                <input
                  id="email"
                  type="email"
                  autoComplete="username"
                  placeholder="nombre@institucion.edu"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                />
                <label htmlFor="password">Contraseña</label>
                <input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Tu contraseña"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
                {error && <p className="form-error" role="alert">{error}</p>}
                <button className="primary-button" type="submit" disabled={busy}>
                  {busy ? "Validando…" : "Entrar"}<span aria-hidden="true">→</span>
                </button>
              </form>
              <div className="card-footnote"><span className="lock-icon" aria-hidden="true">▣</span> Sesión protegida con cookie segura y CSRF</div>
            </>
          )}
        </section>
      </section>

      <footer className="page-footer">
        <span>PROYECTO DE PORTAFOLIO · SIN DESPLIEGUE PÚBLICO</span>
        <span>Detección de vida: no implementada todavía</span>
      </footer>
    </main>
  );
}
