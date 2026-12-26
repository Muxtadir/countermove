import Study from "./Study";
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    {location.pathname === "/study" ||
    (location.pathname === "/" && location.search === "?study") ? (
      <Study />
    ) : (
      <App />
    )}
  </React.StrictMode>,
);
import "./workspace.css";
