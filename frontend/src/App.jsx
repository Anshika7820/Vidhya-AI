import React, { Component, useEffect, useState } from "react";
import { api } from "./services/api";
import Home from "./pages/Home";
import CreatePaper from "./pages/CreatePaper";
import ReviewPaper from "./pages/ReviewPaper";
import AdminMonitoring from "./components/AdminMonitoring";

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "Unexpected UI error." };
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="max-w-xl mx-auto mt-16 p-6 bg-white rounded-xl border border-rose-200 shadow-sm">
          <h2 className="text-base font-bold text-rose-800">Application Error</h2>
          <p className="text-xs text-slate-600 mt-1">{this.state.message}</p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-4 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold"
          >
            Reload App
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  const [view, setView] = useState("home"); // home | create | review | admin
  const [chapters, setChapters] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [papers, setPapers] = useState([]);
  const [activePaper, setActivePaper] = useState(null);
  const [ingesting, setIngesting] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [busyAll, setBusyAll] = useState(false);
  const [bannerError, setBannerError] = useState("");

  const loadInitial = async () => {
    try {
      const [chs, tpls, pprs] = await Promise.all([
        api.getChapters(),
        api.getTemplates(),
        api.listPapers(),
      ]);
      setChapters(Array.isArray(chs) ? chs : []);
      setTemplates(Array.isArray(tpls) ? tpls : []);
      setPapers(Array.isArray(pprs) ? pprs : []);
    } catch (err) {
      setBannerError(err.message);
    }
  };

  useEffect(() => {
    loadInitial();
  }, []);

  const handleRunIngestion = async () => {
    setIngesting(true);
    setBannerError("");
    try {
      const needsDownload = chapters.some((c) => !c.ingested);
      if (needsDownload) {
        try {
          const res = await api.adminNcertFetch(false);
          if (res?.status === "failed" && Array.isArray(res.errors) && res.errors.length > 0) {
            setBannerError(`NCERT sync failed: ${res.errors[0]}`);
          }
        } catch (fetchErr) {
          if (String(fetchErr?.message || "").toLowerCase().includes("unauthorized")) {
            await api.runIngestion(false);
          } else {
            throw fetchErr;
          }
        }
      } else {
        await api.runIngestion(false);
      }
      await loadInitial();
    } catch (err) {
      setBannerError(err.message);
    } finally {
      setIngesting(false);
    }
  };

  const handleCreateAndGenerate = async (payload) => {
    setGenerating(true);
    setBannerError("");
    try {
      const created = await api.createPaper(payload);
      const generated = await api.generatePaper(created.paper_id);
      setActivePaper(generated);
      setPapers((prev) => [generated, ...prev.filter((p) => p.paper_id !== generated.paper_id)]);
      setView("review");
    } catch (err) {
      setBannerError(err.message);
      throw err;
    } finally {
      setGenerating(false);
    }
  };

  const handleOpenPaper = async (paperId) => {
    setBannerError("");
    try {
      const paper = await api.getPaper(paperId);
      setActivePaper(paper);
      setView("review");
    } catch (err) {
      setBannerError(err.message);
    }
  };

  const refreshActivePaper = async (paperId) => {
    const updated = await api.getPaper(paperId);
    setActivePaper(updated);
    setPapers((prev) => prev.map((p) => (p.paper_id === updated.paper_id ? updated : p)));
  };

  const handleLockToggle = async (questionId, isLocked) => {
    setBusyId(questionId);
    try {
      await api.lockQuestion(questionId, isLocked);
      await refreshActivePaper(activePaper.paper_id);
    } catch (err) {
      setBannerError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleRegenerate = async (questionId) => {
    setBusyId(questionId);
    try {
      await api.regenerateQuestion(questionId);
      await refreshActivePaper(activePaper.paper_id);
    } catch (err) {
      setBannerError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleRefine = async (questionId, instruction) => {
    setBusyId(questionId);
    try {
      await api.refineQuestion(questionId, instruction);
      await refreshActivePaper(activePaper.paper_id);
    } finally {
      setBusyId(null);
    }
  };

  const handleEdit = async (questionId, payload) => {
    setBusyId(questionId);
    try {
      await api.editQuestion(questionId, payload);
      await refreshActivePaper(activePaper.paper_id);
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (questionId) => {
    setBusyId(questionId);
    try {
      await api.deleteQuestion(questionId);
      await refreshActivePaper(activePaper.paper_id);
    } catch (err) {
      setBannerError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleRegenerateUnlocked = async () => {
    if (!activePaper) return;
    setBusyAll(true);
    setBannerError("");
    try {
      const updated = await api.regenerateUnlocked(activePaper.paper_id);
      setActivePaper(updated);
      setPapers((prev) => prev.map((p) => (p.paper_id === updated.paper_id ? updated : p)));
    } catch (err) {
      setBannerError(err.message);
    } finally {
      setBusyAll(false);
    }
  };

  return (
    <ErrorBoundary>
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 py-3 flex items-center justify-between">
          <button
            type="button"
            onClick={() => setView("home")}
            className="flex items-center gap-2 text-left"
          >
            <span className="h-8 w-8 rounded-lg bg-indigo-600 text-white font-bold flex items-center justify-center text-sm">
              V
            </span>
            <div>
              <div className="text-sm font-bold text-slate-900 leading-tight">Vidhya RAG Studio</div>
              <div className="text-[11px] text-slate-500">Class 10 NCERT Maths Generator</div>
            </div>
          </button>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setView("home")}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium ${
                view === "home" ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              Dashboard
            </button>
            <button
              type="button"
              onClick={() => setView("create")}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium ${
                view === "create"
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              Create Paper
            </button>
            <button
              type="button"
              onClick={() => setView("admin")}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium ${
                view === "admin"
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              AI &amp; RAG Monitoring
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-6">
        {bannerError && (
          <div className="mb-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center justify-between">
            <span>{bannerError}</span>
            <button
              type="button"
              onClick={() => setBannerError("")}
              className="font-semibold underline ml-4"
            >
              Dismiss
            </button>
          </div>
        )}

        {view === "home" && (
          <Home
            chapters={chapters}
            papers={papers}
            onStartNew={() => setView("create")}
            onOpenPaper={handleOpenPaper}
            onRunIngestion={handleRunIngestion}
            ingesting={ingesting}
          />
        )}

        {view === "create" && (
          <CreatePaper
            chapters={chapters}
            templates={templates}
            onCreateAndGenerate={handleCreateAndGenerate}
            onBack={() => setView("home")}
            generating={generating}
          />
        )}

        {view === "review" && (
          <ReviewPaper
            paper={activePaper}
            onBack={() => setView("home")}
            onLockToggle={handleLockToggle}
            onRegenerate={handleRegenerate}
            onRefine={handleRefine}
            onEdit={handleEdit}
            onDelete={handleDelete}
            onRegenerateUnlocked={handleRegenerateUnlocked}
            busyId={busyId}
            busyAll={busyAll}
          />
        )}

        {view === "admin" && <AdminMonitoring />}
      </main>
    </div>
    </ErrorBoundary>
  );
}
