import {z} from 'zod';

export type ConnectorKey = 'mongodb' | 'google-drive';

export const STEP_NAMES = ['Chọn connector', 'Thông tin nhận diện', 'Xác thực', 'Phạm vi discovery', 'Kiểm tra lại', 'Hoàn tất'] as const;
export const STEP_SUBS = ['Loại nguồn', 'Mã, tên, owner', 'Credential', 'Cái gì được khám phá', 'Rà soát cấu hình', 'Nguồn đã đăng ký'] as const;
export const LAST_FORM_STEP = 4;

export const ID_TYPES = [
  {value: 'auto', label: 'Tự động phát hiện (khuyến nghị)', short: 'Tự động phát hiện'},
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
  if (!form.key) errors.key = 'Nhập mã nguồn.';
  else if (!SOURCE_KEY.test(form.key)) errors.key = 'Chỉ chữ thường, số và dấu gạch ngang; bắt đầu bằng chữ; 3–63 ký tự.';
  else if (takenKeys.has(form.key)) errors.key = `Mã nguồn "${form.key}" đã tồn tại. Chọn mã khác.`;
  if (!form.name.trim()) errors.name = 'Nhập tên hiển thị.';
  if (!form.tech.trim()) errors.tech = 'Nhập Technical owner.';
  return errors;
}

export function validateCredential(form: WizardForm, connector: ConnectorKey): FieldErrors {
  const errors: FieldErrors = {};
  if (connector === 'mongodb') {
    if (!form.host.trim()) errors.host = 'Nhập Atlas SRV host.';
    else if (form.host.includes('://') || form.host.includes('@')) errors.host = 'Chỉ nhập hostname, không nhập URI hoặc credential.';
    if (!form.db.trim()) errors.db = 'Nhập tên database.';
    if (!form.user.trim()) errors.user = 'Nhập username.';
    if (!form.pass) errors.pass = 'Nhập mật khẩu.';
    if (!form.authdb.trim()) errors.authdb = 'Nhập authentication database.';
  } else if (!form.sa) {
    errors.sa = 'Tải lên tệp Service Account JSON.';
  }
  return errors;
}

export function validateScope(form: WizardForm, connector: ConnectorKey): FieldErrors {
  const errors: FieldErrors = {};
  if (connector === 'google-drive') {
    if (form.root.length === 0) errors.root = 'Nhập ít nhất một Root folder ID.';
    if (!/^\d+$/.test(form.depth) || Number(form.depth) < 1 || Number(form.depth) > 50) errors.depth = 'Độ sâu từ 1 đến 50.';
    if (form.mime.length === 0) errors.mime = 'Chọn ít nhất một kiểu tệp.';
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
    return {ok: false, error: 'Tệp không phải JSON hợp lệ.'};
  }
  const parsed = serviceAccountSchema.safeParse(raw);
  if (!parsed.success) return {ok: false, error: 'Không phải Service Account JSON (cần type, client_email, private_key, token_uri).'};
  return {ok: true, value: {fileName, json: text, email: parsed.data.client_email}};
}

export function maskEmail(email: string): string {
  const [name, domain] = email.split('@');
  return name && domain ? `${name.slice(0, 3)}***@${domain}` : 'Không đọc được';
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

const SECRET = '•••••• sẽ được lưu vào vault';
const row = (k: string, value: string | readonly string[], mono = false): SummaryRow => {
  const text = Array.isArray(value) ? value.join(', ') : (value as string);
  return text === '' ? {k, v: 'Chưa nhập', tone: 'empty'} : {k, v: text, mono};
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
    ? [row('Include', form.incl, true), row('Exclude', form.excl, true), row('Kiểu _id', idType)]
    : connector === 'google-drive'
      ? [row('Root folder IDs', form.root, true), row('Shared Drive ID', form.shared, true), row('Recursive', form.recursive ? 'Bật' : 'Tắt'), row('Độ sâu tối đa', form.depth), row('MIME types', mime, true), row('Include shortcuts', form.shortcuts ? 'Bật' : 'Tắt')]
      : [row('Phạm vi', '')];
  return [
    {title: 'Connector', step: 0, rows: [row('Connector', connectorName)]},
    {title: 'Nhận diện', step: 1, rows: [
      row('source_key', form.key, true), row('Tên hiển thị', form.name), row('Technical owner', form.tech),
      form.biz.trim() ? row('Business owner', form.biz) : {k: 'Business owner', v: 'Thiếu — sẽ chặn publish', tone: 'warning'},
    ]},
    {title: 'Xác thực', step: 2, rows: auth},
    {title: 'Phạm vi discovery', step: 3, rows: scope},
  ];
}

export interface WizardError {title: string; detail: string; backStep: number; backLabel: string}

const ERRORS: Record<string, WizardError> = {
  MANAGEMENT_CREDENTIAL_INVALID: {title: 'Credential không hợp lệ', detail: 'Không xác thực được với nguồn bằng thông tin đã nhập. Kiểm tra lại username, mật khẩu hoặc Service Account JSON rồi thử lại.', backStep: 2, backLabel: 'Quay về bước 3 · Xác thực'},
  MANAGEMENT_SOURCE_OWNER_REQUIRED: {title: 'Thiếu owner của nguồn', detail: 'Nguồn phải có cả Technical owner và Business owner. Bổ sung owner còn thiếu rồi đăng ký lại.', backStep: 1, backLabel: 'Quay về bước 2 · Thông tin nhận diện'},
  MANAGEMENT_CREDENTIAL_STORE_FAILED: {title: 'Không lưu được credential vào vault', detail: 'Credential vault tạm thời không phản hồi nên nguồn chưa được tạo. Không có dữ liệu nào bị lưu; bạn có thể thử lại.', backStep: 4, backLabel: 'Quay về bước 5 · Kiểm tra lại'},
};
const GENERIC_ERROR: WizardError = {title: 'Không đăng ký được nguồn', detail: 'Management API từ chối hoặc không phản hồi. Kiểm tra lại cấu hình rồi thử lại; mã lỗi bên dưới giúp tra cứu trong Audit.', backStep: 4, backLabel: 'Quay về bước 5 · Kiểm tra lại'};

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
