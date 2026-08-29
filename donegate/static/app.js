const state = { tasks: [], selected: null, history: [] };

const $ = (selector) => document.querySelector(selector);
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[char]));

async function getJson(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function setStatus(configured, model, reachable = configured) {
  const status = $('#model-status');
  const dot = status.querySelector('.status-dot');
  dot.className = `status-dot ${reachable ? 'online' : 'offline'}`;
  status.lastElementChild.textContent = !configured ? 'Ollama not configured' : reachable ? 'Ollama ready' : 'Ollama unreachable';
  $('#model-name').textContent = model || 'model required';
}

function renderTasks() {
  $('#task-count').textContent = state.tasks.length;
  $('#task-list').innerHTML = state.tasks.map((task, index) => {
    const history = state.history.find((item) => item.task_id === task.id);
    const verdict = history?.verdict || 'unreviewed';
    return `<div class="task-item ${state.selected === task.id ? 'selected' : ''}" data-task-id="${esc(task.id)}">
      <div class="task-item-top"><span class="task-number">0${index + 1}</span><span class="task-state">${esc(verdict)}</span></div>
      <div class="task-title">${esc(task.title)}</div>
      <div class="task-meta">${task.criteria_count} acceptance criteria</div>
    </div>`;
  }).join('');
  document.querySelectorAll('.task-item').forEach((item) => item.addEventListener('click', () => selectTask(item.dataset.taskId)));
}

function renderHistory() {
  const target = $('#history');
  target.innerHTML = state.history.length ? state.history.map((item) => `<div class="history-row"><span>${esc(item.task_id)}</span><span class="history-verdict ${item.verdict.toLowerCase()}">${esc(item.verdict)}</span></div>`).join('') : '<span class="muted">No runs yet</span>';
}

async function selectTask(taskId) {
  state.selected = taskId;
  renderTasks();
  const task = await getJson(`/api/task?id=${encodeURIComponent(taskId)}`);
  $('#empty-state').classList.add('hidden');
  $('#review-content').classList.remove('hidden');
  $('#task-id').textContent = task.id.toUpperCase();
  $('#task-title').textContent = task.ticket.split('.')[0];
  $('#ticket-copy').textContent = task.ticket;
  $('#criteria-count').textContent = `${task.criteria.length} ${task.criteria.length === 1 ? 'criterion' : 'criteria'}`;
  $('#criteria-list').innerHTML = task.criteria.map((criterion, index) => `<div class="criterion-row" data-criterion-id="${esc(criterion.id)}"><span class="criterion-index">${String(index + 1).padStart(2, '0')}</span><span class="criterion-text">${esc(criterion.text)}</span><span class="criterion-pill">awaiting evidence</span></div>`).join('');
  $('#catalog').innerHTML = task.evidence.length ? task.evidence.map((item) => `<div class="catalog-item"><span class="evidence-type">${esc(item.type)}</span><span>${esc(item.description || item.id)}</span></div>`).join('') : '<span class="muted">No evidence check is available for this criterion.</span>';
  $('#result-block').classList.add('hidden');
  $('#run-button').disabled = false;
}

function renderResult(result) {
  const verdict = result.verdict.toLowerCase();
  $('#result-block').classList.remove('hidden');
  $('#verdict').textContent = result.verdict;
  $('#verdict').className = `verdict ${verdict}`;
  $('#verdict-sub').textContent = verdict === 'ship' ? 'all criteria proven' : verdict === 'hold' ? 'evidence found a failure' : 'proof is incomplete';
  $('#coverage-value').textContent = `${Math.round(result.evidence_coverage * 100)}%`;
  result.criteria.forEach((criterion) => {
    const row = document.querySelector(`.criterion-row[data-criterion-id="${CSS.escape(criterion.id)}"]`);
    const pill = row?.querySelector('.criterion-pill');
    if (pill) { pill.textContent = criterion.status; pill.className = `criterion-pill ${criterion.status}`; }
  });
  $('#ledger-table').innerHTML = result.criteria.map((criterion) => `<div class="ledger-item">
    <div class="ledger-item-heading"><span class="ledger-criterion">${esc(criterion.text)}</span><span class="ledger-status ${esc(criterion.status)}">${esc(criterion.status)}</span></div>
    ${criterion.note ? `<div class="ledger-note">${esc(criterion.note)}</div>` : ''}
    ${criterion.evidence.map((item) => `<div class="evidence-line"><strong>${esc(item.id)}</strong><span class="${esc(item.status)}">${esc(item.status)}</span><span class="muted">${esc(item.detail)}</span></div>${item.stdout || item.stderr ? `<pre class="output">${esc([item.stdout, item.stderr].filter(Boolean).join('\n'))}</pre>` : ''}`).join('')}
  </div>`).join('');
  const unsupported = $('#unsupported');
  if (result.unsupported_claims.length) { unsupported.classList.remove('hidden'); unsupported.innerHTML = `<strong>UNSUPPORTED CLAIMS</strong><br>${result.unsupported_claims.map(esc).join('<br>')}`; } else { unsupported.classList.add('hidden'); }
}

async function runVerification() {
  if (!state.selected) return;
  const button = $('#run-button');
  button.disabled = true;
  button.innerHTML = '<span class="button-icon">◌</span> Verifying evidence';
  try {
    const result = await getJson('/api/verify', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({task_id: state.selected}) });
    renderResult(result);
    const queue = await getJson('/api/tasks');
    state.history = queue.history;
    renderTasks(); renderHistory();
  } catch (error) {
    showToast(error.message);
  } finally {
    button.disabled = false;
    button.innerHTML = '<span class="button-icon">▶</span> Run verification';
  }
}

function showToast(message) { const toast = $('#toast'); toast.textContent = message; toast.classList.remove('hidden'); setTimeout(() => toast.classList.add('hidden'), 5000); }

async function init() {
  try {
    const [config, queue] = await Promise.all([getJson('/api/config'), getJson('/api/tasks')]);
    setStatus(config.ollama_configured, config.model, config.ollama_reachable);
    state.tasks = queue.tasks; state.history = queue.history;
    renderTasks(); renderHistory();
    $('#run-button').addEventListener('click', runVerification);
  } catch (error) { setStatus(false, 'unavailable'); showToast(error.message); }
}

init();
