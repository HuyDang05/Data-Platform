import {z} from 'zod';

export type ConnectorKey = 'mongodb' | 'google-drive';

export const STEP_NAMES = ['Choose connector', 'Identity', 'Authentication', 'Discovery scope', 'Review', 'Completed'] as const;
export const STEP_SUBS = ['Source type', 'Key, name, owners', 'Credential', 'What gets discovered', 'Review configuration', 'Source registered'] as const;
export const LAST_FORM_STEP = 4;

export const ID_TYPES = [
  {value: 'auto', label: 'Auto-detect (recommended)', short: 'Auto-detect'},
  {value: 'objectId', label: 'ObjectId', short: 'ObjectId'},
  {value: 'string', label: 'String', short: 'String'},
  {value: 'uuid', label: 'UUID binary', short: 'UUID'},
  {value: 'int', label: 'Int32', short: 'Int32'},
  {value: 'long', label: 'Int64', short: 'Int64'},
] as const;

export const MIME_CHOICES = [
  {label: 'application/pdf', value: 'application/pdf'},
  {label: 'DOCX', value: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'},
  {label: 'text/plain', value: 'text/plain'},
  {label: 'text/markdown', value: 'text/markdown'},
] as const;

export interface ServiceAccount {fileName: string; json: string; email: string}

export interface WizardForm {
  key: string; name: string; tech: string; biz: string;
  host: string; db: string; user: string; pass: string; authdb: string;
  incl: string[]; excl: string[]; idType: string;
  root: string[]; shared: string; recursive: boolean; depth: string; mime: string[]; shortcuts: boolean;
  sa: ServiceAccount | null;
}

export const EMPTY_FORM: WizardForm = {
  key: '', name: '', tech: '', biz: '',
  host: '', db: '', user: '', pass: '', authdb: 'admin',
  incl: [], excl: [], idType: 'auto',
  root: [], shared: '', recursive: true, depth: '20', mime: ['application/pdf', MIME_CHOICES[1].value, 'text/plain'], shortcuts: false,
  sa: null,
};

export const SOURCE_KEY = /^[a-z][a-z0-9-]{2,62}$/;
export type FieldErrors = Partial<Record<string, string>>;

export function validateIdentity(form: WizardForm, takenKeys: ReadonlySet<string>): FieldErrors {
  const errors: FieldErrors = {};
  if (!form.key) errors.key = 'Enter a source key.';
  else if (!SOURCE_KEY.test(form.key)) errors.key = 'Lowercase letters, digits and hyphens only; starts with a letter; 3–63 characters.';
  else if (takenKeys.has(form.key)) errors.key = `Source key "${form.key}" already exists. Choose another key.`;
  if (!form.name.trim()) errors.name = 'Enter a display name.';
  if (!form.tech.trim()) errors.tech = 'Enter a Technical owner.';
  return errors;
}

export function validateCredential(form: WizardForm, connector: ConnectorKey): FieldErrors {
  const errors: FieldErrors = {};
  if (connector === 'mongodb') {
    if (!form.host.trim()) errors.host = 'Enter the Atlas SRV host.';
    else if (form.host.includes('://') || form.host.includes('@')) errors.host = 'Hostname only, no URI or credentials.';
    if (!form.db.trim()) errors.db = 'Enter the database name.';
    if (!form.user.trim()) errors.user = 'Enter a username.';
    if (!form.pass) errors.pass = 'Enter a password.';
    if (!form.authdb.trim()) errors.authdb = 'Enter the authentication database.';
  } else if (!form.sa) {
    errors.sa = 'Upload the Service Account JSON file.';
  }
  return errors;
}

export function validateScope(form: WizardForm, connector: ConnectorKey): FieldErrors {
  const errors: FieldErrors = {};
  if (connector === 'google-drive') {
    if (form.root.length === 0) errors.root = 'Enter at least one Root folder ID.';
    if (!/^\d+$/.test(form.depth) || Number(form.depth) < 1 || Number(form.depth) > 50) errors.depth = 'Depth must be between 1 and 50.';
    if (form.mime.length === 0) errors.mime = 'Select at least one file type.';
  }
  return errors;
}

export function validateStep(step: number, form: WizardForm, connector: ConnectorKey, takenKeys: ReadonlySet<string>): FieldErrors {
  if (step === 1) return validateIdentity(form, takenKeys);
  if (step === 2) return validateCredential(form, connector);
  if (step === 3) return validateScope(form, connector);
  return {};
}

const serviceAccountSchema = z.looseObject({
  type: z.literal('service_account'),
  client_email: z.string().min(1),
  private_key: z.string().min(1),
  token_uri: z.string().min(1),
});

/** Parse a Service Account JSON; only `client_email` is ever shown. */
export function parseServiceAccount(fileName: string, text: string): {ok: true; value: ServiceAccount} | {ok: false; error: string} {
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch {
    return {ok: false, error: 'The file is not valid JSON.'};
  }
  const parsed = serviceAccountSchema.safeParse(raw);
  if (!parsed.success) return {ok: false, error: 'Not a Service Account JSON (requires type, client_email, private_key, token_uri).'};
  return {ok: true, value: {fileName, json: text, email: parsed.data.client_email}};
}

export function maskEmail(email: string): string {
  const [name, domain] = email.split('@');
  return name && domain ? `${name.slice(0, 3)}***@${domain}` : 'Unreadable';
}

/** Body of `POST /sources`: the same contract the gateway forwards to L1 (credential goes to the vault). */
export function buildRequest(form: WizardForm, connector: ConnectorKey): Record<string, unknown> {
  const base = {
    connector_key: connector,
    source_key: form.key,
    display_name: form.name.trim(),
    technical_owner_id: form.tech.trim(),
    business_owner_id: form.biz.trim(),
  };
  if (connector === 'google-drive') {
    const shared = form.shared.trim();
    return {
      ...base,
      credential: {service_account_json: form.sa?.json ?? ''},
      endpoint: {shared_drive_id: shared || null},
      scope: {
        root_folder_ids: form.root, recursive: form.recursive, include_mime_types: form.mime,
        include_shared_drives: Boolean(shared), include_shortcuts: form.shortcuts, max_depth: Number(form.depth),
      },
    };
  }
  return {
    ...base,
    credential: {username: form.user.trim(), password: form.pass, auth_source: form.authdb.trim()},
    endpoint: {srv_host: form.host.trim(), database: form.db.trim(), tls_mode: 'REQUIRED'},
    scope: {database: form.db.trim(), include_collections: form.incl, exclude_collections: form.excl, id_bson_type: form.idType},
  };
}

export interface SummaryRow {k: string; v: string; mono?: boolean; tone?: 'muted' | 'warning' | 'empty'}
export interface SummaryGroup {title: string; step: number; rows: SummaryRow[]}

const SECRET = '•••••• will be stored in the vault';
const row = (k: string, value: string | readonly string[], mono = false): SummaryRow => {
  const text = Array.isArray(value) ? value.join(', ') : (value as string);
  return text === '' ? {k, v: 'Not provided', tone: 'empty'} : {k, v: text, mono};
};

export function summarize(form: WizardForm, connector: ConnectorKey | null, connectorName: string): SummaryGroup[] {
  const mime = form.mime.map(value => MIME_CHOICES.find(choice => choice.value === value)?.label ?? value);
  const idType = ID_TYPES.find(item => item.value === form.idType)?.short ?? form.idType;
  const auth: SummaryRow[] = connector === 'mongodb'
    ? [row('Atlas SRV host', form.host, true), row('Database', form.db, true), row('Username', form.user, true), form.pass ? {k: 'Password', v: SECRET, mono: true, tone: 'muted'} : row('Password', ''), row('Authentication database', form.authdb, true)]
    : connector === 'google-drive'
      ? [form.sa ? {k: 'client_email', v: maskEmail(form.sa.email), mono: true} : row('client_email', ''), form.sa ? {k: 'Service Account JSON', v: SECRET, mono: true, tone: 'muted'} : row('Service Account JSON', '')]
      : [row('Credential', '')];
  const scope: SummaryRow[] = connector === 'mongodb'
    ? [row('Include', form.incl, true), row('Exclude', form.excl, true), row('_id type', idType)]
    : connector === 'google-drive'
      ? [row('Root folder IDs', form.root, true), row('Shared Drive ID', form.shared, true), row('Recursive', form.recursive ? 'On' : 'Off'), row('Max depth', form.depth), row('MIME types', mime, true), row('Include shortcuts', form.shortcuts ? 'On' : 'Off')]
      : [row('Scope', '')];
  return [
    {title: 'Connector', step: 0, rows: [row('Connector', connectorName)]},
    {title: 'Identity', step: 1, rows: [
      row('Source key', form.key, true), row('Display name', form.name), row('Technical owner', form.tech),
      form.biz.trim() ? row('Business owner', form.biz) : {k: 'Business owner', v: 'Missing — will block publishing', tone: 'warning'},
    ]},
    {title: 'Authentication', step: 2, rows: auth},
    {title: 'Discovery scope', step: 3, rows: scope},
  ];
}

export interface WizardError {title: string; detail: string; backStep: number; backLabel: string}

const ERRORS: Record<string, WizardError> = {
  MANAGEMENT_CREDENTIAL_INVALID: {title: 'Invalid credentials', detail: 'Could not authenticate with the source using the provided details. Check the username, password or Service Account JSON and retry.', backStep: 2, backLabel: 'Back to step 3 · Authentication'},
  MANAGEMENT_SOURCE_OWNER_REQUIRED: {title: 'Source owner missing', detail: 'The source needs both a Technical owner and a Business owner. Add the missing owner and register again.', backStep: 1, backLabel: 'Back to step 2 · Identity'},
  MANAGEMENT_CREDENTIAL_STORE_FAILED: {title: 'Could not store credentials in the vault', detail: 'The credential vault is temporarily unresponsive, so the source was not created. Nothing was stored; you can retry.', backStep: 4, backLabel: 'Back to step 5 · Review'},
};
const GENERIC_ERROR: WizardError = {title: 'Could not register the source', detail: 'The Management API rejected the request or did not respond. Check the configuration and retry; the error code below helps look it up in the audit log.', backStep: 4, backLabel: 'Back to step 5 · Review'};

export const errorFor = (code: string): WizardError => ERRORS[code] ?? GENERIC_ERROR;

export const receiptSchema = z.looseObject({
  reference_id: z.string(),
  credential_type: z.string(),
  masked_identifier: z.string(),
  created_at: z.string().optional(),
});
export const createdSourceSchema = z.looseObject({
  source_id: z.string(),
  source_key: z.string().optional(),
  lifecycle: z.string().optional(),
  credential_receipt: receiptSchema.optional(),
});
export type CreatedSource = z.infer<typeof createdSourceSchema>;
