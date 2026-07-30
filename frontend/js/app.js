/**
 * ScholarBrief — App Dashboard
 * Handles: session management, file upload, WebSocket, agent stream,
 * result rendering (extractions, insights, reviews, report).
 */

const API = 'http://localhost:8000';
const WS_BASE = 'ws://localhost:8000';

// ─── State ────────────────────────────────────────────────────────────────────
const state = {
  sessionId: null,
  ws: null,
  papers: [],          // { id, filename, size, status }
  files: [],           // File objects pending upload
  extractions: {},     // paperId → extraction JSON
  streamStart: null,   // Date for elapsed timestamps
  analysisRunning: false,
  analysisDone: false,
};

// ─── DOM refs ─────────────────────────────────────────────────────────────────
const $ = id => document.getElementById(id);

// ─── Init ─────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
  await initSession();
  setupUploadZone();
  setupTabs();
  setupButtons();
});

// ─── Session ──────────────────────────────────────────────────────────────────
async function initSession() {
  // Check localStorage for existing session
  const saved = localStorage.getItem('sb_session_id');
  if (saved) {
    state.sessionId = saved;
  } else {
    await createSession();
  }
  $('session-display').textContent = `session: ${state.sessionId.slice(0, 8)}...`;
  connectWebSocket();
}

async function createSession() {
  try {
    const res = await fetch(`${API}/api/sessions`, { method: 'POST' });
    const data = await res.json();
    state.sessionId = data.session_id;
    localStorage.setItem('sb_session_id', state.sessionId);
  } catch (e) {
    showToast('Cannot reach backend — is the server running on port 8000?', 'error');
  }
}

$('new-session-btn').addEventListener('click', async () => {
  localStorage.removeItem('sb_session_id');
  state.papers = [];
  state.files = [];
  state.extractions = {};
  state.analysisRunning = false;
  state.analysisDone = false;
  
  // Clear DOM elements
  $('papers-list').innerHTML = '';
  $('agent-stream').innerHTML = '<div class="stream-empty mono text-xs text-muted">Waiting for agents...</div>';
  $('extractions-list').innerHTML = '';
  $('extraction-placeholder').hidden = false;
  $('graph-container').innerHTML = '';
  $('graph-container').hidden = true;
  $('graph-placeholder').hidden = false;
  $('insights-content').innerHTML = '';
  $('insights-content').hidden = true;
  $('insights-placeholder').hidden = false;
  $('reviews-list').innerHTML = '';
  $('reviews-list').hidden = true;
  $('review-placeholder').hidden = false;
  $('report-content').hidden = true;
  $('report-placeholder').hidden = false;
  $('badge-graph').hidden = true;
  
  switchTab('extraction');

  if (state.ws) state.ws.close();
  showUploadScreen();
  await createSession();
  $('session-display').textContent = `session: ${state.sessionId.slice(0, 8)}...`;
  connectWebSocket();
});

// ─── WebSocket ────────────────────────────────────────────────────────────────
function connectWebSocket() {
  if (!state.sessionId) return;
  setWsStatus('connecting');

  const ws = new WebSocket(`${WS_BASE}/ws/${state.sessionId}`);
  state.ws = ws;

  ws.onopen = () => setWsStatus('connected');
  ws.onclose = () => {
    setWsStatus('error');
    // Reconnect after 3s if analysis is running
    if (state.analysisRunning) {
      setTimeout(connectWebSocket, 3000);
    }
  };
  ws.onerror = () => setWsStatus('error');
  ws.onmessage = e => {
    try {
      const event = JSON.parse(e.data);
      handleAgentEvent(event);
    } catch (_) {}
  };
}

function setWsStatus(status) {
  const dot = $('ws-dot');
  const label = $('ws-label');
  dot.className = `ws-dot ws-dot--${status}`;
  label.textContent = status;
  label.style.color = status === 'connected' ? 'var(--green)'
    : status === 'error' ? 'var(--red)'
    : 'var(--amber)';
}

