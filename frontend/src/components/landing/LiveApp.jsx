import { Film, Loader2, Search, Shuffle, Sparkles, UserPlus, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { FILM_BY_ID } from "../../data/films";
import SectionHeading from "./SectionHeading";

// Application reliée à la vraie API FastAPI (backend/main.py).
// Lancer l'API : uvicorn backend.main:app --reload  (port 8000 par défaut)
const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function api(path, options) {
  const res = await fetch(`${API}${path}`, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : `Erreur ${res.status}`);
  return body;
}

const TABS = [
  { id: "known", label: "Profil existant", icon: Users },
  { id: "new", label: "Nouvel utilisateur", icon: UserPlus },
  { id: "similar", label: "Films similaires", icon: Film },
];

const pct = (x) => `${Math.round(x * 100)} %`;

function Chip({ active, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`pressable cursor-pointer rounded-full border px-3 py-1.5 text-sm transition-colors ${
        active
          ? "border-rose-400/60 bg-rose-500/20 text-white"
          : "border-white/10 bg-white/5 text-slate-300 hover:bg-white/10"
      }`}
    >
      {children}
    </button>
  );
}

function MovieCard({ movie, rank, onSimilar }) {
  const known = FILM_BY_ID[movie.movie_id];
  const genres = movie.genres.split("|").filter((g) => g !== "IMAX" && g !== "(no genres listed)");
  const why = movie.explanation;
  return (
    <li className="fade-in flex gap-4 rounded-2xl border border-white/10 bg-ink-900/70 p-3">
      <div className="relative h-28 w-20 shrink-0 overflow-hidden rounded-xl bg-linear-to-br from-indigo-700 to-rose-700">
        {known ? (
          <img src={known.poster} alt="" className="h-full w-full object-cover" loading="lazy" />
        ) : (
          <span className="grid h-full place-items-center font-heading text-2xl font-semibold text-white/80">
            {movie.title.replace(/^The /, "")[0]}
          </span>
        )}
        {rank && (
          <span className="absolute top-1 left-1 rounded-md bg-black/70 px-1.5 text-xs font-semibold">#{rank}</span>
        )}
      </div>
      <div className="min-w-0 flex-1">
        <h4 className="truncate font-heading font-semibold" title={movie.title}>
          {movie.title}
        </h4>
        <p className="mt-0.5 truncate text-xs text-slate-400">{genres.join(" · ")}</p>
        {"score" in movie && (
          <div className="mt-2">
            <div className="flex justify-between text-xs text-slate-400">
              <span>Score</span>
              <span className="tabular-nums text-slate-200">{pct(movie.score)}</span>
            </div>
            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-white/10">
              <div className="h-full rounded-full bg-linear-to-r from-rose-500 to-indigo-400" style={{ width: pct(movie.score) }} />
            </div>
            {(movie.collab_score !== undefined || movie.content_score !== undefined) && (
              <p className="mt-1 text-[11px] text-slate-500 tabular-nums">
                {movie.collab_score !== undefined && `SVD ${pct(movie.collab_score)}`}
                {movie.collab_score !== undefined && movie.content_score !== undefined && " · "}
                {movie.content_score !== undefined && `Contenu ${pct(movie.content_score)}`}
              </p>
            )}
          </div>
        )}
        {why && (
          <p className="mt-2 text-xs leading-snug text-indigo-200">
            <Sparkles className="mr-1 inline size-3" aria-hidden="true" />
            {why.text ??
              (why.because_you_liked
                ? `Parce que vous avez aimé ${why.because_you_liked}`
                : `Genres : ${why.shared_genres.join(", ")}`)}
          </p>
        )}
        {onSimilar && (
          <button
            type="button"
            onClick={() => onSimilar(movie)}
            className="mt-2 cursor-pointer text-xs text-rose-300 underline-offset-2 hover:underline"
          >
            Voir les films similaires
          </button>
        )}
      </div>
    </li>
  );
}

function Results({ loading, error, items, emptyText, onSimilar }) {
  if (loading)
    return (
      <p className="flex items-center gap-2 py-10 text-slate-400">
        <Loader2 className="size-4 animate-spin" aria-hidden="true" /> Calcul des recommandations…
      </p>
    );
  if (error) return <p className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">{error}</p>;
  if (!items) return <p className="py-10 text-slate-500">{emptyText}</p>;
  if (!items.length) return <p className="py-10 text-slate-500">Aucun film ne correspond à ces critères.</p>;
  return (
    <ol className="grid gap-3 md:grid-cols-2" aria-live="polite">
      {items.map((m, i) => (
        <MovieCard key={m.movie_id} movie={m} rank={i + 1} onSimilar={onSimilar} />
      ))}
    </ol>
  );
}

