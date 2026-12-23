import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

function App() {
  const [status, setStatus] = useState("Checking the registry service…");

  useEffect(() => {
    fetch("http://localhost:8000/api/v1/health")
      .then((r) => r.json())
      .then((body: { database: string }) =>
        setStatus(
          body.database === "up"
            ? "The API and database are running."
            : "The API is running, but it cannot reach the database.",
        ),
      )
      .catch(() => setStatus("Cannot reach the API. Check that the backend is running."));
  }, []);

  return (
    <main>
      <h1>Nigerian Registry</h1>
      <p role="status">{status}</p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
