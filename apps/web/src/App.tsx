import { HealthCheck } from "./components/HealthCheck";

export default function App() {
  return (
    <main className="shell">
      <header className="brand"><span className="brand-mark" aria-hidden="true">LR</span><span>listas-rostros</span></header>
      <section className="hero">
        <p className="eyebrow">HITO 1 · FUNDAMENTOS</p>
        <h1>Asistencia, con una base confiable.</h1>
        <p className="intro">Estamos preparando la plataforma para registrar asistencia de forma clara y responsable.</p>
        <HealthCheck />
      </section>
      <footer>La identificación facial todavía no está habilitada.</footer>
    </main>
  );
}
