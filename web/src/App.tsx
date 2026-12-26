import { useEffect, useState } from "react";
import { HashRouter, Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { DataContext, loadData, longDate, type AppData } from "./data";
import { TipProvider } from "./components/ui";
import Home from "./pages/Home";
import Dashboard from "./pages/Dashboard";
import Predictor from "./pages/Predictor";
import Squads from "./pages/Squads";
import About from "./pages/About";

const PAGES = [
  { to: "/", label: "Home" },
  { to: "/dashboard", label: "Dashboard" },
  { to: "/predictor", label: "Predictor" },
  { to: "/squads", label: "Squads" },
  { to: "/about", label: "About" },
];

// Shown in the footer. A link that is left empty is not shown.
const TEAM = [
  { name: "Abdullah Jawad", github: "https://github.com/ajawad06", linkedin: "" },
  { name: "Muhammad Fasih ul Islam", github: "", linkedin: "" },
];

// Where the data comes from, also shown in the footer
const SOURCES = [
  { name: "football-data.co.uk", url: "https://www.football-data.co.uk/englandm.php" },
  { name: "Transfermarkt datasets", url: "https://github.com/dcaribou/transfermarkt-datasets" },
  { name: "fixturedownload.com", url: "https://fixturedownload.com/" },
];

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

export default function App() {
  const [data, setData] = useState<AppData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadData().then(setData).catch((e) => setError(String(e.message ?? e)));
  }, []);

  if (error) return <div className="loading"><p>Could not load the forecast. {error}</p></div>;
  if (!data) return <div className="loading"><p>Loading the forecast…</p></div>;

  return (
    <DataContext.Provider value={data}>
      <TipProvider>
        <HashRouter>
          <ScrollToTop />
          <Layout data={data} />
        </HashRouter>
      </TipProvider>
    </DataContext.Provider>
  );
}

function Layout({ data }: { data: AppData }) {
  const s = data.season;
  const { pathname } = useLocation();
  const home = !PAGES.slice(1).some((p) => p.to === pathname);
  return (
    <div className={home ? "on-home" : undefined}>
      <header className="topbar">
        <div className="wrap">
          {/* The poster on Home already says the name */}
          {!home && <NavLink to="/" className="wordmark">Premier League 26/27 Predictor</NavLink>}
          <nav className="nav" aria-label="Pages">
            {PAGES.map((p) => (
              <NavLink key={p.to} to={p.to} end={p.to === "/"}>
                {p.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main>
        {home ? (
          <Home />
        ) : (
          <Routes>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/predictor" element={<Predictor />} />
            <Route path="/squads" element={<Squads />} />
            <Route path="/about" element={<About />} />
          </Routes>
        )}
      </main>
      <footer>
        <div className="wrap">
          <div className="foot-team">
            <p>Made by</p>
            {TEAM.map((m) => (
              <div className="member" key={m.name}>
                <b>{m.name}</b>
                {m.github && <a href={m.github} target="_blank" rel="noreferrer">GitHub</a>}
                {m.linkedin && <a href={m.linkedin} target="_blank" rel="noreferrer">LinkedIn</a>}
              </div>
            ))}
          </div>
          <nav className="foot-list" aria-label="Footer">
            <p>Pages</p>
            {PAGES.map((p) => <Link key={p.to} to={p.to} onClick={() => window.scrollTo(0, 0)}>{p.label}</Link>)}
          </nav>
          <div className="foot-list">
            <p>Data from</p>
            {SOURCES.map((d) => <a key={d.name} href={d.url} target="_blank" rel="noreferrer">{d.name}</a>)}
          </div>
          <div className="foot-note">
            <p>Premier League 26/27 Predictor. Results up to {longDate(s.data_up_to)}.</p>
            <p>A machine learning student project. All logos belong to the Premier League and its clubs.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
