/**
 * pages/PipelineRunPage.jsx
 * Displays the live/completed pipeline run with all 5 stage results.
 * Auto-polls while run is in progress.
 */

import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import ReactMarkdown from "react-markdown";
import { usePipelineRun, useCancelRun, useRetryRun } from "../hooks/useQueries";

const STAGES = [
  { id: "cleaning", label: "Data Cleaning", icon: "🧹", color: "blue" },
  { id: "transformation", label: "Transformation", icon: "⚙️", color: "violet" },
  { id: "analysis", label: "Statistical Analysis", icon: "📊", color: "emerald" },
  { id: "visualization", label: "Visualizations", icon: "📈", color: "amber" },
  { id: "summary", label: "Executive Summary", icon: "📋", color: "rose" },
];

const STATUS_COLORS = {
  queued: "text-gray-400 bg-gray-800",
  running: "text-blue-400 bg-blue-950 animate-pulse",
  completed: "text-emerald-400 bg-emerald-950",
  failed: "text-red-400 bg-red-950",
  skipped: "text-gray-500 bg-gray-800",
  pending: "text-gray-500 bg-gray-800",
};

function StageCard({ stage, stageResult, isSelected, onClick }) {
  const status = stageResult?.status || "pending";
  return (
    <button
      onClick={onClick}
      disabled={!stageResult?.raw_output}
      className={`flex flex-col gap-2 p-4 rounded-xl border transition-all text-left w-full
        ${isSelected
          ? "border-blue-500 bg-blue-950/30"
          : "border-gray-800 bg-gray-900 hover:border-gray-700"
        }
        disabled:cursor-default`}
    >
      <span className="text-2xl">{stage.icon}</span>
      <span className="text-sm font-semibold text-gray-200">{stage.label}</span>
      <span className={`text-xs px-2 py-0.5 rounded-full font-medium w-fit ${STATUS_COLORS[status]}`}>
        {status}
      </span>
      {stageResult?.duration_seconds && (
        <span className="text-xs text-gray-600">{stageResult.duration_seconds.toFixed(1)}s</span>
      )}
    </button>
  );
}

function FindingBadge({ severity }) {
  const colors = {
    critical: "bg-red-950 text-red-400 border-red-900",
    high: "bg-orange-950 text-orange-400 border-orange-900",
    medium: "bg-yellow-950 text-yellow-400 border-yellow-900",
    low: "bg-blue-950 text-blue-400 border-blue-900",
    info: "bg-gray-800 text-gray-400 border-gray-700",
  };
  return (
    <span className={`text-xs px-2 py-0.5 rounded border font-medium ${colors[severity] || colors.info}`}>
      {severity}
    </span>
  );
}

