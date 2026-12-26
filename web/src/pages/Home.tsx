// Home: a poster with the trophy cutting through the title, the season as a race,
// then the next round of games.
import { lazy, Suspense, useState } from "react";
import NextGames from "../components/NextGames";
import Race from "../components/Race";
import { useData } from "../data";
import picture from "../models/trophy.avif";
import { trophyModel } from "../trophyModel";

// The 3D trophy is a big download, so a picture of it stands there until it is ready
const load3D = () => {
  trophyModel().catch(() => {}); // Trophy.tsx reports the error
  return import("../components/Trophy");
};
const Trophy = lazy(load3D);
if (location.hash.length <= 2) load3D(); // on Home, start without waiting for the data

export default function Home() {
  const { season } = useData();
  // The ribbons start in our pick's colour, then follow the winner of the race
  const [winner, setWinner] = useState(season.forecast[0].team);

  return (
    <>
      <section className="stage">
        {/* The trophy stands between the words, and in place of the slash in 26/27 */}
        <h1 className="poster" aria-label="Premier League 26/27">
          {["Premier", "League", "26", "27"].map((part) => <span key={part} aria-hidden="true">{part}</span>)}
        </h1>
        <div className="trophy">
          <img src={picture} alt="" decoding="sync" />
          <Suspense fallback={null}>
            <Trophy champions={season.champions} season={season.season} winner={winner} />
          </Suspense>
        </div>
      </section>
      <Race onWinner={setWinner} />
      <NextGames />
    </>
  );
}