function useRequest() {
  const [state, setState] = useState({ loading: false, error: null, items: null });
  const run = async (promise) => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      setState({ loading: false, error: null, items: await promise });
    } catch (e) {
      setState({ loading: false, error: e.message === "Failed to fetch" ? "API injoignable : lancez « uvicorn backend.main:app »." : e.message, items: null });
    }
  };
  return [state, run];
}

function KnownUser({ moods, onSimilar }) {
  const [userId, setUserId] = useState(1);
  const [alpha, setAlpha] = useState(1);
  const [mood, setMood] = useState(null);
  const [diversity, setDiversity] = useState(false);
  const [state, run] = useRequest();

  const submit = (e) => {
    e?.preventDefault();
    const q = new URLSearchParams({ alpha, top_n: 10, diversity });
    if (mood) q.set("mood", mood);
    run(api(`/recommendations/${userId}?${q}`));
  };

  return (
    <div className="grid gap-8 lg:grid-cols-[300px_1fr]">
      <form onSubmit={submit} className="space-y-6">
        <label className="block">
          <span className="text-sm text-slate-300">Identifiant utilisateur (1 à 610)</span>
          <div className="mt-2 flex gap-2">
            <input
              type="number"
              min="1"
              max="610"
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-ink-850 px-3 py-2 tabular-nums"
            />
            <button
              type="button"
              aria-label="Utilisateur au hasard"
              onClick={() => setUserId(1 + Math.floor(Math.random() * 610))}
              className="pressable grid size-10 shrink-0 cursor-pointer place-items-center rounded-xl border border-white/10 bg-white/5 hover:bg-white/10"
            >
              <Shuffle className="size-4" aria-hidden="true" />
            </button>
          </div>
        </label>

        <label className="block">
          <span className="flex justify-between text-sm text-slate-300">
            <span>Poids du collaboratif α</span>
            <span className="tabular-nums text-white">{alpha.toFixed(1)}</span>
          </span>
          <input
            type="range"
            min="0"
            max="1"
            step="0.1"
            value={alpha}
            onChange={(e) => setAlpha(Number(e.target.value))}
            className="mt-2 w-full accent-rose-500"
          />
          <span className="flex justify-between text-xs text-slate-500">
            <span>Contenu</span>
            <span>SVD (retenu : α = 1)</span>
          </span>
        </label>

        <fieldset>
          <legend className="text-sm text-slate-300">Humeur</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            <Chip active={!mood} onClick={() => setMood(null)}>
              Aucune
            </Chip>
            {moods.map((m) => (
              <Chip key={m.id} active={mood === m.id} onClick={() => setMood(m.id)}>
                {m.id}
              </Chip>
            ))}
          </div>
        </fieldset>

        <label className="flex cursor-pointer items-center gap-3 text-sm text-slate-300">
          <input type="checkbox" checked={diversity} onChange={(e) => setDiversity(e.target.checked)} className="size-4 accent-rose-500" />
          Diversifier les genres (MMR)
        </label>

        <button type="submit" className="pressable w-full cursor-pointer rounded-xl bg-cta px-4 py-2.5 font-medium text-white hover:bg-cta-hover">
          Recommander
        </button>
      </form>
      <Results {...state} onSimilar={onSimilar} emptyText="Choisissez un utilisateur MovieLens puis cliquez sur « Recommander »." />
    </div>
  );
}

