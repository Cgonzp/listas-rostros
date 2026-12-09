import { useEffect, useState } from "react";
import { getHealth, type Health } from "../lib/api";

export function HealthCheck() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void getHealth().then((result) => {
      if (active) setHealth(result);
    }).catch((reason: unknown) => {
      if (active) setError(reason instanceof Error ? reason.message : "No fue posible conectar");
    });
    return () => { active = false; };
  }, []);

  if (error) return <p role="status" className="status status-error">API no disponible: {error}</p>;
  if (!health) return <p role="status" className="status">Comprobando API…</p>;
  return <p role="status" className="status status-ok">API y base de datos disponibles</p>;
}
