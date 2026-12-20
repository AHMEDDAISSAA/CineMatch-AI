import { useEffect, useState } from "react";
import Reveal from "./Reveal";

// Écran « Résultats des modèles » : lit GET /metrics (résultats sur Validation, notebook 08).
const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const fmt = (x, digits = 4) =>
  x === null || x === undefined ? "non disponible" : x.toLocaleString("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const pct = (x) => (x === null || x === undefined ? "non disponible" : `${(x * 100).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} %`);

export default function MetricsTable() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    fetch(`${API}/metrics`)
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setData)
      .catch(() => setError(true));
  }, []);

  if (error)
    return <p className="mt-5 text-sm text-slate-500">Résultats des modèles non disponibles : l'API n'est pas lancée.</p>;
  if (!data) return null;

  const best = Math.max(...data.ranking.map((r) => r.ndcg_at_10));
  return (
    <Reveal className="mt-5 grid gap-5 lg:grid-cols-[2fr_1fr]">
      <div className="overflow-x-auto rounded-2xl border border-white/10 bg-ink-900/70 p-6 sm:p-8">
        <h3 className="font-heading text-lg font-semibold">Classement top 10 (Validation, {data.evaluated_users} utilisateurs)</h3>
        <table className="mt-4 w-full text-sm">
          <thead className="text-left text-slate-400">
            <tr>
              <th className="py-2 pr-3 font-medium">Modèle</th>
              <th className="py-2 pr-3 text-right font-medium">P@10</th>
              <th className="py-2 pr-3 text-right font-medium">R@10</th>
              <th className="py-2 pr-3 text-right font-medium">NDCG@10</th>
              <th className="py-2 text-right font-medium">Couverture</th>
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {data.ranking.map((r) => (
              <tr key={r.name} className={`border-t border-white/5 ${r.ndcg_at_10 === best ? "text-white" : "text-slate-300"}`}>
                <td className="py-2 pr-3">{r.name}</td>
                <td className="py-2 pr-3 text-right">{fmt(r.precision_at_10)}</td>
                <td className="py-2 pr-3 text-right">{fmt(r.recall_at_10)}</td>
                <td className={`py-2 pr-3 text-right ${r.ndcg_at_10 === best ? "font-semibold text-rose-300" : ""}`}>{fmt(r.ndcg_at_10)}</td>
                <td className="py-2 text-right">{pct(r.coverage)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="rounded-2xl border border-white/10 bg-ink-900/70 p-6 sm:p-8">
        <h3 className="font-heading text-lg font-semibold">Prédiction de note</h3>
        <table className="mt-4 w-full text-sm">
          <thead className="text-left text-slate-400">
            <tr>
              <th className="py-2 pr-3 font-medium">Modèle</th>
              <th className="py-2 pr-3 text-right font-medium">RMSE</th>
              <th className="py-2 text-right font-medium">MAE</th>
            </tr>
          </thead>
          <tbody className="tabular-nums text-slate-300">
            {data.rating.map((r) => (
              <tr key={r.name} className="border-t border-white/5">
                <td className="py-2 pr-3">{r.name}</td>
                <td className="py-2 pr-3 text-right">{fmt(r.rmse, 3)}</td>
                <td className="py-2 text-right">{fmt(r.mae, 3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Reveal>
  );
}
