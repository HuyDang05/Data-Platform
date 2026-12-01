import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {useRef, useState, type ChangeEvent, type DragEvent, type KeyboardEvent, type ReactNode} from 'react';
import {Link, useNavigate, useSearchParams} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {ConnectorLogo} from '../../../shared/ui/connectors/ConnectorLogo';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {canCreate, connectorQueries, displayName, isUsable, STATUS_LABELS, type Connector} from '../../../shared/connectors/connectors.model';
import {runAcceptedSchema, sourceListQuery} from '../list/list.model';
import {
  buildRequest, createdSourceSchema, EMPTY_FORM, errorFor, ID_TYPES, LAST_FORM_STEP, MIME_CHOICES, maskEmail, parseServiceAccount,
  STEP_NAMES, STEP_SUBS, summarize, validateStep, type ConnectorKey, type CreatedSource, type SummaryGroup, type WizardForm,
} from './wizard.model';
import './wizard.css';

const CONNECTOR_COPY: Record<ConnectorKey, string> = {
  mongodb: 'Connects to an Atlas cluster via SRV in read-only mode; discovers databases, collections and _id types.',
  'google-drive': 'Reads shared folders and files using a Service Account; only files within the selected scope.',
};
const KIND_COPY: Record<ConnectorKey, string> = {mongodb: 'NoSQL records', 'google-drive': 'Unstructured files'};
const DESCRIPTIONS = (drive: boolean) => [
  'Choose a connector that supports source creation. The others are listed for reference only.',
  'Identify the logical source and its owners.',
  drive ? 'Upload the Service Account JSON. Only client_email is read for preview.' : 'Configure the MongoDB Atlas connection with a read-only account.',
  drive ? 'Choose folders, file types and depth that discovery may scan.' : 'Choose the collections in discovery scope.',
  'Review all values before registering the source.',
  'Source registration result.',
];

type Status = 'idle' | 'submitting' | 'success' | 'error';
const isKnown = (key: string): key is ConnectorKey => key === 'mongodb' || key === 'google-drive';

