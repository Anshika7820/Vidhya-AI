import React from "react";
import Dashboard from "../components/Dashboard";

export default function Home({
  chapters,
  papers,
  onStartNew,
  onOpenPaper,
  onRunIngestion,
  ingesting,
}) {
  return (
    <Dashboard
      chapters={chapters}
      papers={papers}
      onStartNew={onStartNew}
      onOpenPaper={onOpenPaper}
      onRunIngestion={onRunIngestion}
      ingesting={ingesting}
    />
  );
}
