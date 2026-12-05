/**
 * API client — HTTP calls to FastAPI backend with cookie refresh and pagination.
 */
import {
  getAccessToken,
  setAccessToken,
  clearSession,
} from "./auth";
import type {
  PaginatedResponse,
  ListParams,
  User,
  UserRole,
  DashboardData,
  Trip,
  TripAggregate,
  Contractor,
  Adda,
  AddaManager,
  DumperOwner,
  Dumper,
  Driver,
  Material,
  MaterialSupplier,
  Contract,
  Payment,
  Measurement,
  RoyaltyRecord,
  FuelRecord,
  CommissionRecord,
  ReachingRecord,
  TripDocument,
  AuditLogEntry,
  SearchResultItem,
  ExportJob,
  BrandingSettings,
  DefaultSettings,
  ReportType,
  RateZone,
  MaterialRate,
  MarketplaceRequest,
  MarketplaceTimelineEntry,
  TransportOffer,
  OfferTrip,
  Bill,
  BillsSummary,
  BillType,
  AppNotification,
  FuelStation,
  FuelTransaction,
  DispatchLookup,
  MaterialLoading,
  ContractStatus,
  RoyaltyPaidBy,
} from "@/types";

export type { PaginatedResponse, ListParams };

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const API_PREFIX = `${API_BASE}/api/v1`;

let refreshPromise: Promise<string | null> | null = null;

function buildQuery(params?: ListParams | Record<string, string | number | undefined>): string {
  if (!params) return "";
  const entries = Object.entries(params).filter(
    ([, v]) => v !== undefined && v !== ""
  ) as [string, string][];
  const qs = new URLSearchParams(entries.map(([k, v]) => [k, String(v)])).toString();
  return qs ? `?${qs}` : "";
}

async function tryRefreshToken(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_PREFIX}/auth/refresh`, {
      method: "POST",
      credentials: "include",
    })
      .then(async (res) => {
        if (!res.ok) return null;
        const data = (await res.json()) as { access_token: string };
        setAccessToken(data.access_token);
        return data.access_token;
      })
      .catch(() => null)
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  retry = true
): Promise<T> {
  const token = getAccessToken();
  const headers: HeadersInit = {
    ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  const response = await fetch(`${API_PREFIX}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (response.status === 401 && retry && !path.startsWith("/auth/")) {
    const newToken = await tryRefreshToken();
    if (newToken) return request<T>(path, options, false);
    clearSession();
    if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
    throw new Error("Session expired");
  }

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const err = await response.json();
      detail =
        typeof err.detail === "string"
          ? err.detail
          : err.error?.message ?? JSON.stringify(err.detail ?? err);
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }

  if (response.status === 204) return undefined as unknown as T;
  return response.json();
}

function listRequest<T>(path: string, params?: ListParams) {
  return request<PaginatedResponse<T>>(`${path}${buildQuery(params)}`);
}

// ── Auth ─────────────────────────────────────────────────────────────────────

