import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/archivo";
import App from "./App";
import { loadData } from "./data";

// index.html already shows the top of Home. React takes over once the data is here
const root = createRoot(document.getElementById("root")!);
loadData()
  .then((data) => root.render(<StrictMode><App data={data} /></StrictMode>))
  .catch((e) => root.render(<div className="loading"><p>Could not load the forecast. {String(e.message ?? e)}</p></div>));
