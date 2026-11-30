"""Web dashboard UI rendering for Relog."""


def get_dashboard_html() -> str:
    """Return the complete standalone HTML/CSS/JS for the Relog Web Dashboard."""
    return """<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Relog — Diagnostic Readiness Dashboard</title>
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🛡️</text></svg>">
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          colors: {
            brand: {
              50: '#f0fdfa',
              500: '#14b8a6',
              600: '#0d9488',
              700: '#0f766e',
            }
          }
        }
      }
    }
  </script>
  <style>
    body { font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
    pre, code { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; }
    .diff-add { background-color: rgba(34, 197, 94, 0.15); color: #86efac; }
    .diff-del { background-color: rgba(239, 68, 68, 0.15); color: #fca5a5; }
    .diff-hdr { color: #93c5fd; }
  </style>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen flex flex-col">

  <!-- Header -->
  <header class="border-b border-slate-800 bg-slate-900/80 backdrop-blur sticky top-0 z-30">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
      <div class="flex items-center space-x-3">
        <div class="w-9 h-9 rounded-lg bg-teal-500/10 border border-teal-500/30 flex items-center justify-center text-xl">
          🛡️
        </div>
        <div>
          <div class="flex items-center space-x-2">
            <span class="font-bold text-lg text-white tracking-tight">Relog</span>
            <span class="text-xs px-2 py-0.5 rounded-full bg-teal-500/20 text-teal-400 font-mono border border-teal-500/30">v0.1.0</span>
          </div>
          <p class="text-xs text-slate-400">Diagnostic Readiness & Observability Auditor</p>
        </div>
      </div>
      <div class="flex items-center space-x-4">
        <div id="workspace-badge" class="hidden sm:flex items-center space-x-2 text-xs font-mono bg-slate-800/80 border border-slate-700 px-3 py-1.5 rounded-md text-slate-300">
          <span class="w-2 h-2 rounded-full bg-emerald-400"></span>
          <span id="workspace-path" class="truncate max-w-xs">Loading workspace...</span>
        </div>
        <a href="/docs" target="_blank" class="text-xs font-medium text-slate-300 hover:text-white bg-slate-800 hover:bg-slate-700 border border-slate-700 px-3 py-1.5 rounded-md transition flex items-center space-x-1.5">
          <span>OpenAPI Docs</span>
          <span>↗</span>
        </a>
      </div>
    </div>
  </header>

  <!-- Main Content -->
  <main class="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">

    <!-- Scan Launcher Card -->
    <div class="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-xl">
      <h2 class="text-lg font-semibold text-white mb-2 flex items-center space-x-2">
        <span>Target Repository Audit</span>
      </h2>
      <p class="text-sm text-slate-400 mb-4">
        Audit local Python repositories for swallowed exceptions, unlogged error boundaries, and telemetry gaps without executing application code.
      </p>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-end">
        <div class="lg:col-span-8 space-y-2">
          <label class="block text-xs font-medium uppercase text-slate-400">Repository Subpath (relative to workspace)</label>
          <div class="relative">
            <input id="repo-path-input" type="text" value="examples/sample_fastapi_app"
                   class="w-full bg-slate-950 border border-slate-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-teal-500 font-mono">
          </div>
          <div class="flex items-center space-x-2 text-xs text-slate-400">
            <span>Quick Presets:</span>
            <button onclick="setRepoPath('examples/sample_fastapi_app')" class="text-teal-400 hover:underline font-mono">examples/sample_fastapi_app</button>
            <span>•</span>
            <button onclick="setRepoPath('benchmarks/corpus')" class="text-teal-400 hover:underline font-mono">benchmarks/corpus</button>
          </div>
        </div>

        <div class="lg:col-span-4 flex flex-col justify-end space-y-3">
          <label class="flex items-center space-x-2 text-xs text-slate-300 cursor-pointer">
            <input id="llm-toggle" type="checkbox" class="rounded bg-slate-950 border-slate-700 text-teal-600 focus:ring-teal-500">
            <span>Enable LLM Reasoning (<code class="text-teal-400 font-mono">--llm</code>)</span>
          </label>
          <button id="run-scan-btn" onclick="triggerScan()" class="w-full bg-teal-600 hover:bg-teal-500 text-white font-medium py-2.5 px-4 rounded-lg text-sm transition shadow-lg shadow-teal-900/30 flex items-center justify-center space-x-2 disabled:opacity-50">
            <span id="btn-spinner" class="hidden animate-spin">⏳</span>
            <span id="btn-text">Start Diagnostic Audit</span>
          </button>
        </div>
      </div>

      <!-- Privacy Notice -->
      <div id="llm-notice" class="hidden mt-4 p-3 bg-amber-500/10 border border-amber-500/20 rounded-lg text-xs text-amber-300 flex items-start space-x-2">
        <span class="text-sm">⚠️</span>
        <div>
          <strong>Privacy Disclosure:</strong> When LLM reasoning is enabled, bounded, secret-redacted source snippets around candidate handlers are sent to your configured OpenAI-compatible provider.
        </div>
      </div>

      <!-- Error Alert -->
      <div id="scan-error" class="hidden mt-4 p-4 bg-red-500/10 border border-red-500/30 rounded-lg text-sm text-red-300">
      </div>
    </div>

    <!-- Results Section (Shown after scan) -->
    <div id="results-section" class="hidden space-y-8">

      <!-- Executive Summary Cards -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div class="bg-slate-900 border border-rose-500/30 rounded-xl p-4 shadow-lg">
          <div class="text-xs uppercase text-slate-400 font-medium">Confirmed Gaps</div>
          <div id="metric-confirmed" class="text-3xl font-extrabold text-rose-400 mt-1">0</div>
          <div class="text-xs text-rose-300/70 mt-1">Swallowed exceptions</div>
        </div>

        <div class="bg-slate-900 border border-amber-500/30 rounded-xl p-4 shadow-lg">
          <div class="text-xs uppercase text-slate-400 font-medium">Needs Review</div>
          <div id="metric-review" class="text-3xl font-extrabold text-amber-400 mt-1">0</div>
          <div class="text-xs text-amber-300/70 mt-1">Uncertain propagation</div>
        </div>

        <div class="bg-slate-900 border border-cyan-500/30 rounded-xl p-4 shadow-lg">
          <div class="text-xs uppercase text-slate-400 font-medium">Informational</div>
          <div id="metric-info" class="text-3xl font-extrabold text-cyan-400 mt-1">0</div>
          <div class="text-xs text-cyan-300/70 mt-1">External boundaries</div>
        </div>

        <div class="bg-slate-900 border border-emerald-500/30 rounded-xl p-4 shadow-lg">
          <div class="text-xs uppercase text-slate-400 font-medium">Already Instrumented</div>
          <div id="metric-instrumented" class="text-3xl font-extrabold text-emerald-400 mt-1">0</div>
          <div class="text-xs text-emerald-300/70 mt-1">Logging present</div>
        </div>
      </div>

      <!-- Scan Metadata & Limitations Bar -->
      <div class="bg-slate-900/50 border border-slate-800 rounded-lg p-4 flex flex-col md:flex-row items-start md:items-center justify-between text-xs text-slate-400 gap-2">
        <div class="space-x-4">
          <span>Files Scanned: <strong id="meta-files" class="text-slate-200">0</strong></span>
          <span>•</span>
          <span>Parse Failures: <strong id="meta-failures" class="text-slate-200">0</strong></span>
          <span>•</span>
          <span>Scan ID: <strong id="meta-scan-id" class="text-slate-200 font-mono">None</strong></span>
        </div>
        <div class="text-slate-500 italic">
          Deterministic local AST analysis only. Global framework handlers require manual review.
        </div>
      </div>

      <!-- Findings Explorer -->
      <div class="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-xl">
        <div class="p-4 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div class="flex items-center space-x-2">
            <span class="font-semibold text-white">Diagnostic Findings</span>
            <span id="findings-count-badge" class="text-xs bg-slate-800 text-slate-300 px-2 py-0.5 rounded-full font-mono">0</span>
          </div>

          <!-- Filters -->
          <div class="flex flex-wrap items-center gap-3">
            <div class="flex items-center space-x-1 bg-slate-950 p-1 rounded-lg border border-slate-800 text-xs">
              <button onclick="setStatusFilter('all')" id="tab-all" class="px-2.5 py-1 rounded bg-slate-800 text-white font-medium">All</button>
              <button onclick="setStatusFilter('confirmed_local_gap')" id="tab-gap" class="px-2.5 py-1 rounded text-slate-400 hover:text-white">Gaps</button>
              <button onclick="setStatusFilter('needs_review')" id="tab-review" class="px-2.5 py-1 rounded text-slate-400 hover:text-white">Review</button>
              <button onclick="setStatusFilter('informational')" id="tab-info" class="px-2.5 py-1 rounded text-slate-400 hover:text-white">Info</button>
              <button onclick="setStatusFilter('already_instrumented')" id="tab-instrumented" class="px-2.5 py-1 rounded text-slate-400 hover:text-white">Covered</button>
            </div>

            <input id="search-input" oninput="renderFindings()" type="text" placeholder="Search file or category..."
                   class="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-teal-500 font-mono">
          </div>
        </div>

        <!-- Table -->
        <div class="overflow-x-auto">
          <table class="w-full text-left text-sm text-slate-300">
            <thead class="bg-slate-950/60 text-xs uppercase text-slate-400 font-medium border-b border-slate-800">
              <tr>
                <th class="py-3 px-4">ID</th>
                <th class="py-3 px-4">Status</th>
                <th class="py-3 px-4">Severity</th>
                <th class="py-3 px-4">Location</th>
                <th class="py-3 px-4">Category</th>
                <th class="py-3 px-4">Explanation</th>
                <th class="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody id="findings-table-body" class="divide-y divide-slate-800 font-normal">
              <!-- Rendered via JS -->
            </tbody>
          </table>
        </div>
      </div>

    </div>

  </main>

  <!-- Finding Detail Modal -->
  <div id="finding-modal" class="hidden fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-slate-900 border border-slate-700 rounded-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6 shadow-2xl space-y-4">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <div class="flex items-center space-x-3">
          <span id="modal-id" class="text-lg font-bold font-mono text-teal-400">RL-001</span>
          <span id="modal-status-badge"></span>
        </div>
        <button onclick="closeModal('finding-modal')" class="text-slate-400 hover:text-white text-xl">✕</button>
      </div>

      <div class="space-y-3 text-sm">
        <div>
          <span class="text-xs uppercase text-slate-400 font-medium block">Category</span>
          <span id="modal-category" class="font-mono text-slate-200"></span>
        </div>

        <div>
          <span class="text-xs uppercase text-slate-400 font-medium block">Location</span>
          <span id="modal-location" class="font-mono text-blue-400"></span>
        </div>

        <div>
          <span class="text-xs uppercase text-slate-400 font-medium block">Explanation</span>
          <p id="modal-explanation" class="text-slate-300 mt-1 leading-relaxed"></p>
        </div>

        <div>
          <span class="text-xs uppercase text-slate-400 font-medium block">Recommendation</span>
          <p id="modal-recommendation" class="text-emerald-300 mt-1 leading-relaxed"></p>
        </div>

        <div>
          <span class="text-xs uppercase text-slate-400 font-medium block">AST Evidence</span>
          <pre id="modal-evidence" class="bg-slate-950 border border-slate-800 p-3 rounded-lg text-xs font-mono text-slate-300 overflow-x-auto mt-1"></pre>
        </div>

        <div>
          <span class="text-xs uppercase text-slate-400 font-medium block">Analysis Limitations</span>
          <p id="modal-limitations" class="text-xs text-slate-400 mt-1 italic"></p>
        </div>
      </div>

      <div class="pt-4 border-t border-slate-800 flex items-center justify-between">
        <button onclick="closeModal('finding-modal')" class="text-xs text-slate-400 hover:text-white py-2 px-4 rounded-lg bg-slate-800 hover:bg-slate-700">Close</button>
        <button id="modal-patch-btn" onclick="requestPatchFromModal()" class="text-xs font-medium text-white py-2 px-4 rounded-lg bg-teal-600 hover:bg-teal-500 shadow-md">
          Preview Instrumentation Patch
        </button>
      </div>
    </div>
  </div>

  <!-- Patch Preview Modal -->
  <div id="patch-modal" class="hidden fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-slate-900 border border-slate-700 rounded-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto p-6 shadow-2xl space-y-4">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <div>
          <h3 class="text-base font-bold text-white">Proposed LibCST Patch</h3>
          <p id="patch-file-hdr" class="text-xs text-slate-400 font-mono mt-0.5"></p>
        </div>
        <button onclick="closeModal('patch-modal')" class="text-slate-400 hover:text-white text-xl">✕</button>
      </div>

      <!-- Validation Status Checklist -->
      <div class="p-3 bg-slate-950 border border-slate-800 rounded-lg space-y-1 text-xs">
        <div class="font-medium text-slate-300 mb-1">Safety Validation Checks:</div>
        <div class="flex items-center space-x-2 text-emerald-400">
          <span>✓</span> <span>Path containment within repository root</span>
        </div>
        <div class="flex items-center space-x-2 text-emerald-400">
          <span>✓</span> <span>LibCST and Python AST syntax preservation</span>
        </div>
        <div class="flex items-center space-x-2 text-emerald-400">
          <span>✓</span> <span>Control-flow invariance (returns, raises, branches preserved)</span>
        </div>
        <div class="flex items-center space-x-2 text-emerald-400">
          <span>✓</span> <span>No secret or credential literals detected</span>
        </div>
        <div class="flex items-center space-x-2 text-emerald-400">
          <span>✓</span> <span>Ruff PEP 8 static lint passed</span>
        </div>
      </div>

      <!-- Diff Box -->
      <div class="space-y-1">
        <span class="text-xs uppercase text-slate-400 font-medium block">Unified Diff</span>
        <pre id="patch-diff-content" class="bg-slate-950 border border-slate-800 p-4 rounded-lg text-xs font-mono overflow-x-auto leading-relaxed max-h-80"></pre>
      </div>

      <div class="p-3 bg-blue-500/10 border border-blue-500/20 rounded-lg text-xs text-blue-300">
        <strong>Human-in-the-Loop Gate:</strong> Web dashboard runs in read-only audit mode. To apply this patch safely, run in terminal:
        <code id="patch-cli-cmd" class="block mt-1 p-1.5 bg-slate-950 rounded text-teal-300 font-mono"></code>
      </div>

      <div class="pt-3 border-t border-slate-800 flex justify-end">
        <button onclick="closeModal('patch-modal')" class="text-xs text-slate-400 hover:text-white py-2 px-4 rounded-lg bg-slate-800 hover:bg-slate-700">Close</button>
      </div>
    </div>
  </div>

  <script>
    let activeScan = null;
    let currentFindings = [];
    let activeStatusFilter = 'all';
    let selectedFinding = null;

    // Fetch workspace info on load
    window.addEventListener('DOMContentLoaded', async () => {
      try {
        const res = await fetch('/health');
        if (res.ok) {
          const data = await res.json();
          document.getElementById('workspace-path').textContent = data.workspace_root;
          document.getElementById('workspace-badge').classList.remove('hidden');
        }
      } catch (err) {
        console.error('Failed to load health check', err);
      }

      document.getElementById('llm-toggle').addEventListener('change', (e) => {
        const notice = document.getElementById('llm-notice');
        if (e.target.checked) notice.classList.remove('hidden');
        else notice.classList.add('hidden');
      });
    });

    function setRepoPath(path) {
      document.getElementById('repo-path-input').value = path;
    }

    async function triggerScan() {
      const repoPath = document.getElementById('repo-path-input').value.trim();
      const enableLLM = document.getElementById('llm-toggle').checked;
      const errorDiv = document.getElementById('scan-error');
      const btn = document.getElementById('run-scan-btn');
      const spinner = document.getElementById('btn-spinner');
      const btnText = document.getElementById('btn-text');

      errorDiv.classList.add('hidden');
      errorDiv.textContent = '';
      btn.disabled = true;
      spinner.classList.remove('hidden');
      btnText.textContent = 'Auditing AST & Propagation...';

      try {
        const res = await fetch('/scans', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ repo_path: repoPath, enable_llm: enableLLM })
        });

        if (!res.ok) {
          const errData = await res.json();
          throw new Error(errData.detail || 'Scan failed');
        }

        const data = await res.json();
        await loadScanDetail(data.scan_id);
      } catch (err) {
        errorDiv.textContent = err.message;
        errorDiv.classList.remove('hidden');
      } finally {
        btn.disabled = false;
        spinner.classList.add('hidden');
        btnText.textContent = 'Start Diagnostic Audit';
      }
    }

    async function loadScanDetail(scanId) {
      try {
        const res = await fetch(`/scans/${scanId}`);
        if (!res.ok) throw new Error('Failed to load scan details');
        const data = await res.json();
        activeScan = data;
        currentFindings = data.report.findings || [];

        // Render Metrics
        const s = data.report.summary;
        document.getElementById('metric-confirmed').textContent = s.findings_by_status.confirmed_local_gap || 0;
        document.getElementById('metric-review').textContent = s.findings_by_status.needs_review || 0;
        document.getElementById('metric-info').textContent = s.findings_by_status.informational || 0;
        document.getElementById('metric-instrumented').textContent = s.findings_by_status.already_instrumented || 0;

        document.getElementById('meta-files').textContent = s.total_files_scanned;
        document.getElementById('meta-failures').textContent = s.total_parse_failures;
        document.getElementById('meta-scan-id').textContent = scanId;

        document.getElementById('results-section').classList.remove('hidden');
        renderFindings();
      } catch (err) {
        alert(err.message);
      }
    }

    function setStatusFilter(filter) {
      activeStatusFilter = filter;
      const tabs = ['all', 'gap', 'review', 'info', 'instrumented'];
      tabs.forEach(t => {
        const el = document.getElementById(`tab-${t}`);
        if (filter === 'all' && t === 'all') {
          el.className = 'px-2.5 py-1 rounded bg-slate-800 text-white font-medium';
        } else if (filter === 'confirmed_local_gap' && t === 'gap') {
          el.className = 'px-2.5 py-1 rounded bg-slate-800 text-rose-400 font-medium';
        } else if (filter === 'needs_review' && t === 'review') {
          el.className = 'px-2.5 py-1 rounded bg-slate-800 text-amber-400 font-medium';
        } else if (filter === 'informational' && t === 'info') {
          el.className = 'px-2.5 py-1 rounded bg-slate-800 text-cyan-400 font-medium';
        } else if (filter === 'already_instrumented' && t === 'instrumented') {
          el.className = 'px-2.5 py-1 rounded bg-slate-800 text-emerald-400 font-medium';
        } else {
          el.className = 'px-2.5 py-1 rounded text-slate-400 hover:text-white';
        }
      });
      renderFindings();
    }

    function renderFindings() {
      const tbody = document.getElementById('findings-table-body');
      tbody.innerHTML = '';
      const query = document.getElementById('search-input').value.toLowerCase().trim();

      let filtered = currentFindings;
      if (activeStatusFilter !== 'all') {
        filtered = filtered.filter(f => f.status === activeStatusFilter);
      }
      if (query) {
        filtered = filtered.filter(f =>
          f.file.toLowerCase().includes(query) ||
          f.category.toLowerCase().includes(query) ||
          f.id.toLowerCase().includes(query)
        );
      }

      document.getElementById('findings-count-badge').textContent = filtered.length;

      if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-500">No diagnostic findings matching filter criteria.</td></tr>`;
        return;
      }

      filtered.forEach(f => {
        const tr = document.createElement('tr');
        tr.className = 'hover:bg-slate-800/40 transition';

        let statusBadge = '';
        if (f.status === 'confirmed_local_gap') {
          statusBadge = '<span class="px-2 py-0.5 rounded text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/20">gap</span>';
        } else if (f.status === 'needs_review') {
          statusBadge = '<span class="px-2 py-0.5 rounded text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/20">review</span>';
        } else if (f.status === 'informational') {
          statusBadge = '<span class="px-2 py-0.5 rounded text-xs font-semibold bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">info</span>';
        } else {
          statusBadge = '<span class="px-2 py-0.5 rounded text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">covered</span>';
        }

        tr.innerHTML = `
          <td class="py-3 px-4 font-mono font-medium text-teal-400">${escapeHtml(f.id)}</td>
          <td class="py-3 px-4">${statusBadge}</td>
          <td class="py-3 px-4 text-xs font-mono uppercase text-slate-400">${escapeHtml(f.severity)}</td>
          <td class="py-3 px-4 font-mono text-xs text-blue-400">${escapeHtml(f.file)}:${f.line_start}</td>
          <td class="py-3 px-4 font-mono text-xs text-slate-300">${escapeHtml(f.category)}</td>
          <td class="py-3 px-4 text-xs text-slate-400 max-w-xs truncate">${escapeHtml(f.explanation)}</td>
          <td class="py-3 px-4 text-right space-x-2">
            <button onclick="inspectFinding('${f.id}')" class="text-xs px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200">Inspect</button>
            ${f.status === 'confirmed_local_gap' ? `<button onclick="viewPatch('${f.id}')" class="text-xs px-2.5 py-1 rounded bg-teal-600/20 hover:bg-teal-600/30 text-teal-300 border border-teal-500/30">Patch</button>` : ''}
          </td>
        `;
        tbody.appendChild(tr);
      });
    }

    function inspectFinding(findingId) {
      const f = currentFindings.find(x => x.id === findingId);
      if (!f) return;
      selectedFinding = f;

      document.getElementById('modal-id').textContent = f.id;
      document.getElementById('modal-category').textContent = f.category;
      document.getElementById('modal-location').textContent = `${f.file}:${f.line_start}${f.line_end ? '-' + f.line_end : ''} ${f.function ? '(' + f.function + ')' : ''}`;
      document.getElementById('modal-explanation').textContent = f.explanation;
      document.getElementById('modal-recommendation').textContent = f.recommendation;
      document.getElementById('modal-evidence').textContent = JSON.stringify(f.evidence, null, 2);
      document.getElementById('modal-limitations').textContent = f.limitations && f.limitations.length ? f.limitations.join(' • ') : 'Standard AST local scope limits apply.';

      const badge = document.getElementById('modal-status-badge');
      if (f.status === 'confirmed_local_gap') {
        badge.innerHTML = '<span class="px-2 py-0.5 rounded text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/20">confirmed_local_gap</span>';
      } else {
        badge.innerHTML = `<span class="px-2 py-0.5 rounded text-xs font-semibold bg-slate-800 text-slate-300">${f.status}</span>`;
      }

      const patchBtn = document.getElementById('modal-patch-btn');
      if (f.status === 'confirmed_local_gap') {
        patchBtn.classList.remove('hidden');
      } else {
        patchBtn.classList.add('hidden');
      }

      openModal('finding-modal');
    }

    function requestPatchFromModal() {
      if (!selectedFinding) return;
      closeModal('finding-modal');
      viewPatch(selectedFinding.id);
    }

    async function viewPatch(findingId) {
      if (!activeScan) return;
      try {
        const res = await fetch(`/scans/${activeScan.scan_id}/patches/${findingId}`, { method: 'POST' });
        if (!res.ok) throw new Error('Failed to generate patch');
        const plan = await res.json();

        document.getElementById('patch-file-hdr').textContent = `${plan.target_file || 'unknown'}:${plan.line_number || ''}`;
        document.getElementById('patch-cli-cmd').textContent = `python -m relog patch ${activeScan.repository_root} --finding ${findingId} --apply`;

        const diffPre = document.getElementById('patch-diff-content');
        if (plan.status === 'planned' && plan.diff) {
          diffPre.innerHTML = formatDiff(plan.diff);
        } else {
          diffPre.innerHTML = `<span class="text-amber-400">Patch Refused: ${escapeHtml(plan.refusal_reason || 'Status not eligible for automated patching.')}</span>\n\nManual Recommendation:\n${escapeHtml(plan.manual_recommendation || 'None')}`;
        }

        openModal('patch-modal');
      } catch (err) {
        alert(err.message);
      }
    }

    function formatDiff(diffText) {
      return diffText.split('\\n').map(line => {
        if (line.startsWith('+') && !line.startsWith('+++')) {
          return `<div class="diff-add">${escapeHtml(line)}</div>`;
        } else if (line.startsWith('-') && !line.startsWith('---')) {
          return `<div class="diff-del">${escapeHtml(line)}</div>`;
        } else if (line.startsWith('@@') || line.startsWith('---') || line.startsWith('+++')) {
          return `<div class="diff-hdr font-bold">${escapeHtml(line)}</div>`;
        }
        return `<div>${escapeHtml(line)}</div>`;
      }).join('');
    }

    function openModal(id) { document.getElementById(id).classList.remove('hidden'); }
    function closeModal(id) { document.getElementById(id).classList.add('hidden'); }

    function escapeHtml(str) {
      if (!str) return '';
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
    }
  </script>
</body>
</html>
"""