export function SourceNewPage() {
  const {session, can} = useSession();
  const client = useQueryClient();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const catalog = useQuery(connectorQueries.list(session));
  const sources = useQuery(sourceListQuery(session));

  const items = catalog.data?.items ?? [];
  const creatable = items.filter(item => canCreate(item) && isKnown(item.key));
  const others = items.filter(item => !creatable.includes(item));

  const [form, setForm] = useState<WizardForm>(EMPTY_FORM);
  const [picked, setPicked] = useState<ConnectorKey | null>(null);
  const [step, setStep] = useState(0);
  const [maxStep, setMaxStep] = useState(0);
  const [touched, setTouched] = useState(false);
  const [status, setStatus] = useState<Status>('idle');
  const [showPass, setShowPass] = useState(false);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [fileError, setFileError] = useState<string | null>(null);
  const [created, setCreated] = useState<CreatedSource | null>(null);
  const [errorCode, setErrorCode] = useState<{code: string; correlationId: string | null; status: number | null} | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement | null>(null);

  // The connector requested by the catalog (?connector=…) is pre-selected once it is known to be creatable.
  const requested = params.get('connector');
  const requestedKey = requested && creatable.some(item => item.key === requested) ? (requested as ConnectorKey) : null;
  const connector: ConnectorKey | null = picked ?? requestedKey;
  const connectorDef = creatable.find(item => item.key === connector) ?? null;
  const drive = connector === 'google-drive';
  const connectorName = connectorDef ? displayName(connectorDef) : '';
  const taken = new Set((sources.data?.items ?? []).map(item => item.source_key));
  const errors = connector ? validateStep(step, form, connector, taken) : {};
  const shown = (key: string) => (touched ? errors[key] : undefined);
  const canCreateSource = can(COMMAND_ROLES.sourceCreate);
  const busy = status === 'submitting';
  const set = (patch: Partial<WizardForm>) => setForm(current => ({...current, ...patch}));

  const create = useMutation({
    mutationFn: () => apiRequest(routes.sources, {method: 'POST', schema: createdSourceSchema, idempotent: true, body: buildRequest(form, connector as ConnectorKey)}),
    onMutate: () => { setStatus('submitting'); setErrorCode(null); },
    onSuccess: result => {
      // Secrets never outlive the request: clear them as soon as the vault has them.
      setForm(current => ({...current, pass: '', sa: current.sa ? {...current.sa, json: ''} : null}));
      setCreated(result.data);
      setStatus('success');
      setStep(5);
      void client.invalidateQueries({queryKey: ['sources']});
    },
    onError: error => {
      setErrorCode(isApiError(error) ? {code: error.code, correlationId: error.correlationId, status: error.status} : {code: 'UNKNOWN_ERROR', correlationId: null, status: null});
      setStatus('error');
      setStep(5);
    },
  });

  const validateNow = useMutation({
    mutationFn: (sourceId: string) => apiRequest(routes.sourceAction(sourceId, 'validate'), {method: 'POST', schema: runAcceptedSchema, idempotent: true}),
    onSuccess: result => { void navigate(`/sources/runs/${result.data.run_id}`); },
    onError: error => setRunError(isApiError(error) ? `${error.code}${error.status ? ` · HTTP ${error.status}` : ''}` : 'UNKNOWN_ERROR'),
  });

  const go = (target: number) => { setStep(target); setTouched(false); setMaxStep(current => Math.max(current, target)); };
  const next = () => {
    if (busy) return;
    if (step === 0) { if (connector) go(1); return; }
    if (step >= 1 && step <= 3 && Object.keys(errors).length > 0) { setTouched(true); return; }
    if (step < LAST_FORM_STEP) go(step + 1);
    else if (step === LAST_FORM_STEP && canCreateSource) create.mutate();
  };
  const back = () => { if (step > 0 && step < 5 && !busy) go(step - 1); };

  const commitTag = (field: 'incl' | 'excl' | 'root') => {
    const value = (drafts[field] ?? '').trim().replace(/,$/, '');
    if (value && !form[field].includes(value)) set({[field]: [...form[field], value]});
    setDrafts(current => ({...current, [field]: ''}));
  };
  const tagKey = (field: 'incl' | 'excl' | 'root') => (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter' || event.key === ',') { event.preventDefault(); commitTag(field); }
    else if (event.key === 'Backspace' && !(drafts[field] ?? '') && form[field].length) set({[field]: form[field].slice(0, -1)});
  };
  const readFile = async (file: File | undefined) => {
    if (!file) return;
    const parsed = parseServiceAccount(file.name, await file.text());
    if (parsed.ok) { set({sa: parsed.value}); setFileError(null); } else setFileError(parsed.error);
  };

  const summary = summarize(form, connector, connectorName);
  const missingOwner = !form.tech.trim() || !form.biz.trim();
  const barInfo = step === 0
    ? (connectorDef ? `Selected ${connectorName}` : 'Choose a connector to continue')
    : step < LAST_FORM_STEP
      ? (touched && Object.keys(errors).length > 0 ? `Still ${Object.keys(errors).length} fields need fixing` : 'Fields marked * are required')
      : busy ? 'Do not close the page while saving' : !canCreateSource ? 'Missing OPERATOR role — cannot register' : missingOwner ? 'Missing owner — the server will reject it' : 'Ready to register the source';
  const errorInfo = errorCode ? errorFor(errorCode.code) : null;
  const receipt = created?.credential_receipt;

  const renderText = (id: 'key' | 'name' | 'tech' | 'biz' | 'host' | 'db' | 'user' | 'authdb' | 'shared' | 'depth', label: string, options: {required?: boolean; optional?: boolean; mono?: boolean; placeholder?: string; hint?: string; warn?: string; status?: {text: string; tone: 'ok' | 'bad'}} = {}) => (
    <Field label={label} required={options.required} optional={options.optional} error={shown(id)} warn={options.warn} hint={options.hint}>
      <div className="wz__input-wrap">
        <input
          className={`wz__input${options.mono ? ' is-mono' : ''}`}
          value={form[id]}
          onChange={(event: ChangeEvent<HTMLInputElement>) => set({[id]: event.target.value})}
          placeholder={options.placeholder}
          aria-label={label}
          aria-invalid={Boolean(shown(id))}
          autoComplete="off"
          style={options.status ? {paddingRight: 120} : undefined}
        />
        {options.status ? <span className={`wz__status wz__status--${options.status.tone}`}><Icon name={options.status.tone === 'ok' ? 'check' : 'alert'} size={13} />{options.status.text}</span> : null}
      </div>
    </Field>
  );

  const renderTags = (field: 'incl' | 'excl' | 'root', label: string, options: {required?: boolean; optional?: boolean; placeholder: string; hint?: string}) => (
    <Field label={label} required={options.required} optional={options.optional} error={shown(field)} hint={options.hint}>
      <div className="wz__tags">
        {form[field].map(tag => (
          <span key={tag} className="wz__tag">{tag}<button type="button" aria-label={`Remove ${tag}`} onClick={() => set({[field]: form[field].filter(item => item !== tag)})}><Icon name="x" size={11} /></button></span>
        ))}
        <input value={drafts[field] ?? ''} onChange={event => setDrafts(current => ({...current, [field]: event.target.value}))} onKeyDown={tagKey(field)} onBlur={() => commitTag(field)} placeholder={options.placeholder} aria-label={label} />
      </div>
    </Field>
  );

  const switchField = (label: string, on: boolean, toggle: () => void) => (
    <Field label={label}><button type="button" role="switch" aria-checked={on} aria-label={label} className="wz__switch" onClick={toggle}><span /></button></Field>
  );

  const body = (): ReactNode => {
    if (step === 0) {
      return (
        <>
          {catalog.isPending ? <div className="dp-skeleton" style={{height: 150}} /> : null}
          {catalog.isError ? <div role="alert" className="wz__banner wz__banner--danger"><Icon name="alert" size={16} /><span>Could not load the connector catalog ({isApiError(catalog.error) ? catalog.error.code : 'CATALOG_FETCH_FAILED'}).</span><button type="button" className="dp-btn dp-btn--sm" onClick={() => void catalog.refetch()}>Retry</button></div> : null}
          {catalog.isSuccess && creatable.length === 0 ? <div role="note" className="wz__banner"><Icon name="info" size={16} /><span>The backend does not allow source creation with any connector (no <code>CREATE_SOURCE</code>). See <Link to="/sources/connectors">connector catalog</Link>.</span></div> : null}
          <div role="radiogroup" aria-label="Connector" className="wz__conns">
            {creatable.map(item => {
              const key = item.key as ConnectorKey;
              const on = connector === key;
              return (
                <button key={key} type="button" role="radio" aria-checked={on} className={`wz__conn${on ? ' is-on' : ''}`} onClick={() => setPicked(key)}>
                  <span className="wz__conn-head"><span className="wz__conn-logo"><ConnectorLogo connectorKey={key} connectorName={displayName(item)} /></span><span className="wz__conn-title"><strong>{displayName(item)}</strong><small>{item.provider}</small></span><span className="wz__radio" /></span>
                  <span className="wz__conn-copy">{item.documentation_summary || CONNECTOR_COPY[key]}</span>
                  <span className="wz__conn-foot"><StatusBadge code={item.runtime_status} label={STATUS_LABELS[item.runtime_status]} size="sm" /><span className="wz__pill">{KIND_COPY[key]}</span></span>
                </button>
              );
            })}
          </div>
          {others.length > 0 ? (
            <div className="wz__others">
              <span className="dp-overline">Unavailable · catalog only</span>
              <div className="wz__others-grid">
                {others.map(item => <OtherTile key={item.key} item={item} />)}
              </div>
            </div>
          ) : null}
        </>
      );
    }
    if (step === 1) {
      const keyOk = form.key && !errors.key;
      return (
        <>
          {renderText('key', 'Source key (source_key)', {required: true, mono: true, placeholder: drive ? 'qh-cs-drive' : 'qh-commerce-mongo', hint: 'Lowercase letters, digits and hyphens. Cannot be changed after creation.', status: keyOk ? {text: 'Available', tone: 'ok'} : form.key && taken.has(form.key) && /^[a-z][a-z0-9-]{2,62}$/.test(form.key) ? {text: 'Already exists', tone: 'bad'} : undefined})}
          {renderText('name', 'Display name', {required: true, placeholder: 'Quang Huy Commerce — MongoDB Atlas'})}
          {renderText('tech', 'Technical owner', {required: true, placeholder: 'Technical operator principal ID'})}
          {renderText('biz', 'Business owner', {required: true, placeholder: 'Business owner principal ID', warn: form.biz.trim() ? undefined : 'A missing business owner blocks publishing.', hint: form.biz.trim() ? 'A missing business owner blocks publishing.' : undefined})}
        </>
      );
    }
    if (step === 2) {
      return (
        <>
          <div role="note" className="wz__banner"><Icon name="lock" size={16} /><span>Secrets are encrypted and stored in the credential vault; the system keeps only <code>credential_ref</code>. The value you enter will not be shown again.</span></div>
          {drive ? (
            <Field label="Service Account JSON" required error={shown('sa') ?? fileError ?? undefined} hint="Share the folder with client_email as Viewer.">
              {form.sa ? (
                <div className="wz__file">
                  <span className="wz__file-icon"><Icon name="file" size={16} /></span>
                  <div className="wz__file-text"><strong>{form.sa.fileName}</strong><span>client_email <code>{maskEmail(form.sa.email)}</code></span></div>
                  <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Remove file" onClick={() => set({sa: null})}><Icon name="x" size={14} /></button>
                </div>
              ) : (
                <button
                  type="button"
                  className="wz__drop"
                  onClick={() => fileInput.current?.click()}
                  onDragOver={(event: DragEvent) => event.preventDefault()}
                  onDrop={(event: DragEvent) => { event.preventDefault(); void readFile(event.dataTransfer.files[0]); }}
                >
                  <Icon name="upload" size={22} /><strong>Drag and drop the Service Account JSON file here</strong><span>or click to choose a file · .json only</span>
                </button>
              )}
              <input ref={fileInput} type="file" accept=".json,application/json" hidden aria-label="Choose Service Account JSON file" onChange={event => { void readFile(event.target.files?.[0]); event.target.value = ''; }} />
            </Field>
          ) : (
            <>
              {renderText('host', 'Atlas SRV host', {required: true, mono: true, placeholder: 'cluster0.xxxxx.mongodb.net', hint: 'Hostname only, without mongodb+srv://.'})}
              {renderText('db', 'Database', {required: true, mono: true, placeholder: 'qh_commerce'})}
              {renderText('user', 'Username', {required: true, mono: true, placeholder: 'op_reader', hint: 'Use a read-only account (read role).'})}
              <Field label="Password" required error={shown('pass')}>
                <div className="wz__input-wrap">
                  <input className="wz__input is-mono" type={showPass ? 'text' : 'password'} value={form.pass} onChange={event => set({pass: event.target.value})} aria-label="Password" aria-invalid={Boolean(shown('pass'))} autoComplete="new-password" style={{paddingRight: 36}} />
                  <button type="button" className="wz__eye" aria-label={showPass ? 'Hide password' : 'Show password'} title={showPass ? 'Hide password' : 'Show password'} onClick={() => setShowPass(current => !current)}><Icon name={showPass ? 'eyeOff' : 'eye'} size={15} /></button>
                </div>
              </Field>
              {renderText('authdb', 'Authentication database', {required: true, mono: true, placeholder: 'admin', hint: 'Default: admin.'})}
            </>
          )}
        </>
      );
    }
    if (step === 3) {
      return drive ? (
        <>
          {renderTags('root', 'Root folder IDs', {required: true, placeholder: 'Paste a Folder ID and press Enter'})}
          {renderText('shared', 'Shared Drive ID', {optional: true, mono: true, placeholder: '0AKq9xLmNoPqRsT'})}
          {switchField('Recursive scan', form.recursive, () => set({recursive: !form.recursive}))}
          {renderText('depth', 'Max depth', {mono: true, placeholder: '20', hint: 'Default 20, max 50.'})}
          <Field label="MIME types" required error={shown('mime')} hint="DOCX = application/vnd.openxmlformats-officedocument.wordprocessingml.document">
            <div className="wz__chips">
              {MIME_CHOICES.map(choice => {
                const on = form.mime.includes(choice.value);
                return <button key={choice.value} type="button" aria-pressed={on} className={`wz__chip${on ? ' is-on' : ''}`} onClick={() => set({mime: on ? form.mime.filter(item => item !== choice.value) : [...form.mime, choice.value]})}>{on ? <Icon name="check" size={12} /> : null}{choice.label}</button>;
              })}
            </div>
          </Field>
          {switchField('Include shortcuts', form.shortcuts, () => set({shortcuts: !form.shortcuts}))}
        </>
      ) : (
        <>
          {renderTags('incl', 'Include collections', {optional: true, placeholder: 'Type a collection name and press Enter', hint: 'Leave empty to discover all collections (except the exclusion list).'})}
          {renderTags('excl', 'Exclude collections', {optional: true, placeholder: 'Type a name or pattern, e.g. system.*'})}
          <Field label="MongoDB _id type" hint="Discovery samples up to 32 _id values per collection.">
            <select className="wz__input wz__select" value={form.idType} onChange={event => set({idType: event.target.value})} aria-label="MongoDB _id type">
              {ID_TYPES.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </Field>
        </>
      );
    }
    if (step === 4) {
      return (
        <>
          {!canCreateSource ? <div role="note" className="wz__banner wz__banner--warning"><Icon name="tri" size={16} /><span><b>Missing permission to create sources.</b> The current session lacks the OPERATOR role; change roles in Settings.</span></div> : null}
          {missingOwner ? <div role="note" className="wz__banner wz__banner--warning"><Icon name="tri" size={16} /><span><b>Missing {form.tech.trim() ? 'Business' : 'Technical'} owner.</b> The server will reject the registration and the manifest cannot be published. Go back to step 2 to fill it in.</span></div> : null}
          {summary.map(group => <ReviewGroup key={group.title} group={group} onEdit={() => go(group.step)} />)}
        </>
      );
    }
    if (status === 'success' && created) {
      return (
        <>
          <div className="wz__success">
            <span className="wz__success-icon"><Icon name="check" size={32} /></span>
            <h3>Source created</h3>
            <span className="wz__success-line">Configuration v1 is in state <StatusBadge code="DRAFT" label="DRAFT" size="sm" /></span>
            <code>{created.source_key ?? form.key}</code>
          </div>
          {receipt ? (
            <div className="wz__receipt">
              <div className="wz__receipt-head"><Icon name="lock" size={14} /><span>Credential receipt</span></div>
              <div className="wz__kv"><code>reference_id</code><IdChip value={receipt.reference_id} /></div>
              <div className="wz__kv"><code>credential_type</code><span className="wz__mono">{receipt.credential_type}</span></div>
              <div className="wz__kv"><code>masked_identifier</code><span className="wz__mono">{receipt.masked_identifier}</span></div>
              {receipt.created_at ? <div className="wz__kv"><code>created_at</code><span className="wz__mono">{new Intl.DateTimeFormat('en-GB', {dateStyle: 'short', timeStyle: 'medium', timeZone: 'Asia/Ho_Chi_Minh'}).format(new Date(receipt.created_at))}</span></div> : null}
            </div>
          ) : null}
          {runError ? <div role="alert" className="wz__banner wz__banner--danger"><Icon name="alert" size={16} /><span>Could not send the Validate command ({runError}). You can rerun it from the source details page.</span></div> : null}
          <div className="wz__done-actions">
            <button type="button" className="dp-btn dp-btn--primary" disabled={validateNow.isPending || !can(COMMAND_ROLES.sourceRun)} title={can(COMMAND_ROLES.sourceRun) ? undefined : 'Requires OPERATOR role'} onClick={() => { setRunError(null); validateNow.mutate(created.source_id); }}><Icon name="ok" size={14} />{validateNow.isPending ? 'Sending command…' : 'Run validation now'}</button>
            <Link className="dp-btn" to={`/sources/${created.source_id}`}>Open source details</Link>
          </div>
        </>
      );
    }
    if (status === 'error' && errorInfo && errorCode) {
      return (
        <div role="alert" className="wz__error">
          <span className="wz__error-icon"><Icon name="alert" size={24} /></span>
          <strong>{errorInfo.title}</strong>
          <span className="wz__error-detail">{errorInfo.detail}</span>
          <code>{errorCode.code}{errorCode.status ? ` · HTTP ${errorCode.status}` : ''}</code>
          {errorCode.correlationId ? <span className="wz__corr">Request ID <IdChip value={errorCode.correlationId} /></span> : null}
          <button type="button" className="dp-btn" onClick={() => { setStatus('idle'); setErrorCode(null); go(errorInfo.backStep); }}>{errorInfo.backLabel}</button>
        </div>
      );
    }
    return null;
  };

  return (
    <div className="wz">
      <PageHeader title="Create Data Source" description="Register a new logical source. It starts as DRAFT and enters the pipeline only after validation, discovery and publishing." />
      <div className="wz__grid">
        <nav aria-label="Steps" className="wz__steps">
          {STEP_NAMES.map((name, index) => {
            const done = status === 'success' || index < step || (status === 'error' && index < 5);
            const current = index === step;
            const reachable = index <= Math.max(maxStep, step) && index < 5 && !busy && status === 'idle';
            return (
              <button key={name} type="button" className={`wz__step${current ? ' is-current' : ''}${done ? ' is-done' : ''}`} aria-current={current ? 'step' : undefined} disabled={!reachable && !current} onClick={() => reachable && go(index)}>
                <span className="wz__step-rail"><span className="wz__step-dot">{done ? <Icon name="check" size={14} /> : index + 1}</span>{index < 5 ? <span className="wz__step-line" /> : null}</span>
                <span className="wz__step-text"><strong>{name}</strong><small>{STEP_SUBS[index]}</small></span>
              </button>
            );
          })}
        </nav>
        <section aria-label={STEP_NAMES[step]} className="wz__card">
          <div className="wz__card-head">
            <span className="dp-overline">Step {step + 1} / 6</span>
            <h2>{step === 5 && status === 'error' ? 'Could not create the source' : STEP_NAMES[step]}</h2>
            {step < 5 ? <p>{DESCRIPTIONS(drive)[step]}</p> : null}
          </div>
          <div className="wz__card-body">{body()}</div>
        </section>
        <aside aria-label="Configuration summary" className="wz__summary">
          <div className="wz__summary-head"><h2>Configuration summary</h2><StatusBadge code="DRAFT" label="DRAFT" size="sm" /></div>
          <div className="wz__summary-body">
            {summary.map((group, index) => (
              <div key={group.title} className="wz__summary-group" style={{borderTopWidth: index ? 1 : 0}}>
                <span className="dp-overline">{group.title}</span>
                {group.rows.map(item => <SummaryLine key={item.k} item={item} />)}
              </div>
            ))}
          </div>
          <div className="wz__summary-foot"><Icon name="lock" size={13} />Credentials are never displayed; only a credential reference.</div>
        </aside>
      </div>
      {step < 5 ? (
        <div className="wz__bar">
          <span className="wz__bar-info" role="status">{barInfo}</span>
          <button type="button" className="dp-btn" disabled={step === 0 || busy} onClick={back}>Back</button>
          <button type="button" className="dp-btn dp-btn--primary" disabled={busy || (step === 0 && !connector) || (step === LAST_FORM_STEP && !canCreateSource)} onClick={next}>
            {busy ? 'Saving credentials and registering the source…' : step === LAST_FORM_STEP ? 'Create source' : 'Continue'}
          </button>
        </div>
      ) : null}
    </div>
  );
}

function Field({label, required, optional, error, warn, hint, children}: {label: string; required?: boolean; optional?: boolean; error?: string; warn?: string; hint?: string; children: ReactNode}) {
  return (
    <div className="wz__field">
      <span className="wz__label">{label}{required ? <span aria-hidden="true" className="wz__req">*</span> : null}{optional ? <small>optional</small> : null}</span>
      {children}
      {error ? <span className="wz__msg wz__msg--error"><Icon name="alert" size={13} />{error}</span> : null}
      {!error && warn ? <span className="wz__msg wz__msg--warn"><Icon name="tri" size={13} />{warn}</span> : null}
      {!error && !warn && hint ? <span className="wz__msg">{hint}</span> : null}
    </div>
  );
}

function OtherTile({item}: {item: Connector}) {
  const tag = isUsable(item) ? STATUS_LABELS[item.runtime_status] : (STATUS_LABELS[item.runtime_status] ?? item.runtime_status);
  return (
    <div className="wz__other" aria-disabled="true" title="No CREATE_SOURCE action">
      <span className="wz__other-logo"><ConnectorLogo connectorKey={item.key} connectorName={displayName(item)} /></span>
      <span className="wz__other-name">{displayName(item)}</span>
      <span className="wz__other-tag">{tag}</span>
    </div>
  );
}

function SummaryLine({item}: {item: SummaryGroup['rows'][number]}) {
  return (
    <div className="wz__sum-row"><span>{item.k}</span><span className={`wz__sum-v${item.mono ? ' is-mono' : ''}${item.tone ? ` is-${item.tone}` : ''}`}>{item.v}</span></div>
  );
}

function ReviewGroup({group, onEdit}: {group: SummaryGroup; onEdit: () => void}) {
  return (
    <div className="wz__review">
      <div className="wz__review-head"><span className="dp-overline">{group.title}</span><button type="button" className="wz__link" onClick={onEdit}>Edit</button></div>
      {group.rows.map(item => <SummaryLine key={item.k} item={item} />)}
    </div>
  );
}