export const authApi = {
  login: (email: string, password: string) => {
    const body = new URLSearchParams({ username: email, password });
    return fetch(`${API_PREFIX}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: body.toString(),
      credentials: "include",
    }).then(async (res) => {
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(
          typeof err.detail === "string" ? err.detail : err.error?.message ?? "Login failed"
        );
      }
      return res.json() as Promise<{ access_token: string; token_type: string }>;
    });
  },
  register: (data: {
    full_name: string;
    company_name?: string;
    email?: string;
    phone?: string;
    password?: string;
    requested_role?: UserRole;
    details?: string;
    google_signup_token?: string;
  }) =>
    fetch(`${API_PREFIX}/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }).then(async (res) => {
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(
          typeof err.detail === "string" ? err.detail : err.error?.message ?? "Registration failed"
        );
      }
      return res.json() as Promise<{ message: string; verification_required?: boolean; email?: string }>;
    }),
  refresh: () =>
    fetch(`${API_PREFIX}/auth/refresh`, {
      method: "POST",
      credentials: "include",
    }).then(async (res) => {
      if (!res.ok) throw new Error("Refresh failed");
      return res.json() as Promise<{ access_token: string }>;
    }),
  logout: () =>
    fetch(`${API_PREFIX}/auth/logout`, {
      method: "POST",
      credentials: "include",
      headers: getAccessToken()
        ? { Authorization: `Bearer ${getAccessToken()}` }
        : {},
    }),
  me: () => request<User>("/auth/me"),
  config: () =>
    fetch(`${API_PREFIX}/auth/config`).then((r) =>
      r.ok ? (r.json() as Promise<{ google_client_id: string | null }>) : { google_client_id: null }
    ),
  google: (credential: string) =>
    fetch(`${API_PREFIX}/auth/google`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ credential }),
      credentials: "include",
    }).then(async (res) => {
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(
          typeof body.detail === "string" ? body.detail : body.error?.message ?? "Google sign-in failed"
        );
      }
      return body as {
        status: "ok" | "registration_required";
        access_token?: string;
        signup_token?: string;
        email?: string;
        full_name?: string;
      };
    }),
  verifyEmail: (email: string, code: string) =>
    request<{ message: string }>("/auth/verify-email", { method: "POST", body: JSON.stringify({ email, code }) }),
  resendCode: (email: string) =>
    request<{ message: string }>("/auth/resend-code", { method: "POST", body: JSON.stringify({ email }) }),
  forgotPassword: (email: string) =>
    request<{ message: string }>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  resetPassword: (token: string, new_password: string) =>
    request<void>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
    }),
};

// ── Dashboard (role-specific) ────────────────────────────────────────────────

export const dashboardApi = {
  get: () => request<DashboardData>("/dashboard/me"),
  getForRole: (_role?: UserRole) => request<DashboardData>("/dashboard/me"),
  exportExcel: () => downloadFile("/dashboard/export", "HDMC_dashboard.xlsx"),
};

/** Document links from local storage are API-relative; Cloudinary ones are absolute. */
export function fileUrl(url?: string | null): string | undefined {
  if (!url) return undefined;
  return url.startsWith("/") ? `${API_BASE}${url}` : url;
}

