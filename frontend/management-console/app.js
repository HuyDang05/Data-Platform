const state = { sources: [], selected: null, profile: null, publication: null };
const $ = (selector) => document.querySelector(selector);
const escapeHtml = (value) => String(value).replace(/[&<>'"]/g, (char) => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[char]));

async function api(path, options = {}) {
  const { headers = {}, ...requestOptions } = options;
  const response = await fetch(path, {
    ...requestOptions,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const gates = body.failed_gates?.join(', ');
    throw new Error(gates || body.message || body.detail?.[0]?.msg || `Request failed (${response.status})`);
  }
  return body;
}

async function loadHealth() {
  const dot = $('#health-dot');
  dot.className = 'status-dot loading';
  try {
    const health = await api('/demo/api/health');
    const healthy = health.status === 'healthy';
    dot.className = `status-dot ${healthy ? 'healthy' : 'unhealthy'}`;
    $('#health-label').textContent = healthy ? 'All systems operational' : `Platform ${health.status}`;
    const checks = Object.entries(health.checks || {}).map(([name, value]) => {
      const status = typeof value === 'object' ? value.status : value;
      return `${name.replaceAll('_', ' ')}: ${status}`;
    });
    $('#health-checks').textContent = checks.join(' · ');
  } catch (error) {
    dot.className = 'status-dot unhealthy';
    $('#health-label').textContent = 'Platform unavailable';
    $('#health-checks').textContent = error.message;
  }
}

async function loadProfile() {
  state.profile = await api('/demo/api/connection-profile');
  $('#profile-endpoint').textContent = `${state.profile.host}:${state.profile.port}/${state.profile.database}`;
}

function lifecycleClass(source) {
  return source.lifecycle === 'ACTIVE' ? 'active' : 'draft';
}

function renderSources() {
  $('#source-count').textContent = `${state.sources.length} managed source${state.sources.length === 1 ? '' : 's'}`;
  $('#metric-source-count').textContent = state.sources.length;
  $('#source-list').innerHTML = state.sources.length ? state.sources.map((source) => `
    <button class="source-item ${state.selected?.source_id === source.source_id ? 'selected' : ''}" data-id="${escapeHtml(source.source_id)}">
      <div class="source-row"><strong>${escapeHtml(source.display_name)}</strong><span class="badge neutral ${lifecycleClass(source)}">${escapeHtml(source.lifecycle)}</span></div>
      <p>${escapeHtml(source.source_key)} · PostgreSQL</p>
    </button>`).join('') : '<div class="empty-list">No managed sources yet.<br/>Register Supabase to begin the operational journey.</div>';
  document.querySelectorAll('.source-item').forEach((item) => item.addEventListener('click', () => selectSource(item.dataset.id)));
}

async function loadSources({ autoDiscover = false } = {}) {
  const result = await api('/demo/api/sources');
  state.sources = result.items;
  if (state.selected) state.selected = state.sources.find((item) => item.source_id === state.selected.source_id) || null;
  if (!state.selected && state.sources.length) state.selected = state.sources[0];
  renderSources();
  renderDetail();
  if (state.selected) {
    if (autoDiscover) await discoverSource(false);
    await loadPublicationStatus();
  }
}

async function selectSource(id) {
  state.selected = state.sources.find((source) => source.source_id === id);
  state.publication = null;
  renderSources();
  renderDetail();
  await loadPublicationStatus();
}

function renderDetail() {
  $('#empty-state').classList.toggle('hidden', Boolean(state.selected));
  $('#source-detail').classList.toggle('hidden', !state.selected);
  if (!state.selected) return;
  $('#detail-name').textContent = state.selected.display_name;
  $('#detail-lifecycle').textContent = state.selected.lifecycle;
  $('#detail-endpoint').textContent = state.profile ? `${state.profile.host}:${state.profile.port}/${state.profile.database}` : 'Configured PostgreSQL';
  $('#operation-message').classList.add('hidden');
  $('#schema-tree').innerHTML = '<div class="empty-list">Discover metadata to browse the technical model.</div>';
  $('#model-summary').textContent = 'Metadata-only inspection · no business rows';
  $('#metric-column-count').textContent = '—';
  $('#receipt-panel').classList.add('hidden');
}

function showOperation(message, error = false) {
  const element = $('#operation-message');
  element.textContent = message;
  element.className = `operation-message${error ? ' error' : ''}`;
}

function setStep(selector, complete) {
  const element = $(selector);
  element.classList.toggle('complete', complete);
  element.classList.toggle('active', !complete);
  element.querySelector('.step-icon').textContent = complete ? '✓' : element.id.replace('step-', '') === 'validate' ? '2' : element.id.replace('step-', '') === 'discover' ? '3' : '4';
}

async function loadPublicationStatus() {
  if (!state.selected) return;
  try {
    state.publication = await api(`/demo/api/sources/${state.selected.source_id}/publication`);
    const published = state.publication.published_config_version != null;
    const validationReady = state.publication.validation_status === 'SUCCEEDED';
    const discoveryReady = state.publication.discovery_status === 'SUCCEEDED';
    setStep('#step-validate', validationReady || published);
    setStep('#step-discover', discoveryReady || published);
    setStep('#step-publish', published);
    $('#gate-validation').classList.toggle('complete', validationReady || published);
    $('#gate-validation > span').textContent = validationReady || published ? '✓' : '○';
    $('#gate-discovery').classList.toggle('complete', discoveryReady || published);
    $('#gate-discovery > span').textContent = discoveryReady || published ? '✓' : '○';
    $('#publication-classification').textContent = state.publication.classification;
    $('#publish-source').disabled = !state.publication.can_publish;
    $('#publication-state').textContent = published ? 'Published' : state.publication.can_publish ? 'Ready' : 'Pending';
    $('#publication-state').className = `status-chip ${published ? 'published' : 'pending'}`;
    $('#workflow-summary').textContent = published ? 'Operational' : state.publication.can_publish ? 'Ready to publish' : 'In progress';
    $('#metric-publish-state').textContent = published ? `Version ${state.publication.published_config_version} active` : state.publication.can_publish ? 'Ready to publish' : 'Not published';
    $('#metric-publish-meta').textContent = published ? 'Configuration activated in M01' : 'Publish gates enforced by backend';
    $('#publish-gates').textContent = published ? 'This configuration is active and persisted.' : state.publication.can_publish ? 'All publication gates passed. The source is ready.' : `Blocked: ${state.publication.failed_gates.join(' · ')}`;
  } catch (error) { showOperation(error.message, true); }
}

async function validateSource() {
  if (!state.selected) return;
  const button = $('#validate-source');
  button.disabled = true; button.textContent = 'Testing…';
  try {
    const result = await api(`/demo/api/sources/${state.selected.source_id}/validate`, { method:'POST' });
    showOperation(`Connection ${result.status.toLowerCase()} · database ${result.database}`);
    await loadPublicationStatus();
  } catch (error) { showOperation(error.message, true); }
  finally { button.disabled = false; button.textContent = 'Test connection'; }
}

async function discoverSource(showProgress = true) {
  if (!state.selected) return;
  const button = $('#discover-source');
  button.disabled = true; button.textContent = 'Discovering…';
  if (showProgress) showOperation('Reading bounded PostgreSQL technical metadata…');
  try {
    const result = await api(`/demo/api/sources/${state.selected.source_id}/discover`, { method:'POST' });
    $('#model-summary').textContent = `${result.schemas.length} schemas · ${result.column_count} columns${result.truncated ? ' · first 1,000 shown' : ''}`;
    $('#metric-column-count').textContent = result.column_count;
    $('#schema-tree').innerHTML = result.schemas.length ? result.schemas.map((schema) => `
      <details class="schema" open><summary>▱ ${escapeHtml(schema.name)} <span class="badge neutral">${schema.tables.length} tables</span></summary>
        ${schema.tables.map((table) => `<div class="table"><div class="table-name">▦ ${escapeHtml(table.name)}</div>
          ${table.columns.map((column) => `<div class="column"><span>${column.ordinal_position}</span><strong>${escapeHtml(column.name)}</strong><span class="type">${escapeHtml(column.data_type)}</span><span class="nullable">${column.nullable ? 'nullable' : 'required'}</span></div>`).join('')}
        </div>`).join('')}
      </details>`).join('') : '<div class="empty-list">No columns found in the configured schemas.</div>';
    if (showProgress) showOperation('Discovery completed · only technical metadata was read.');
    await loadPublicationStatus();
  } catch (error) { showOperation(error.message, true); }
  finally { button.disabled = false; button.textContent = 'Discover metadata'; }
}

async function publishSource() {
  if (!state.selected || !state.publication?.can_publish) return;
  const button = $('#publish-source');
  button.disabled = true; button.textContent = 'Publishing…';
  try {
    const result = await api(`/demo/api/sources/${state.selected.source_id}/publish`, { method:'POST', headers:{'Idempotency-Key': crypto.randomUUID()} });
    await loadSources();
    state.selected = state.sources.find((source) => source.source_id === result.source_id) || state.selected;
    renderSources(); renderDetail(); await loadPublicationStatus();
    $('#receipt-id').textContent = result.receipt_id;
    $('#receipt-panel').classList.remove('hidden');
    showOperation(`Configuration v${result.published_config_version} published and activated.`);
  } catch (error) { showOperation(error.message, true); button.disabled = false; }
  finally { button.textContent = 'Publish'; }
}

async function createSource(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  const payload = { source_key: form.get('source_key').trim(), display_name: form.get('display_name').trim(), include_schemas: form.get('include_schemas').split(',').map((item) => item.trim()).filter(Boolean) };
  $('#form-error').classList.add('hidden');
  try {
    const created = await api('/demo/api/sources', { method:'POST', headers:{'Idempotency-Key': crypto.randomUUID()}, body:JSON.stringify(payload) });
    $('#create-dialog').close(); await loadSources(); await selectSource(created.source_id);
  } catch (error) { $('#form-error').textContent = error.message; $('#form-error').classList.remove('hidden'); }
}

$('#open-create').addEventListener('click', () => $('#create-dialog').showModal());
$('#close-create').addEventListener('click', () => $('#create-dialog').close());
$('#cancel-create').addEventListener('click', () => $('#create-dialog').close());
$('#create-form').addEventListener('submit', createSource);
$('#refresh-health').addEventListener('click', loadHealth);
$('#refresh-sources').addEventListener('click', () => loadSources({ autoDiscover:true }));
$('#validate-source').addEventListener('click', validateSource);
$('#discover-source').addEventListener('click', () => discoverSource(true));
$('#publish-source').addEventListener('click', publishSource);

Promise.all([loadHealth(), loadProfile()]).then(() => loadSources({ autoDiscover:true })).catch((error) => showOperation(error.message, true));