function NewUser({ genres, moods }) {
  const [picked, setPicked] = useState([]);
  const [mood, setMood] = useState(null);
  const [state, run] = useRequest();
  const toggle = (g) => setPicked((p) => (p.includes(g) ? p.filter((x) => x !== g) : [...p, g]));

  const submit = () =>
    run(
      api("/recommendations/new-user", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ genres: picked, top_n: 10, mood }),
      }),
    );

  return (
    <div className="grid gap-8 lg:grid-cols-[300px_1fr]">
      <div className="space-y-6">
        <fieldset>
          <legend className="text-sm text-slate-300">Vos genres préférés (cold start)</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {genres.map((g) => (
              <Chip key={g} active={picked.includes(g)} onClick={() => toggle(g)}>
                {g}
              </Chip>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend className="text-sm text-slate-300">Humeur</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            <Chip active={!mood} onClick={() => setMood(null)}>
              Aucune
            </Chip>
            {moods.map((m) => (
              <Chip key={m.id} active={mood === m.id} onClick={() => setMood(m.id)}>
                {m.id}
              </Chip>
            ))}
          </div>
        </fieldset>
        <button
          type="button"
          disabled={!picked.length}
          onClick={submit}
          className="pressable w-full cursor-pointer rounded-xl bg-cta px-4 py-2.5 font-medium text-white hover:bg-cta-hover disabled:cursor-not-allowed disabled:opacity-40"
        >
          Recommander
        </button>
      </div>
      <Results {...state} emptyText="Sans historique, CineMatch recommande les films les mieux notés des genres choisis." />
    </div>
  );
}

function Similar({ seed }) {
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState([]);
  const [selected, setSelected] = useState(null);
  const [state, run] = useRequest();

  const pick = (movie) => {
    setSelected(movie);
    setMatches([]);
    run(api(`/movies/${movie.movie_id}/similar?top_n=10`));
  };

  useEffect(() => {
    if (seed) pick(seed);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seed]);

  const search = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    try {
      setMatches(await api(`/movies/search?q=${encodeURIComponent(query)}&limit=8`));
    } catch {
      setMatches([]);
    }
  };

  return (
    <div className="grid gap-8 lg:grid-cols-[300px_1fr]">
      <div>
        <form onSubmit={search} className="flex gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Titre (ex. Matrix)"
            aria-label="Rechercher un film"
            className="w-full rounded-xl border border-white/10 bg-ink-850 px-3 py-2"
          />
          <button type="submit" aria-label="Rechercher" className="pressable grid size-10 shrink-0 cursor-pointer place-items-center rounded-xl bg-cta hover:bg-cta-hover">
            <Search className="size-4" aria-hidden="true" />
          </button>
        </form>
        <ul className="mt-3 space-y-1">
          {matches.map((m) => (
            <li key={m.movie_id}>
              <button type="button" onClick={() => pick(m)} className="w-full cursor-pointer rounded-lg px-3 py-2 text-left text-sm hover:bg-white/5">
                {m.title}
              </button>
            </li>
          ))}
        </ul>
        {selected && (
          <p className="mt-4 text-sm text-slate-400">
            Films proches de <span className="text-white">{selected.title}</span> (TF-IDF sur les genres, similarité cosinus).
          </p>
        )}
      </div>
      <Results {...state} emptyText="Recherchez un film pour voir ceux qui lui ressemblent." />
    </div>
  );
}

export default function LiveApp() {
  const [tab, setTab] = useState("known");
  const [online, setOnline] = useState(null);
  const [genres, setGenres] = useState([]);
  const [moods, setMoods] = useState([]);
  const [seed, setSeed] = useState(null);

  useEffect(() => {
    api("/health")
      .then(() => Promise.all([api("/genres"), api("/moods")]))
      .then(([g, m]) => {
        setGenres(g);
        setMoods(m);
        setOnline(true);
      })
      .catch(() => setOnline(false));
  }, []);

  const showSimilar = (movie) => {
    setSeed(movie);
    setTab("similar");
  };

  return (
    <section id="essayer" className="mx-auto max-w-6xl px-4 py-24 sm:py-32">
      <SectionHeading eyebrow="Application" title="Essayez CineMatch en direct.">
        Ces recommandations viennent des vrais modèles entraînés sur Train : PureSVD, Content-Based, cold start par genres,
        humeur et diversité.
      </SectionHeading>

      <div className="mt-10 rounded-3xl border border-white/10 bg-ink-900/60 p-4 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div role="tablist" aria-label="Mode" className="flex flex-wrap gap-1 rounded-2xl bg-white/5 p-1">
            {TABS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                role="tab"
                type="button"
                aria-selected={tab === id}
                onClick={() => setTab(id)}
                className={`flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-sm transition-colors ${
                  tab === id ? "bg-white/15 text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                <Icon className="size-4" aria-hidden="true" />
                {label}
              </button>
            ))}
          </div>
          <span className="flex items-center gap-2 text-xs text-slate-400">
            <span
              className={`size-2 rounded-full ${online === null ? "bg-slate-500" : online ? "bg-emerald-400" : "bg-rose-500"}`}
              aria-hidden="true"
            />
            {online === null ? "Connexion à l'API…" : online ? "API connectée" : `API hors ligne (${API})`}
          </span>
        </div>

        <div className="mt-6">
          {tab === "known" && <KnownUser moods={moods} onSimilar={showSimilar} />}
          {tab === "new" && <NewUser genres={genres} moods={moods} />}
          {tab === "similar" && <Similar seed={seed} />}
        </div>
      </div>
    </section>
  );
}