/** Fetch an authenticated file (e.g. an Excel export) and save it. Works in
 * the browser and in the Android app (MainActivity handles blob downloads). */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const send = (token: string | null) =>
    fetch(`${API_PREFIX}${path}`, {
      credentials: "include",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
  let res = await send(getAccessToken());
  if (res.status === 401) {
    const fresh = await tryRefreshToken();
    if (fresh) res = await send(fresh);
  }
  if (!res.ok) throw new Error(`Download failed (HTTP ${res.status})`);
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = match?.[1] ?? fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

// ── Trips ────────────────────────────────────────────────────────────────────

export const tripsApi = {
  list: (params?: ListParams) => listRequest<Trip>("/trips/", params),
  get: (id: string) => request<TripAggregate>(`/trips/${id}`),
  create: (data: Partial<Trip>) =>
    request<Trip>("/trips/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<Trip>) =>
    request<Trip>(`/trips/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  transition: (id: string, to_status: string, admin_override = false) =>
    request<Trip>(`/trips/${id}/transition`, {
      method: "POST",
      body: JSON.stringify({ to_status, admin_override }),
    }),
  cancel: (id: string) => request<void>(`/trips/${id}`, { method: "DELETE" }),
};

// ── Trip sub-resources ─────────────────────────────────────────────────────────

export const measurementsApi = {
  get: (tripId: string) => request<Measurement[]>(`/trips/${tripId}/measurement`),
  create: (tripId: string, data: Partial<Measurement>) =>
    request<Measurement>(`/trips/${tripId}/measurement`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  update: (id: string, data: Partial<Measurement>) =>
    request<Measurement>(`/measurements/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  verify: (id: string) =>
    request<Measurement>(`/measurements/${id}/verify`, { method: "POST" }),
};

export const royaltyApi = {
  get: (tripId: string) => request<RoyaltyRecord[]>(`/trips/${tripId}/royalty`),
  create: (tripId: string, data: Partial<RoyaltyRecord>) =>
    request<RoyaltyRecord>(`/trips/${tripId}/royalty`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  update: (id: string, data: Partial<RoyaltyRecord>) =>
    request<RoyaltyRecord>(`/royalties/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
};

export const fuelApi = {
  list: (tripId: string) => request<FuelRecord[]>(`/trips/${tripId}/fuel`),
  create: (tripId: string, data: Partial<FuelRecord>) =>
    request<FuelRecord>(`/trips/${tripId}/fuel`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  update: (id: string, data: Partial<FuelRecord>) =>
    request<FuelRecord>(`/fuel-records/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  /** The pump owner's check: fuel given as per the receipt. */
  confirm: (id: string) => request<FuelRecord>(`/fuel-records/${id}/confirm`, { method: "POST" }),
};

export const commissionApi = {
  get: (tripId: string) => request<CommissionRecord | null>(`/trips/${tripId}/commission`),
  upsert: (tripId: string, data: Partial<CommissionRecord>) =>
    request<CommissionRecord>(`/trips/${tripId}/commission`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
};

export const reachingApi = {
  get: (tripId: string) => request<ReachingRecord | null>(`/trips/${tripId}/reaching`),
  create: (tripId: string, data: Partial<ReachingRecord>) =>
    request<ReachingRecord>(`/trips/${tripId}/reaching`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  update: (id: string, data: Partial<ReachingRecord>) =>
    request<ReachingRecord>(`/reachings/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  /** The contractor's two checks at site: material OK, weight complete. */
  deliveryCheck: (tripId: string, data: { material_ok: boolean; weight_ok: boolean; remarks?: string }) =>
    request<ReachingRecord>(`/trips/${tripId}/delivery-check`, { method: "POST", body: JSON.stringify(data) }),
};

export const documentsApi = {
  list: (tripId: string) => request<TripDocument[]>(`/trips/${tripId}/documents`),
  upload: (tripId: string, file: File, document_type: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("document_type", document_type);
    return request<TripDocument>(`/trips/${tripId}/documents`, {
      method: "POST",
      body: form,
    });
  },
  delete: (id: string) => request<void>(`/documents/${id}`, { method: "DELETE" }),
  listAll: (params?: ListParams & { document_type?: string; trip_id?: string }) =>
    listRequest<TripDocument>("/documents", params),
  get: (id: string) => request<TripDocument>(`/documents/${id}`),
  attachReceipt: (recordType: "fuel" | "royalty" | "material-loading" | "payment", recordId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<TripDocument>(`/records/${recordType}/${recordId}/receipt`, { method: "POST", body: form });
  },
};

// ── CRUD entities ──────────────────────────────────────────────────────────────

export const contractorsApi = {
  list: (params?: ListParams) => listRequest<Contractor>("/contractors/", params),
  get: (id: string) => request<Contractor>(`/contractors/${id}`),
  create: (data: Partial<Contractor>) =>
    request<Contractor>("/contractors/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<Contractor>) =>
    request<Contractor>(`/contractors/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/contractors/${id}`, { method: "DELETE" }),
};

export const addasApi = {
  list: (params?: ListParams) => listRequest<Adda>("/addas/", params),
  get: (id: string) => request<Adda>(`/addas/${id}`),
  create: (data: Partial<Adda>) =>
    request<Adda>("/addas/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<Adda>) =>
    request<Adda>(`/addas/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/addas/${id}`, { method: "DELETE" }),
  listManagers: () => request<AddaManager[]>("/addas/managers/all"),
};

export const dumperOwnersApi = {
  list: (params?: ListParams) => listRequest<DumperOwner>("/dumper-owners/", params),
  get: (id: string) => request<DumperOwner>(`/dumper-owners/${id}`),
  create: (data: Partial<DumperOwner>) =>
    request<DumperOwner>("/dumper-owners/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<DumperOwner>) =>
    request<DumperOwner>(`/dumper-owners/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/dumper-owners/${id}`, { method: "DELETE" }),
};

export const dumpersApi = {
  list: (params?: ListParams) => listRequest<Dumper>("/dumpers/", params),
  get: (id: string) => request<Dumper>(`/dumpers/${id}`),
  create: (data: Partial<Dumper>) =>
    request<Dumper>("/dumpers/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<Dumper>) =>
    request<Dumper>(`/dumpers/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/dumpers/${id}`, { method: "DELETE" }),
};

export const driversApi = {
  list: (params?: ListParams) => listRequest<Driver>("/drivers/", params),
  get: (id: string) => request<Driver>(`/drivers/${id}`),
  create: (data: Partial<Driver>) =>
    request<Driver>("/drivers/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<Driver>) =>
    request<Driver>(`/drivers/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/drivers/${id}`, { method: "DELETE" }),
};

export const materialsApi = {
  list: (params?: ListParams) => listRequest<Material>("/materials/", params),
  get: (id: string) => request<Material>(`/materials/${id}`),
  create: (data: Partial<Material>) =>
    request<Material>("/materials/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<Material>) =>
    request<Material>(`/materials/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/materials/${id}`, { method: "DELETE" }),
};

export const suppliersApi = {
  list: (params?: ListParams) => listRequest<MaterialSupplier>("/suppliers/", params),
  get: (id: string) => request<MaterialSupplier>(`/suppliers/${id}`),
  create: (data: Partial<MaterialSupplier>) =>
    request<MaterialSupplier>("/suppliers/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<MaterialSupplier>) =>
    request<MaterialSupplier>(`/suppliers/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/suppliers/${id}`, { method: "DELETE" }),
};

export type ContractRequestInput = {
  project_name: string;
  material_id?: string;
  loading_point?: string;
  destination: string;
  quantity?: number;
  quantity_unit?: string;
  required_dumpers: number;
  royalty_payer: RoyaltyPaidBy;
  start_date?: string;
  end_date?: string;
  notes?: string;
  save_as_draft?: boolean;
};

export type ContractReviewAction = "START_REVIEW" | "APPROVE" | "REJECT" | "REQUEST_CLARIFICATION";

export const contractsApi = {
  list: (params?: ListParams & { status?: ContractStatus | "" }) => listRequest<Contract>("/contracts/", params),
  get: (id: string) => request<Contract>(`/contracts/${id}`),
  create: (data: Partial<Contract>) =>
    request<Contract>("/contracts/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<Contract>) =>
    request<Contract>(`/contracts/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  submitRequest: (data: ContractRequestInput) =>
    request<Contract>("/contracts/request", { method: "POST", body: JSON.stringify(data) }),
  submit: (id: string) => request<Contract>(`/contracts/${id}/submit`, { method: "POST" }),
  cancel: (id: string) => request<Contract>(`/contracts/${id}/cancel`, { method: "POST" }),
  review: (
    id: string,
    data: { action: ContractReviewAction; note?: string; fare_per_trip?: number; royalty_payer?: RoyaltyPaidBy; supplier_id?: string; admin_notes?: string }
  ) => request<Contract>(`/contracts/${id}/review`, { method: "POST", body: JSON.stringify(data) }),
  /** Contractor ticks "I have paid"; Jeevay Rana Brothers ticks "payment received". */
  confirmPayment: (id: string, confirmed: boolean) =>
    request<Contract>(`/contracts/${id}/payment-confirm`, { method: "POST", body: JSON.stringify({ confirmed }) }),
  exportExcel: () => downloadFile("/contracts/export", "HDMC_contracts.xlsx"),
  history: (id: string) =>
    request<{ id: string; action: string; old_value?: unknown; new_value?: unknown; description?: string; user_name?: string; created_at: string }[]>(
      `/contracts/${id}/history`
    ),
};

export type OfferInput = {
  rate: number;
  rate_unit: "PER_DUMPER" | "PER_TON";
  required_dumpers: number;
  material_id?: string;
  supplier_id?: string;
  fuel_station_id?: string;
  loading_point?: string;
  destination?: string;
  quantity?: number;
  quantity_unit?: string;
  commission_type?: "FIXED_AMOUNT" | "PERCENTAGE";
  commission_amount?: number;
  commission_rate?: number;
  distance_km?: number;
  fuel_limit_liters?: number;
  expected_loading_date?: string;
  expires_at?: string;
  terms?: string;
  adda_ids: string[];
  dumper_owner_ids: string[];
};

export const offersApi = {
  list: (params?: ListParams & { status?: string; contract_id?: string; response?: string }) =>
    listRequest<TransportOffer>("/offers", params),
  get: (id: string) => request<TransportOffer>(`/offers/${id}`),
  publish: (contractId: string, data: OfferInput) =>
    request<TransportOffer>(`/contracts/${contractId}/offers`, { method: "POST", body: JSON.stringify(data) }),
  addRecipients: (id: string, data: { adda_ids: string[]; dumper_owner_ids: string[] }) =>
    request<TransportOffer>(`/offers/${id}/recipients`, { method: "POST", body: JSON.stringify(data) }),
  respond: (id: string, data: { action: "ACCEPT" | "DECLINE"; dumpers_offered?: number; note?: string }) =>
    request<TransportOffer>(`/offers/${id}/respond`, { method: "POST", body: JSON.stringify(data) }),
  confirm: (id: string, recipientId: string, dumpers: number) =>
    request<TransportOffer>(`/offers/${id}/recipients/${recipientId}/confirm`, {
      method: "POST",
      body: JSON.stringify({ dumpers }),
    }),
  release: (id: string, recipientId: string) =>
    request<TransportOffer>(`/offers/${id}/recipients/${recipientId}/release`, { method: "POST" }),
  close: (id: string) => request<TransportOffer>(`/offers/${id}/close`, { method: "POST" }),
  cancel: (id: string) => request<TransportOffer>(`/offers/${id}/cancel`, { method: "POST" }),
  assign: (id: string, recipientId: string, assignments: { dumper_id: string; driver_id?: string }[]) =>
    request<{ offer: TransportOffer; trips: OfferTrip[] }>(`/offers/${id}/recipients/${recipientId}/assign`, {
      method: "POST",
      body: JSON.stringify({ assignments }),
    }),
  trips: (id: string) => request<OfferTrip[]>(`/offers/${id}/trips`),
};

export const billsApi = {
  list: (params?: { bill_type?: BillType | ""; status?: string; date_from?: string; date_to?: string }) =>
    request<{ summary: BillsSummary; items: Bill[]; total: number }>(`/bills${buildQuery(params)}`),
  markPaid: (data: { bill_type: BillType; ref_id: string; paid: boolean; reference_number?: string; payment_method?: string }) =>
    request<{ ok: boolean }>("/bills/mark-paid", { method: "POST", body: JSON.stringify(data) }),
};

export const notificationsApi = {
  list: (limit = 30) => request<{ unread_count: number; items: AppNotification[] }>(`/notifications?limit=${limit}`),
  markRead: (id: string) => request<void>(`/notifications/${id}/read`, { method: "POST" }),
  markAllRead: () => request<void>("/notifications/read-all", { method: "POST" }),
};

export type ChatMsg = { role: "user" | "assistant"; content: string };
export const assistantApi = {
  status: () => request<{ enabled: boolean }>("/assistant/status"),
  chat: (messages: ChatMsg[]) =>
    request<{ reply: string }>("/assistant/chat", { method: "POST", body: JSON.stringify({ messages }) }),
};

export const liveApi = {
  status: () => request<{ version: string; unread_count: number }>("/live"),
};

export const fuelStationsApi = {
  list: (params?: ListParams) => listRequest<FuelStation>("/fuel-stations", params),
  create: (data: Partial<FuelStation>) =>
    request<FuelStation>("/fuel-stations", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<FuelStation>) =>
    request<FuelStation>(`/fuel-stations/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/fuel-stations/${id}`, { method: "DELETE" }),
  lookup: (code: string) => request<DispatchLookup>(`/fuel-station/lookup${buildQuery({ code })}`),
  record: (data: {
    dispatch_code?: string;
    trip_id?: string;
    fuel_liters: number;
    fuel_amount: number;
    fuel_date?: string;
    receipt_number?: string;
    notes?: string;
    fuel_station_id?: string;
  }) => request<FuelTransaction>("/fuel-station/transactions", { method: "POST", body: JSON.stringify(data) }),
  transactions: (params?: ListParams & { payment_status?: string; fuel_station_id?: string }) =>
    listRequest<FuelTransaction>("/fuel-station/transactions", params),
};

export const materialLoadingsApi = {
  lookup: (code: string) => request<DispatchLookup>(`/material-loadings/lookup${buildQuery({ code })}`),
  record: (data: {
    dispatch_code?: string;
    trip_id?: string;
    quantity?: number;
    quantity_unit?: string;
    amount?: number;
    payer?: RoyaltyPaidBy;
    receipt_number?: string;
    loading_date?: string;
    notes?: string;
  }) => request<MaterialLoading>("/material-loadings", { method: "POST", body: JSON.stringify(data) }),
  list: (params?: ListParams & { trip_id?: string }) => listRequest<MaterialLoading>("/material-loadings", params),
  /** The material source's check: loaded as per the receipt. */
  confirm: (id: string) => request<MaterialLoading>(`/material-loadings/${id}/confirm`, { method: "POST" }),
  update: (id: string, data: { quantity?: number; quantity_unit?: string; amount?: number; deduct_from_fare?: boolean; receipt_number?: string; notes?: string }) =>
    request<MaterialLoading>(`/material-loadings/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
};

export const paymentsApi = {
  list: (params?: ListParams) => listRequest<Payment>("/payments", params),
  listForTrip: (tripId: string) => request<Payment[]>(`/trips/${tripId}/payments`),
  create: (tripId: string, data: Partial<Payment>, idempotencyKey?: string) =>
    request<Payment>(`/trips/${tripId}/payments`, {
      method: "POST",
      body: JSON.stringify(data),
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {},
    }),
  update: (id: string, data: Partial<Payment>) =>
    request<Payment>(`/payments/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/payments/${id}`, { method: "DELETE" }),
};

export type ApproveUserInput = {
  role: UserRole;
  create_new?: boolean;
  new_name?: string;
  new_location?: string;
  contractor_id?: string;
  adda_id?: string;
  dumper_owner_id?: string;
  driver_id?: string;
  supplier_id?: string;
  supplier_type?: string;
  fuel_station_id?: string;
};

export const usersApi = {
  list: (params?: ListParams & { approval_status?: string; role?: string }) => listRequest<User>("/users/", params),
  approve: (id: string, data: ApproveUserInput) =>
    request<User>(`/users/${id}/approve`, { method: "POST", body: JSON.stringify(data) }),
  reject: (id: string, reason: string) =>
    request<User>(`/users/${id}/reject`, { method: "POST", body: JSON.stringify({ reason }) }),
  create: (data: {
    email: string;
    password: string;
    full_name: string;
    role: string;
    phone?: string;
  }) => request<User>("/users/", { method: "POST", body: JSON.stringify(data) }),
  update: (id: string, data: Partial<User & { password?: string }>) =>
    request<User>(`/users/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  changePassword: (current_password: string, new_password: string) =>
    request<{ access_token: string }>("/users/me/change-password", { method: "POST", body: JSON.stringify({ current_password, new_password }) }),
  updateMe: (data: Partial<User & { password?: string; current_password?: string }>) =>
    request<User>("/users/me", { method: "PATCH", body: JSON.stringify(data) }),
};

// ── Search ───────────────────────────────────────────────────────────────────

export const searchApi = {
  query: (q: string) =>
    request<{ results: SearchResultItem[] }>(`/search${buildQuery({ q })}`),
};

// ── Reports ──────────────────────────────────────────────────────────────────

export const reportsApi = {
  types: () => request<{ types: ReportType[] }>("/reports/types"),
  preview: (reportType: ReportType, params?: ListParams) =>
    request<Record<string, unknown>>(`/reports/${reportType}${buildQuery(params)}`),
  export: (reportType: ReportType, params?: ListParams) =>
    request<ExportJob>(`/reports/${reportType}/export${buildQuery(params)}`, {
      method: "POST",
    }),
  jobStatus: (jobId: string) => request<ExportJob>(`/reports/export-jobs/${jobId}`),
};

// ── Settings & Audit ─────────────────────────────────────────────────────────

export const settingsApi = {
  getBranding: () => request<BrandingSettings>("/settings/branding"),
  updateBranding: (data: BrandingSettings) =>
    request<BrandingSettings>("/settings/branding", {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  getDefaults: () => request<DefaultSettings>("/settings/defaults"),
  updateDefaults: (data: DefaultSettings) =>
    request<DefaultSettings>("/settings/defaults", {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
};

export const auditApi = {
  list: (params?: ListParams & { entity?: string; entity_id?: string }) =>
    listRequest<AuditLogEntry>("/audit-logs", params),
};

export const marketplaceApi = {
  zones: {
    list: () => request<RateZone[]>("/marketplace/zones"),
    create: (data: Partial<RateZone>) =>
      request<RateZone>("/marketplace/zones", { method: "POST", body: JSON.stringify(data) }),
    update: (id: string, data: Partial<RateZone>) =>
      request<RateZone>(`/marketplace/zones/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
    delete: (id: string) => request<void>(`/marketplace/zones/${id}`, { method: "DELETE" }),
  },
  rates: {
    list: () => request<MaterialRate[]>("/marketplace/rates"),
    bulkUpsert: (rates: { material_id: string; zone_id: string; rate: number; unit?: string }[]) =>
      request<MaterialRate[]>("/marketplace/rates/bulk", {
        method: "PUT",
        body: JSON.stringify({ rates }),
      }),
  },
  requests: {
    list: (params?: ListParams & { status?: string }) =>
      listRequest<MarketplaceRequest>("/marketplace/requests", params),
    get: (id: string) => request<MarketplaceRequest>(`/marketplace/requests/${id}`),
    timeline: (id: string) => request<MarketplaceTimelineEntry[]>(`/marketplace/requests/${id}/timeline`),
    create: (data: { material_id: string; zone_id: string; quantity: number; notes?: string }) =>
      request<MarketplaceRequest>("/marketplace/requests", { method: "POST", body: JSON.stringify(data) }),
    approve: (id: string) =>
      request<MarketplaceRequest>(`/marketplace/requests/${id}/approve`, { method: "PATCH" }),
    reject: (id: string, rejection_reason: string) =>
      request<MarketplaceRequest>(`/marketplace/requests/${id}/reject`, {
        method: "PATCH",
        body: JSON.stringify({ rejection_reason }),
      }),
    accept: (id: string) =>
      request<MarketplaceRequest>(`/marketplace/requests/${id}/accept`, { method: "POST" }),
    fulfill: (id: string) =>
      request<MarketplaceRequest>(`/marketplace/requests/${id}/fulfill`, { method: "PATCH" }),
    cancel: (id: string) =>
      request<MarketplaceRequest>(`/marketplace/requests/${id}/cancel`, { method: "PATCH" }),
  },
};

/** Unwrap paginated or legacy array responses */
export function unwrapList<T>(data: PaginatedResponse<T> | T[]): T[] {
  return Array.isArray(data) ? data : data.items ?? [];
}

export function unwrapTotal<T>(data: PaginatedResponse<T> | T[]): number {
  return Array.isArray(data) ? data.length : data.total ?? data.items?.length ?? 0;
}
