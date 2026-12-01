// Thin typed client for the FastAPI backend. Cookies carry the session; the
// X-Requested-With header is required by the server on every mutation (CSRF guard).

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const init: RequestInit = {
    method,
    credentials: "same-origin",
    headers: { "X-Requested-With": "nirmaan" },
  };
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) {
    init.body = JSON.stringify(body);
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
  }
  const res = await fetch(path, init);
  if (!res.ok) {
    let message = `Request failed (${res.status}).`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") message = data.detail;
      else if (Array.isArray(data.detail)) message = data.detail.map((d: { msg: string }) => d.msg).join("; ");
    } catch {
      /* non-JSON error body */
    }
    // An expired session elsewhere returns the app to sign-in. Auth endpoints answer
    // 401 for a wrong password, which must not reset the app mid-login.
    if (res.status === 401 && !path.startsWith("/api/auth/")) window.dispatchEvent(new Event("nirmaan:signed-out"));
    throw new ApiError(res.status, message);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  del: <T>(path: string) => request<T>("DELETE", path),
};

/** Fetches a file and saves it with the server-provided filename. */
export async function download(path: string, fallbackName: string) {
  const res = await fetch(path, { credentials: "same-origin" });
  if (!res.ok) {
    let message = `Download failed (${res.status}).`;
    try {
      message = (await res.json()).detail ?? message;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, message);
  }
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = /filename\*=UTF-8''([^;]+)/.exec(disposition);
  const name = match ? decodeURIComponent(match[1]) : fallbackName;
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------------------------------------------------------------- types

export interface User {
  id: number;
  employee_id: string;
  email: string;
  full_name: string;
  role: "employee" | "director" | "admin";
  city: string | null;
  is_active: boolean;
  permissions: string[];
}

export interface Meta {
  company: { name: string; short_name: string; tagline: string };
  cities: { id: string; label: string }[];
  formats: { key: string; label: string; description: string; requires_vendor_upload: boolean }[];
}

export interface QuotationRow {
  id: number;
  quotation_number: string;
  quotation_format: string;
  city: string;
  subject: string | null;
  status: string;
  current_revision_number: number;
  customer_name: string | null;
  created_by_name: string | null;
  updated_at: string;
  version: number;
}

export interface Customer {
  id: number;
  company_name: string;
  contact_person?: string | null;
  email?: string | null;
  phone?: string | null;
  address?: string | null;
  city?: string | null;
  state?: string | null;
  pincode?: string | null;
  gstin?: string | null;
  notes?: string | null;
}

export interface Term {
  id: string;
  title: string;
  text: string;
  selected?: boolean;
  options?: string[];
}

export interface PricingItem {
  item_type: "pricing";
  sr_no?: number;
  item_name: string;
  description?: string;
  quantity: string;
  unit?: string;
  rate: string;
  tax_percent?: string;
  discount_percent?: string;
}

export type Snapshot = Record<string, unknown> & {
  subject?: string;
  date?: string;
  customer?: Partial<Customer> & { site_location?: string };
  pricing_items?: PricingItem[];
  commercial_terms?: Term[];
  agreement_terms?: Term[];
  signatory?: { name?: string; email?: string; designation?: string };
};

export interface VendorBlock {
  id: string;
  kind: string;
  title: string;
  text: string;
  locked?: boolean;
  level?: number | null;
  rows?: number | string[][] | null;
  editor_format?: { list?: string | null };
}

export interface QuotationView {
  quotation: QuotationRow & { customer_id: number | null; created_by: number };
  revision: { id: number; revision_number: number; created_at: string };
  revisions: { revision_number: number; created_at: string }[];
  customer: Customer | null;
  snapshot: Snapshot;
  items: Record<string, unknown>[];
  can_edit: boolean;
  is_latest: boolean;
  vendor: null | {
    source_file: string;
    method: string;
    warnings: string[];
    page_count: number;
    use_selected_blocks: boolean;
    confirmed: boolean;
    blocks: VendorBlock[];
    picked: VendorBlock[];
  };
}

export interface VendorUpload {
  token: string;
  source_file: string;
  method: string;
  warnings: string[];
  page_count: number;
  block_count: number;
  locked_count: number;
  blocks: VendorBlock[];
}

export const FORMAT_LABELS: Record<string, string> = {
  plant_equipment: "Plant & Equipment",
  miscellaneous: "Miscellaneous",
  commercial: "Commercial",
};

export const can = (user: User | null | undefined, permission: string) => !!user?.permissions.includes(permission);