function SummarySection({ summary }) {
  if (!summary) return null;
  return (
    <div className="space-y-6">
      {summary.dataset_overview && (
        <div>
          <h3 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-2">Dataset Overview</h3>
          <p className="text-gray-300 leading-relaxed">{summary.dataset_overview}</p>
        </div>
      )}
      {summary.key_findings?.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">Key Findings</h3>
          <div className="space-y-3">
            {summary.key_findings.map((f, i) => (
              <div key={i} className="flex gap-3 p-3 bg-gray-800 rounded-lg">
                <span className="text-blue-400 font-bold text-sm mt-0.5">›</span>
                <div>
                  <p className="text-white text-sm font-medium">{f.point}</p>
                  {f.implication && <p className="text-gray-400 text-xs mt-1">{f.implication}</p>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
      {summary.recommended_next_steps?.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">Next Steps</h3>
          <ol className="space-y-2">
            {summary.recommended_next_steps.map((step, i) => (
              <li key={i} className="flex gap-3 text-sm text-gray-300">
                <span className="text-cyan-400 font-bold">{i + 1}.</span>
                {step}
              </li>
            ))}
          </ol>
        </div>
      )}
      {summary.confidence_and_limitations && (
        <div className="p-4 bg-amber-950/30 border border-amber-900/50 rounded-xl">
          <h3 className="text-xs font-semibold text-amber-400 uppercase tracking-wider mb-2">Confidence & Limitations</h3>
          <p className="text-gray-300 text-sm leading-relaxed">{summary.confidence_and_limitations}</p>
        </div>
      )}
    </div>
  );
}

export default function PipelineRunPage() {
  const { runId } = useParams();
  const { data: run, isLoading } = usePipelineRun(runId);
  const cancelRun = useCancelRun();
  const retryRun = useRetryRun();
  const [selectedStage, setSelectedStage] = useState("cleaning");

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  if (!run) return <div className="text-gray-400 p-8">Run not found.</div>;

  const stageMap = {};
  run.stage_results?.forEach((sr) => { stageMap[sr.stage] = sr; });
  const currentStage = STAGES.find((s) => s.id === selectedStage);
  const stageResult = stageMap[selectedStage];
  const isSummary = selectedStage === "summary";
  const findings = stageResult?.findings || [];

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="flex items-start justify-between mb-8">
        <div>
          <div className="flex items-center gap-2 text-sm text-gray-500 mb-2">
            <Link to="/dashboard" className="hover:text-gray-300">Dashboard</Link>
            <span>/</span>
            <Link to="/pipeline" className="hover:text-gray-300">Pipeline</Link>
            <span>/</span>
            <span className="text-gray-300">Run</span>
          </div>
          <h1 className="text-2xl font-bold text-white">
            {run.name || `Pipeline Run`}
          </h1>
          <p className="text-gray-400 text-sm mt-1">
            Dataset: <span className="text-gray-200">{run.dataset}</span>
            {run.duration_seconds && (
              <span className="ml-3">· {run.duration_seconds.toFixed(1)}s total</span>
            )}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${STATUS_COLORS[run.status]}`}>
            {run.status}
          </span>
          {["queued", "running"].includes(run.status) && (
            <button
              onClick={() => cancelRun.mutate(runId)}
              className="px-4 py-2 text-sm border border-gray-700 text-gray-300 rounded-xl hover:bg-gray-800 transition"
            >
              Cancel
            </button>
          )}
          {["failed", "cancelled"].includes(run.status) && (
            <button
              onClick={() => retryRun.mutate(runId)}
              className="px-4 py-2 text-sm bg-blue-600 text-white rounded-xl hover:bg-blue-700 transition"
            >
              Retry
            </button>
          )}
        </div>
      </div>

      {/* Stage cards */}
      <div className="grid grid-cols-5 gap-3 mb-8">
        {STAGES.map((stage) => (
          <StageCard
            key={stage.id}
            stage={stage}
            stageResult={stageMap[stage.id]}
            isSelected={selectedStage === stage.id}
            onClick={() => setSelectedStage(stage.id)}
          />
        ))}
      </div>

      {/* Stage content */}
      {stageResult ? (
        <div className="bg-gray-900 border border-gray-800 rounded-2xl overflow-hidden">
          {/* Stage header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-gray-800">
            <div className="flex items-center gap-3">
              <span className="text-xl">{currentStage?.icon}</span>
              <div>
                <h2 className="font-semibold text-white">{currentStage?.label}</h2>
                <p className="text-xs text-gray-500">
                  {stageResult.tokens_used > 0 && `${stageResult.tokens_used} tokens`}
                  {stageResult.ai_model && ` · ${stageResult.ai_model}`}
                </p>
              </div>
            </div>
            {findings.length > 0 && (
              <span className="text-sm text-gray-400">{findings.length} findings</span>
            )}
          </div>

          <div className="grid grid-cols-3 divide-x divide-gray-800 min-h-[500px]">
            {/* Main content */}
            <div className="col-span-2 p-6 overflow-y-auto max-h-[600px]">
              {isSummary ? (
                <SummarySection summary={run.executive_summary} />
              ) : (
                <div className="prose prose-invert prose-sm max-w-none">
                  <ReactMarkdown>{stageResult.raw_output}</ReactMarkdown>
                </div>
              )}
            </div>

            {/* Findings sidebar */}
            <div className="p-4 overflow-y-auto max-h-[600px]">
              <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-4">
                Findings ({findings.length})
              </h3>
              {findings.length === 0 ? (
                <p className="text-gray-600 text-sm">No structured findings extracted.</p>
              ) : (
                <div className="space-y-3">
                  {findings.map((f) => (
                    <div key={f.id} className="p-3 bg-gray-800 rounded-xl border border-gray-700">
                      <div className="flex items-start justify-between gap-2 mb-1">
                        <p className="text-sm font-medium text-white leading-snug">{f.title}</p>
                        <FindingBadge severity={f.severity} />
                      </div>
                      <p className="text-xs text-gray-400 leading-relaxed line-clamp-3">{f.detail}</p>
                      {f.chart_type && (
                        <div className="mt-2 flex items-center gap-1.5 text-xs text-cyan-400">
                          <span>📈</span>
                          <span>{f.chart_type} · {f.chart_columns?.join(", ")}</span>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-12 text-center">
          <p className="text-gray-500">
            {["queued", "running"].includes(run.status)
              ? "This stage hasn't run yet. The pipeline will process stages sequentially."
              : "No results available for this stage."}
          </p>
        </div>
      )}
    </div>
  );
}