// ─── WebSocket event handler ──────────────────────────────────────────────────
function handleAgentEvent(event) {
  const { type, agent, data } = event;
  if (type === 'ping') return;

  // Add to stream
  if (type !== 'pipeline_start') {
    addStreamLine(type, agent, data?.message || '');
  }

  switch (type) {
    case 'pipeline_start':
      state.streamStart = Date.now();
      addStreamLine('pipeline', 'orchestrator', data?.message || 'Pipeline starting...');
      break;

    case 'agent_done':
      updatePaperStatuses();
      // When document agent done, render extractions
      if (agent === 'document' && data?.result?.extractions) {
        state.extractions = data.result.extractions;
        renderExtractions();
      }
      break;

    case 'agent_thought':
      // If extraction data is in a thought event (per-paper update)
      if (agent === 'document' && data?.extra?.extraction) {
        const ex = data.extra.extraction;
        state.extractions[ex.id] = ex;
        renderExtractions();
      }
      break;

    case 'error':
      addStreamLine('error', agent, data?.message || 'Unknown error');
      break;

    case 'pipeline_done':
      state.analysisRunning = false;
      state.analysisDone = true;
      // Fetch full state for insights / review / report
      fetchAndRenderFullState();
      break;

    case 'debate_start':
      addDebateMessage(agent);
      break;

    case 'debate_chunk':
      appendDebateChunk(agent, data?.text || '');
      break;

    case 'debate_end':
      finishDebateMessage(agent);
      break;
  }
}

function addStreamLine(type, agent, message) {
  const stream = $('agent-stream');
  // Remove placeholder
  const placeholder = stream.querySelector('.stream-empty');
  if (placeholder) placeholder.remove();

  const elapsed = state.streamStart
    ? ((Date.now() - state.streamStart) / 1000).toFixed(1) + 's'
    : '0.0s';

  const line = document.createElement('div');
  line.className = `stream-line stream-line--${type}`;
  line.innerHTML = `
    <span class="sl-time">[${elapsed}]</span>
    <span class="sl-agent">${agent}</span>
    <span class="sl-msg${type === 'error' ? ' sl-msg--error' : ''}">${escHtml(message)}</span>
  `;
  stream.appendChild(line);
  stream.scrollTop = stream.scrollHeight;
}

// ─── Upload zone ──────────────────────────────────────────────────────────────
function setupUploadZone() {
  const zone = $('drop-zone');
  const input = $('file-input');

  zone.addEventListener('click', () => input.click());
  zone.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') input.click(); });

  zone.addEventListener('dragover', e => {
    e.preventDefault();
    zone.classList.add('drag-over');
  });
  zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone.addEventListener('drop', e => {
    e.preventDefault();
    zone.classList.remove('drag-over');
    handleFiles([...e.dataTransfer.files].filter(f => f.type === 'application/pdf'));
  });

  input.addEventListener('change', () => {
    handleFiles([...input.files]);
    input.value = '';
  });
}

function handleFiles(files) {
  if (!files.length) return;
  files.forEach(f => {
    if (!state.files.find(x => x.name === f.name)) {
      state.files.push(f);
    }
  });
  renderUploadQueue();
}

function renderUploadQueue() {
  const queue = $('upload-queue');
  const actions = $('upload-actions');
  const count = $('paper-count-label');

  if (!state.files.length) {
    queue.hidden = true;
    actions.hidden = true;
    return;
  }

  queue.hidden = false;
  actions.hidden = false;
  count.textContent = `${state.files.length} paper${state.files.length > 1 ? 's' : ''} ready`;

  queue.innerHTML = state.files.map((f, i) => `
    <div class="queue-item" id="qi-${i}">
      <svg class="queue-icon" width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <rect x="2" y="1" width="8" height="13" rx="1" stroke="currentColor" stroke-width="1.3"/>
        <path d="M7 1v4h3" stroke="currentColor" stroke-width="1.3"/>
      </svg>
      <span class="queue-name">${escHtml(f.name)}</span>
      <span class="queue-size">${formatBytes(f.size)}</span>
      <button class="queue-remove" aria-label="Remove ${f.name}" onclick="removeFile(${i})">×</button>
    </div>
  `).join('');
}

window.removeFile = (i) => {
  state.files.splice(i, 1);
  renderUploadQueue();
};

// ─── arXiv input ──────────────────────────────────────────────────────────────
$('arxiv-btn').addEventListener('click', async () => {
  const url = $('arxiv-input').value.trim();
  if (!url) return;

  $('arxiv-btn').textContent = 'Fetching...';
  $('arxiv-btn').disabled = true;

  try {
    const res = await fetch(`${API}/api/sessions/${state.sessionId}/arxiv`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: state.sessionId, arxiv_url: url }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Failed');

    state.papers.push({ id: data.paper_id, filename: data.filename, status: 'uploaded', source: 'arxiv' });
    $('arxiv-input').value = '';
    showToast(`✓ ${data.filename} added from arXiv`, 'success');
    renderUploadQueue();
    $('upload-actions').hidden = false;
    $('paper-count-label').textContent = `${state.papers.length} paper${state.papers.length > 1 ? 's' : ''} ready`;
  } catch (e) {
    showToast(`arXiv fetch failed: ${e.message}`, 'error');
  } finally {
    $('arxiv-btn').textContent = 'Fetch PDF';
    $('arxiv-btn').disabled = false;
  }
});

// ─── Analyze ──────────────────────────────────────────────────────────────────
$('analyze-btn').addEventListener('click', async () => {
  if (!state.files.length && !state.papers.length) return;

  $('analyze-btn').textContent = 'Uploading...';
  $('analyze-btn').disabled = true;

  // Upload all pending local files
  for (const file of state.files) {
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch(`${API}/api/sessions/${state.sessionId}/upload`, {
        method: 'POST',
        body: fd,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);
      state.papers.push({ id: data.paper_id, filename: data.filename, status: 'uploaded' });
    } catch (e) {
      showToast(`Upload failed: ${file.name} — ${e.message}`, 'error');
    }
  }
  state.files = [];

  // Switch to analysis view
  showAnalysisScreen();
  renderPapersList();

  // Start pipeline
  state.analysisRunning = true;
  state.streamStart = Date.now();
  try {
    await fetch(`${API}/api/sessions/${state.sessionId}/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: state.sessionId, query: 'Analyze all papers' }),
    });
  } catch (e) {
    showToast('Failed to start analysis: ' + e.message, 'error');
    state.analysisRunning = false;
  }
});

// ─── Fetch full state after pipeline done ─────────────────────────────────────
async function fetchAndRenderFullState() {
  try {
    const res = await fetch(`${API}/api/sessions/${state.sessionId}/state`);
    const data = await res.json();

    if (data.extractions) {
      state.extractions = data.extractions;
      renderExtractions();
    }
    if (data.knowledge_graph && window.renderGraph) {
      state.knowledge_graph = data.knowledge_graph;
      window.renderGraph(data.knowledge_graph);
      $('badge-graph').textContent = data.knowledge_graph.nodes.length;
      $('badge-graph').hidden = false;
    }
    if (data.insights) renderInsights(data.insights);
    if (data.flashcards?.length) renderFlashcards(data.flashcards);
    if (data.reviews?.length) renderReviews(data.reviews);
    if (data.report?.executive_summary) renderReport(data.report);
  } catch (_) {}
}

// ─── Screen switching ─────────────────────────────────────────────────────────
function showUploadScreen() {
  $('upload-screen').hidden = false;
  $('analysis-layout').hidden = true;
}

function showAnalysisScreen() {
  $('upload-screen').hidden = true;
  $('analysis-layout').hidden = false;
}

// ─── Render: Papers list ──────────────────────────────────────────────────────
function renderPapersList() {
  const list = $('papers-list');
  list.innerHTML = state.papers.map(p => `
    <div class="paper-item" id="paper-${p.id}">
      <svg class="paper-item-icon paper-item-icon--ready" width="14" height="14" viewBox="0 0 14 14" fill="none">
        <rect x="1" y="1" width="8" height="12" rx="1" stroke="currentColor" stroke-width="1.2"/>
        <path d="M3 4h4M3 6h4M3 8h2" stroke="currentColor" stroke-width="1" stroke-linecap="round"/>
      </svg>
      <span class="paper-item-name" title="${escHtml(p.filename)}">${escHtml(p.filename)}</span>
      <span class="paper-status-badge status-${p.status}">${p.status}</span>
    </div>
  `).join('');
}

function updatePaperStatuses() {
  // Update visually from state
  state.papers.forEach(p => {
    const el = $(`paper-${p.id}`);
    if (!el) return;
    const badge = el.querySelector('.paper-status-badge');
    if (badge) {
      badge.className = `paper-status-badge status-${p.status}`;
      badge.textContent = p.status;
    }
  });
}

// ─── Render: Extractions ──────────────────────────────────────────────────────
function renderExtractions() {
  const list = $('extractions-list');
  const placeholder = $('extraction-placeholder');

  const entries = Object.values(state.extractions);
  if (!entries.length) return;

  placeholder.hidden = true;
  list.innerHTML = '';

  entries.forEach(ex => {
    const card = document.createElement('div');
    card.className = 'extraction-card';
    card.id = `ec-${ex.id}`;

    const claimsHtml = (ex.claims || []).slice(0, 5).map(c => `
      <div class="claim-item">
        <div class="claim-text">${escHtml(c.claim || c)}</div>
        ${c.section ? `<div class="claim-meta"><span>${escHtml(c.section)}</span></div>` : ''}
      </div>
    `).join('');

    const metricsHtml = (ex.metrics || []).length ? `
      <table class="metrics-table">
        <thead><tr><th>Metric</th><th>Value</th><th>Dataset</th></tr></thead>
        <tbody>
          ${(ex.metrics || []).map(m => `
            <tr>
              <td>${escHtml(m.name || m)}</td>
              <td class="metric-value">${escHtml(m.value || '—')}</td>
              <td>${escHtml(m.dataset || '—')}</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    ` : '<span class="mono text-xs text-muted">None reported</span>';

    const tagsHtml = arr => (arr || []).map(t =>
      `<span class="ec-tag">${escHtml(t)}</span>`
    ).join('');

    card.innerHTML = `
      <div class="ec-header">
        <div class="ec-meta">
          ${ex.year ? `<span class="ec-year">${escHtml(ex.year)}</span>` : ''}
          ${ex.venue ? `<span class="ec-venue">· ${escHtml(ex.venue)}</span>` : ''}
          <span class="label label-green" style="font-size:10px;">extracted</span>
        </div>
        <h2 class="ec-title">${escHtml(ex.title || ex.filename || 'Untitled')}</h2>
        ${ex.authors?.length ? `<div class="ec-authors">${escHtml(ex.authors.slice(0,4).join(', '))}${ex.authors.length > 4 ? ' et al.' : ''}</div>` : ''}
        ${ex.abstract ? `
          <button class="ec-abstract-toggle" onclick="toggleAbstract('${ex.id}')">▶ Show abstract</button>
          <div class="ec-abstract" id="abs-${ex.id}">${escHtml(ex.abstract)}</div>
        ` : ''}
      </div>
      <div class="ec-body">
        <div class="ec-section">
          <div class="ec-section-label">Datasets</div>
          <div class="ec-tags">${tagsHtml(ex.datasets) || '<span class="mono text-xs text-muted">—</span>'}</div>
        </div>
        <div class="ec-section">
          <div class="ec-section-label">Models / Methods</div>
          <div class="ec-tags">${tagsHtml(ex.models) || '<span class="mono text-xs text-muted">—</span>'}</div>
        </div>
        <div class="ec-section">
          <div class="ec-section-label">Tasks</div>
          <div class="ec-tags">${tagsHtml(ex.tasks) || '<span class="mono text-xs text-muted">—</span>'}</div>
        </div>
        <div class="ec-section">
          <div class="ec-section-label">Keywords</div>
          <div class="ec-tags">${tagsHtml(ex.keywords) || '<span class="mono text-xs text-muted">—</span>'}</div>
        </div>
        <div class="ec-section ec-section-full">
          <div class="ec-section-label">Key Claims (${(ex.claims||[]).length})</div>
          <div class="claims-list">${claimsHtml || '<span class="mono text-xs text-muted">None extracted</span>'}</div>
        </div>
        <div class="ec-section ec-section-full">
          <div class="ec-section-label">Performance Metrics</div>
          ${metricsHtml}
        </div>
        ${(ex.limitations||[]).length ? `
        <div class="ec-section ec-section-full">
          <div class="ec-section-label">Limitations</div>
          <div class="claims-list">${(ex.limitations||[]).map(l =>
            `<div class="claim-item"><div class="claim-text">${escHtml(l)}</div></div>`
          ).join('')}</div>
        </div>` : ''}
        ${(ex.future_work||[]).length ? `
        <div class="ec-section ec-section-full">
          <div class="ec-section-label">Future Work</div>
          <div class="ec-tags">${(ex.future_work||[]).map(fw =>
            `<span class="ec-tag">${escHtml(fw)}</span>`
          ).join('')}</div>
        </div>` : ''}
      </div>
    `;

    list.appendChild(card);
  });
}

window.toggleAbstract = (id) => {
  const abs = document.getElementById(`abs-${id}`);
  const btn = abs?.previousElementSibling;
  if (!abs) return;
  const isOpen = abs.classList.toggle('open');
  if (btn) btn.textContent = isOpen ? '▼ Hide abstract' : '▶ Show abstract';
};

// ─── Render: Insights ─────────────────────────────────────────────────────────
function renderInsights(insights) {
  const placeholder = $('insights-placeholder');
  const content = $('insights-content');
  if (!insights) return;

  placeholder.hidden = true;
  content.hidden = false;
  content.style.display = 'flex';
  content.innerHTML = '';

  const sections = [
    { key: 'trends', label: 'Research Trends', icon: '📈' },
    { key: 'gaps', label: 'Research Gaps', icon: '⚠' },
    { key: 'contradictions', label: 'Contradictions', icon: '⚡' },
    { key: 'future_directions', label: 'Future Directions', icon: '🔭' },
  ];

  sections.forEach(({ key, label, icon }) => {
    const items = insights[key] || [];
    if (!items.length) return;
    const block = document.createElement('div');
    block.className = 'insight-block';
    block.innerHTML = `
      <div class="insight-block-header">
        <span class="insight-icon">${icon}</span>
        <span class="insight-block-title">${label}</span>
        <span class="label label-amber mono text-xs">${items.length}</span>
      </div>
      <div class="insight-items">
        ${items.map(item => `<div class="insight-item">${escHtml(typeof item === 'string' ? item : JSON.stringify(item))}</div>`).join('')}
      </div>
    `;
    content.appendChild(block);
  });
}

// ─── Render: Reviews ──────────────────────────────────────────────────────────
function renderReviews(reviews) {
  if (!reviews?.length) return;
  $('review-placeholder').hidden = true;
  const list = $('reviews-list');
  list.hidden = false;
  list.style.display = 'flex';
  list.style.flexDirection = 'column';
  list.style.gap = 'var(--sp-4)';

  reviews.forEach(review => {
    const verdictClass = (review.recommendation || '').toLowerCase().includes('accept')
      ? review.recommendation.toLowerCase().includes('weak') ? 'verdict-weak-accept' : 'verdict-accept'
      : 'verdict-reject';

    const card = document.createElement('div');
    card.className = 'review-card';
    card.innerHTML = `
      <div class="review-header">
        <div class="review-title">${escHtml(review.paper_title || 'Paper Review')}</div>
        <span class="review-verdict ${verdictClass}">${escHtml(review.recommendation || '—')}</span>
      </div>
      <div class="review-body">
        ${review.strengths?.length ? `
          <div>
            <div class="review-section-label">Strengths</div>
            <div class="review-points">${review.strengths.map(s => `<div class="review-point">${escHtml(s)}</div>`).join('')}</div>
          </div>` : ''}
        ${review.weaknesses?.length ? `
          <div>
            <div class="review-section-label">Weaknesses</div>
            <div class="review-points">${review.weaknesses.map(w => `
              <div class="review-point">
                ${escHtml(w)}
                <button class="btn btn-ghost btn-sm" style="margin-left:8px; padding:2px 6px; font-size:10px; height:auto; color:var(--amber);" onclick="startDebate('${escHtml(w).replace(/'/g, "\\'")}')">Debate This</button>
              </div>`).join('')}</div>
          </div>` : ''}
        ${review.questions?.length ? `
          <div>
            <div class="review-section-label">Questions for Authors</div>
            <div class="review-points">${review.questions.map(q => `
              <div class="review-point">
                ${escHtml(q)}
                <button class="btn btn-ghost btn-sm" style="margin-left:8px; padding:2px 6px; font-size:10px; height:auto; color:var(--amber);" onclick="startDebate('${escHtml(q).replace(/'/g, "\\'")}')">Debate This</button>
              </div>`).join('')}</div>
          </div>` : ''}
      </div>
    `;
    list.appendChild(card);
  });
}

// ─── Render: Flashcards ───────────────────────────────────────────────────────
let currentFlashcardIndex = 0;
let currentFlashcards = [];

function renderFlashcards(flashcards) {
  $('flashcards-placeholder').hidden = true;
  $('flashcards-container').hidden = false;
  
  currentFlashcards = flashcards;
  currentFlashcardIndex = 0;
  updateFlashcardUI();
  
  $('badge-flashcards').textContent = flashcards.length;
  $('badge-flashcards').hidden = false;
}

function updateFlashcardUI() {
  if (!currentFlashcards.length) return;
  
  const deck = $('flashcard-deck');
  const card = currentFlashcards[currentFlashcardIndex];
  
  deck.innerHTML = `
    <div class="flashcard" onclick="this.classList.toggle('flipped')">
      <div class="flashcard-face flashcard-front">
        <div>${escHtml(card.front)}</div>
        <div class="mono text-xs text-muted" style="position: absolute; bottom: 20px;">Click to flip</div>
      </div>
      <div class="flashcard-face flashcard-back">
        <div>${escHtml(card.back)}</div>
      </div>
    </div>
  `;
  
  $('fc-counter').textContent = `${currentFlashcardIndex + 1} / ${currentFlashcards.length}`;
}

$('fc-prev')?.addEventListener('click', () => {
  if (currentFlashcardIndex > 0) {
    currentFlashcardIndex--;
    updateFlashcardUI();
  }
});

$('fc-next')?.addEventListener('click', () => {
  if (currentFlashcardIndex < currentFlashcards.length - 1) {
    currentFlashcardIndex++;
    updateFlashcardUI();
  }
});

// ─── Render: War Room Debate ──────────────────────────────────────────────────
let activeDebateBubble = null;

window.startDebate = async function(topic) {
  // Switch to war room tab
  switchTab('war-room');
  $('war-room-placeholder').hidden = true;
  $('war-room-container').hidden = false;
  $('debate-topic').textContent = topic;
  $('chat-container').innerHTML = '';
  
  try {
    await fetch(`${API}/api/sessions/${state.sessionId}/debate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: state.sessionId, topic: topic }),
    });
  } catch (e) {
    showToast('Failed to start debate: ' + e.message, 'error');
  }
};

function addDebateMessage(agent) {
  const container = $('chat-container');
  const msgDiv = document.createElement('div');
  msgDiv.className = `chat-msg chat-msg-${agent}`;
  
  msgDiv.innerHTML = `
    <div class="chat-agent-name">${agent === 'reviewer' ? 'Reviewer 2' : 'Document Agent'}</div>
    <div class="chat-bubble">
      <span class="chat-text"></span>
      <span class="typing-indicator"></span>
    </div>
  `;
  
  container.appendChild(msgDiv);
  container.scrollTop = container.scrollHeight;
  activeDebateBubble = msgDiv.querySelector('.chat-text');
}

function appendDebateChunk(agent, text) {
  if (activeDebateBubble) {
    activeDebateBubble.textContent += text;
    const container = $('chat-container');
    container.scrollTop = container.scrollHeight;
  }
}

function finishDebateMessage(agent) {
  if (activeDebateBubble) {
    const indicator = activeDebateBubble.nextElementSibling;
    if (indicator && indicator.classList.contains('typing-indicator')) {
      indicator.remove();
    }
    activeDebateBubble = null;
  }
}

// ─── Render: Report ───────────────────────────────────────────────────────────
function renderReport(report) {
  $('report-placeholder').hidden = true;
  $('report-content').hidden = false;
  $('report-content').style.display = 'flex';

  const body = report.executive_summary || report.content || JSON.stringify(report, null, 2);
  $('report-body').textContent = body;

  $('copy-report-btn').onclick = () => {
    navigator.clipboard.writeText(body);
    showToast('Copied to clipboard', 'success');
  };

  $('download-report-btn').onclick = () => {
    const blob = new Blob([body], { type: 'text/markdown' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `scholarbrief-report-${state.sessionId.slice(0, 8)}.md`;
    a.click();
  };
}

// ─── Tabs ─────────────────────────────────────────────────────────────────────
function setupTabs() {
  document.querySelectorAll('.results-tab').forEach(tab => {
    tab.addEventListener('click', () => switchTab(tab.dataset.tab));
  });
}

function switchTab(tabId) {
  document.querySelectorAll('.results-tab').forEach(t => {
    const active = t.dataset.tab === tabId;
    t.classList.toggle('results-tab--active', active);
    t.setAttribute('aria-selected', active);
  });
  document.querySelectorAll('.tab-content').forEach(c => {
    const active = c.id === `content-${tabId}`;
    c.classList.toggle('tab-content--active', active);
    c.style.display = active ? 'flex' : 'none';
  });
  // Fix: only active tab gets flex
  const activeContent = document.getElementById(`content-${tabId}`);
  if (activeContent) activeContent.style.display = 'flex';

  if (tabId === 'graph' && state.knowledge_graph && window.renderGraph) {
    window.renderGraph(state.knowledge_graph);
  }
}

// ─── Buttons ──────────────────────────────────────────────────────────────────
function setupButtons() {
  $('add-more-btn').addEventListener('click', () => {
    showUploadScreen();
  });
}

// ─── Utilities ────────────────────────────────────────────────────────────────
function escHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function formatBytes(bytes) {
  if (bytes < 1024) return bytes + 'B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + 'KB';
  return (bytes / 1024 / 1024).toFixed(1) + 'MB';
}

let toastTimer;
function showToast(message, type = 'info') {
  const existing = document.querySelector('.toast');
  if (existing) existing.remove();
  clearTimeout(toastTimer);

  const toast = document.createElement('div');
  toast.className = `toast toast--${type}`;
  toast.textContent = message;
  document.body.appendChild(toast);

  toastTimer = setTimeout(() => toast.remove(), 4000);
}

// Initialize tab display
document.querySelectorAll('.tab-content').forEach(c => {
  c.style.display = c.classList.contains('tab-content--active') ? 'flex' : 'none';
});

// ─── Chat / RAG ───────────────────────────────────────────────────────────────
let chatHistory = [];
let currentGraphNodeId = null;

const chatFab = $('chat-fab');
const chatDrawer = $('chat-drawer');
const chatCloseBtn = $('chat-close-btn');
const chatInput = $('rag-input');
const chatSendBtn = $('rag-send-btn');
const chatBody = $('rag-chat-body');

chatFab?.addEventListener('click', () => {
  chatDrawer.classList.add('open');
  chatInput.focus();
});

chatCloseBtn?.addEventListener('click', () => {
  chatDrawer.classList.remove('open');
});

// Global hook for graph.js to trigger Graph-driven context
window.openGraphChat = function(nodeId, nodeLabel) {
  currentGraphNodeId = nodeId;
  chatDrawer.classList.add('open');
  chatInput.value = `Tell me about ${nodeLabel}`;
  chatInput.focus();
};

async function sendChatMessage() {
  const text = chatInput.value.trim();
  if (!text) return;
  
  // Append user message
  chatHistory.push({ role: 'user', content: text });
  appendChatMsg('user', text);
  chatInput.value = '';
  
  // Create empty bot bubble for streaming
  const botBubble = appendChatMsg('bot', '');
  
  try {
    const res = await fetch(`${API}/api/sessions/${state.sessionId}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query: text,
        node_id: currentGraphNodeId,
        history: chatHistory.slice(0, -1) // Exclude the query we just added
      }),
    });
    
    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let fullResponse = '';
    
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      
      const chunk = decoder.decode(value, { stream: true });
      const lines = chunk.split('\n');
      
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.substring(6));
            if (data.text) {
              fullResponse += data.text;
              botBubble.textContent = fullResponse;
              chatBody.scrollTop = chatBody.scrollHeight;
            } else if (data.error) {
              botBubble.textContent = 'Error: ' + data.error;
            }
          } catch(e) {}
        }
      }
    }
    
    chatHistory.push({ role: 'model', content: fullResponse });
    currentGraphNodeId = null; // reset context after first question
    
  } catch (e) {
    botBubble.textContent = 'Failed to fetch response.';
  }
}

function appendChatMsg(role, text) {
  const msg = document.createElement('div');
  msg.className = `rag-msg rag-${role}`;
  msg.innerHTML = `<div class="rag-bubble">${escHtml(text)}</div>`;
  chatBody.appendChild(msg);
  chatBody.scrollTop = chatBody.scrollHeight;
  return msg.querySelector('.rag-bubble');
}

chatSendBtn?.addEventListener('click', sendChatMessage);
chatInput?.addEventListener('keypress', (e) => {
  if (e.key === 'Enter') sendChatMessage();
});
