/**
 * Jeevay Rana Brothers — Shared TypeScript types matching FastAPI Pydantic schemas.
 */

// ── Enums ────────────────────────────────────────────────────────────────────

export type UserRole =
  | "SUPER_ADMIN"
  | "ADDA_MANAGER"
  | "CONTRACTOR"
  | "DUMPER_OWNER"
  | "DRIVER"
  | "MATERIAL_PROVIDER"
  | "FUEL_PROVIDER";

export const UserRole = {
  SUPER_ADMIN: "SUPER_ADMIN" as UserRole,
  ADDA_MANAGER: "ADDA_MANAGER" as UserRole,
  CONTRACTOR: "CONTRACTOR" as UserRole,
  DUMPER_OWNER: "DUMPER_OWNER" as UserRole,
  DRIVER: "DRIVER" as UserRole,
  MATERIAL_PROVIDER: "MATERIAL_PROVIDER" as UserRole,
  FUEL_PROVIDER: "FUEL_PROVIDER" as UserRole,
};

export const ROLE_LABELS: Record<UserRole, string> = {
  SUPER_ADMIN: "Jeevay Rana Brothers Administrator",
  ADDA_MANAGER: "Adda Manager",
  CONTRACTOR: "Contractor",
  DUMPER_OWNER: "Dumper Owner",
  DRIVER: "Driver",
  MATERIAL_PROVIDER: "Material Provider",
  FUEL_PROVIDER: "Fuel Provider (Pump)",
};

export type ApprovalStatus = "PENDING" | "APPROVED" | "REJECTED";

export type TripStatus =
  | "DRAFT"
  | "ASSIGNED"
  | "BUILTY_ISSUED"
  | "LOADING"
  | "LOADED"
  | "ON_ROUTE"
  | "REACHED"
  | "MEASUREMENT_VERIFIED"
  | "PAYMENT_PENDING"
  | "PAID"
  | "COMPLETED"
  | "CANCELLED";

export type PaymentStatus = "PENDING" | "PARTIAL" | "PAID";
export type ReachingStatus = "PENDING" | "REACHED" | "VERIFIED" | "REJECTED";
export type RoyaltyStatus = "PENDING" | "PAID" | "NOT_APPLICABLE";
export type RoyaltyPaidBy = "HDMC" | "CONTRACTOR" | "ADDA_MANAGER";
export type RoyaltyType = "PER_DUMPER" | "PER_TON" | "FIXED" | "CUSTOM" | "NONE";

export type ContractorStatus = "ACTIVE" | "INACTIVE";
export type AddaStatus = "ACTIVE" | "INACTIVE";
export type DumperOwnerStatus = "ACTIVE" | "INACTIVE";
export type DumperStatus =
  | "AVAILABLE"
  | "ASSIGNED"
  | "LOADING"
  | "ON_ROUTE"
  | "DELIVERED"
  | "MAINTENANCE"
  | "INACTIVE";
export type DriverStatus = "AVAILABLE" | "ON_TRIP" | "INACTIVE";
export type ContractStatus =
  | "DRAFT"
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "CLARIFICATION_REQUESTED"
  | "APPROVED"
  | "REJECTED"
  | "PUBLISHED"
  | "ASSIGNED"
  | "IN_PROGRESS"
  | "ACTIVE"
  | "COMPLETED"
  | "SUSPENDED"
  | "CANCELLED";
export type SupplierType = "SAND_SUPPLIER" | "CRUSH_PLANT" | "BOULDER_SUPPLIER" | "BRICK_PLANT" | "SOIL_SUPPLIER" | "OTHER";
export type PaymentMethod = "CASH" | "BANK_TRANSFER" | "CHEQUE" | "OTHER";
export type PartyType = "DUMPER_OWNER" | "ADDA_MANAGER" | "CONTRACTOR" | "FUEL_PROVIDER" | "MATERIAL_PROVIDER" | "OTHER";
export type DocumentType =
  | "BUILTY"
  | "WEIGHBRIDGE"
  | "ROYALTY_RECEIPT"
  | "FUEL_RECEIPT"
  | "REACHING_RECEIPT"
  | "PAYMENT_RECEIPT"
  | "MATERIAL_RECEIPT"
  | "OTHER";

export type ReportType =
  | "daily-trips"
  | "monthly-trips"
  | "contractor"
  | "adda"
  | "dumper-owner-statement"
  | "dumper-performance"
  | "royalty"
  | "fuel"
  | "commission"
  | "payment"
  | "outstanding-payments"
  | "material-wise"
  | "project-wise"
  | "complete-financial";

// ── Entities ─────────────────────────────────────────────────────────────────

export interface ProfileLink {
  type: "CONTRACTOR" | "ADDA" | "DUMPER_OWNER" | "DRIVER" | "MATERIAL_SUPPLIER" | "FUEL_STATION";
  id: string;
  name: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  phone?: string;
  role: UserRole;
  is_active: boolean;
  created_at?: string;
  approval_status?: ApprovalStatus;
  requested_role?: UserRole | null;
  organization_name?: string | null;
  request_details?: string | null;
  rejection_reason?: string | null;
  last_login_at?: string | null;
  email_verified_at?: string | null;
  profile?: ProfileLink | null;
}

export interface Contractor {
  id: string;
  name: string;
  contact_person?: string;
  phone?: string;
  email?: string;
  address?: string;
  ntn?: string;
  status: ContractorStatus;
  notes?: string;
  user_id?: string;
}

export interface Adda {
  id: string;
  name: string;
  location?: string;
  contact_person?: string;
  phone?: string;
  email?: string;
  status: AddaStatus;
  notes?: string;
}

export interface AddaManager {
  id: string;
  adda_id: string;
  name: string;
  phone?: string;
  is_primary: boolean;
  is_active: boolean;
  user_id?: string;
  adda?: Adda;
}

export interface DumperOwner {
  id: string;
  name: string;
  contact_person?: string;
  phone?: string;
  email?: string;
  address?: string;
  cnic?: string;
  status: DumperOwnerStatus;
  notes?: string;
  user_id?: string;
}

export interface Dumper {
  id: string;
  vehicle_number: string;
  owner_id: string;
  driver_id?: string;
  adda_id?: string;
  capacity_tons?: number;
  vehicle_type?: string;
  model?: string;
  registration_number?: string;
  registration_expiry?: string;
  status: DumperStatus;
  current_location?: string;
  is_active: boolean;
  notes?: string;
  owner_name?: string;
}

export interface Driver {
  id: string;
  owner_id: string;
  name: string;
  phone?: string;
  cnic?: string;
  license_number?: string;
  license_expiry?: string;
  status: DriverStatus;
  is_active: boolean;
  notes?: string;
  owner_name?: string;
}

export interface Material {
  id: string;
  name: string;
  description?: string;
  royalty_type: RoyaltyType;
  royalty_rate?: number;
  unit: string;
  is_active: boolean;
}

export interface MaterialSupplier {
  id: string;
  name: string;
  supplier_type: SupplierType;
  contact_person?: string;
  phone?: string;
  email?: string;
  address?: string;
  location?: string;
  status: string;
  notes?: string;
  user_id?: string;
}

export interface FuelStation {
  id: string;
  name: string;
  location?: string;
  contact_person?: string;
  phone?: string;
  email?: string;
  is_active: boolean;
  notes?: string;
  user_id?: string;
}

export interface Contract {
  id: string;
  contract_number: string;
  contractor_id: string;
  adda_id?: string;
  project_name: string;
  material_id?: string;
  supplier_id?: string;
  loading_point?: string;
  destination?: string;
  quantity?: number;
  quantity_unit?: string;
  required_dumpers?: number;
  fare_per_trip?: number;
  royalty_payer?: RoyaltyPaidBy | null;
  start_date?: string;
  end_date?: string;
  status: ContractStatus;
  notes?: string;
  contractor_name?: string;
  adda_name?: string;
  material_name?: string;
  supplier_name?: string;
  admin_notes?: string | null;
  review_note?: string | null;
  submitted_at?: string | null;
  reviewed_at?: string | null;
  created_at?: string;
  offer_count?: number;
  allocated_dumpers?: number;
  trip_count?: number;
  completed_trips?: number;
  deal_value?: number | null;
  delivered_trips?: number;
  amount_due?: number;
  amount_received?: number;
  outstanding?: number;
  contractor_payment_status?: PaymentStatus | null;
  contractor_paid_confirmed_at?: string | null;
  admin_received_confirmed_at?: string | null;
}

export interface Trip {
  id: string;
  trip_number: string;
  builty_number?: string;
  trip_date: string;
  contractor_id?: string;
  contract_id?: string;
  adda_id?: string;
  adda_manager_id?: string;
  dumper_owner_id?: string;
  dumper_id?: string;
  driver_id?: string;
  material_id?: string;
  supplier_id?: string;
  loading_point?: string;
  destination?: string;
  gross_weight_kg?: number;
  tare_weight_kg?: number;
  net_weight_kg?: number;
  net_tons?: number;
  gross_fare?: number;
  royalty_amount?: number;
  royalty_paid_by?: RoyaltyPaidBy;
  royalty_status: RoyaltyStatus;
  fuel_amount?: number;
  commission_amount?: number;
  royalty_deducted?: number;
  material_deducted?: number;
  net_dumper_payment?: number;
  reaching_status: ReachingStatus;
  payment_status: PaymentStatus;
  trip_status: TripStatus;
  notes?: string;
  contractor_name?: string;
  adda_name?: string;
  dumper_owner_name?: string;
  vehicle_number?: string;
  driver_name?: string;
  material_name?: string;
  supplier_name?: string;
  offer_id?: string;
  offer_recipient_id?: string;
  offer_number?: string;
  dispatch_code?: string;
  fuel_station_id?: string;
  fuel_station_name?: string;
  fuel_limit_liters?: number;
  fare_rate?: number;
  fare_rate_unit?: string;
}

export interface Measurement {
  id: string;
  trip_id: string;
  builty_number?: string;
  vehicle_number?: string;
  gross_weight_kg?: number;
  tare_weight_kg?: number;
  net_weight_kg?: number;
  net_tons?: number;
  measurement_date?: string;
  weighbridge_name?: string;
  receipt_number?: string;
  verification_status?: "PENDING" | "VERIFIED" | "REJECTED";
  verified_at?: string;
  notes?: string;
}

export interface RoyaltyRecord {
  id: string;
  trip_id: string;
  amount: number;
  supplier_id?: string;
  document_id?: string;
  rate?: number;
  royalty_type?: string;
  paid_by?: RoyaltyPaidBy;
  status: RoyaltyStatus;
  receipt_number?: string;
  payment_date?: string;
  deduct_from_fare?: boolean;
  notes?: string;
}

export type FuelProvider = "ADDA_MANAGER" | "FUEL_STATION" | "OTHER";
export type FuelPayer = "HDMC" | "DUMPER_OWNER" | "ADDA_MANAGER";

export interface FuelRecord {
  id: string;
  trip_id: string;
  fuel_amount: number;
  fuel_liters?: number;
  fuel_provider: FuelProvider;
  fuel_station_id?: string;
  fuel_unit?: string;
  payer?: FuelPayer;
  payment_status?: PaymentStatus;
  paid_amount?: number;
  fuel_date?: string;
  receipt_number?: string;
  deduct_from_fare: boolean;
  document_id?: string;
  notes?: string;
  confirmed?: boolean;
  confirmed_at?: string | null;
}

export interface FuelTransaction {
  id: string;
  trip_id: string;
  trip_number?: string;
  dispatch_code?: string;
  vehicle_number?: string;
  fuel_station_id?: string;
  fuel_station_name?: string;
  fuel_liters?: number;
  fuel_unit: string;
  fuel_amount: number;
  fuel_date?: string;
  receipt_number?: string;
  payer: FuelPayer;
  deduct_from_fare: boolean;
  confirmed?: boolean;
  payment_status: PaymentStatus;
  paid_amount: number;
  document_id?: string;
  notes?: string;
}

export interface DispatchLookup {
  trip_id: string;
  trip_number: string;
  dispatch_code?: string;
  trip_date: string;
  vehicle_number?: string;
  driver_name?: string;
  loading_point?: string;
  destination?: string;
  material_name?: string;
  trip_status: TripStatus;
  fuel_limit_liters?: number | null;
  liters_already_given?: number;
  already_loaded?: boolean;
}

export interface MaterialLoading {
  id: string;
  trip_id: string;
  trip_number?: string;
  dispatch_code?: string;
  vehicle_number?: string;
  supplier_id?: string;
  supplier_name?: string;
  material_name?: string;
  quantity?: number;
  quantity_unit?: string;
  amount?: number | null;
  payer: RoyaltyPaidBy;
  deduct_from_fare?: boolean;
  confirmed?: boolean;
  payment_status: PaymentStatus;
  paid_amount: number;
  receipt_number?: string;
  loading_date?: string;
  document_id?: string;
  notes?: string;
}

export type CommissionType = "FIXED_AMOUNT" | "PERCENTAGE";

export interface CommissionRecord {
  id: string;
  trip_id: string;
  gross_fare: number;
  commission_type: CommissionType;
  commission_amount: number;
  commission_rate?: number;
  net_fare: number;
  notes?: string;
}

export interface ReachingRecord {
  id: string;
  trip_id: string;
  destination?: string;
  arrival_date?: string;
  arrival_time?: string;
  receiver_name?: string;
  receiver_phone?: string;
  received_quantity_tons?: number;
  status: ReachingStatus;
  reached_at?: string;
  verified_at?: string;
  notes?: string;
  material_ok?: boolean | null;
  weight_ok?: boolean | null;
  contractor_remarks?: string | null;
  contractor_confirmed_at?: string | null;
}

export interface BuiltyRecord {
  id: string;
  trip_id: string;
  builty_number?: string;
  issued_at?: string;
  notes?: string;
}

export interface TripDocument {
  id: string;
  trip_id: string;
  trip_number?: string;
  document_type: DocumentType;
  file_name?: string;
  original_filename?: string;
  file_type?: string;
  description?: string;
  created_at?: string;
  download_url?: string;
  uploaded_at?: string;
}

export interface TripAggregate extends Trip {
  material_loadings?: MaterialLoading[];
  measurements?: Measurement[];
  royalties?: RoyaltyRecord[];
  fuel_records?: FuelRecord[];
  commissions?: CommissionRecord[];
  reachings?: ReachingRecord[];
  payments?: Payment[];
  documents?: TripDocument[];
  builty?: BuiltyRecord | null;
  audit_trail?: AuditLogEntry[];
  checks?: TripCheck[];
}

/** The sign-offs before a dumper is settled. */
export interface TripCheck {
  key: "contract" | "fuel" | "material" | "delivery";
  state: "ok" | "pending" | "none" | "problem";
  detail?: string | null;
  confirmed?: number;
  total?: number;
  material_ok?: boolean | null;
  weight_ok?: boolean | null;
  remarks?: string | null;
}

export interface Payment {
  id: string;
  trip_id: string;
  trip_number?: string;
  party_name?: string;
  party_type: PartyType | string;
  party_id?: string;
  gross_amount?: number;
  deductions?: number;
  net_amount?: number;
  paid_amount?: number;
  amount?: number;
  remaining_amount?: number;
  payment_date?: string;
  payment_method?: PaymentMethod | string;
  reference_number?: string;
  reference?: string;
  status: PaymentStatus;
  notes?: string;
}

export interface AuditLogEntry {
  id: string;
  user_id?: string;
  user_name?: string;
  action: string;
  entity: string;
  entity_id?: string;
  old_value?: unknown;
  new_value?: unknown;
  description?: string;
  created_at: string;
}

export type MarketplaceRequestStatus =
  | "PENDING_ADMIN"
  | "ADMIN_APPROVED"
  | "ADMIN_REJECTED"
  | "LOCKED"
  | "FULFILLED"
  | "CANCELLED";

export interface RateZone {
  id: string;
  name: string;
  is_active: boolean;
}

export interface MaterialRate {
  id: string;
  material_id: string;
  material_name?: string;
  zone_id: string;
  zone_name?: string;
  rate: number;
  unit: string;
  is_active: boolean;
}

export interface MarketplaceRequest {
  id: string;
  request_number: string;
  contractor_id: string;
  contractor_name?: string;
  material_id: string;
  material_name?: string;
  zone_id: string;
  zone_name?: string;
  quantity: number;
  unit: string;
  rate_snapshot: number;
  total_amount: number;
  status: MarketplaceRequestStatus;
  notes?: string;
  rejection_reason?: string;
  locked_by_type?: "ADDA" | "DUMPER_OWNER";
  locked_by_name?: string;
  locked_at?: string;
  reviewed_by_name?: string;
  reviewed_at?: string;
  created_at: string;
}

export interface MarketplaceTimelineEntry {
  id: string;
  user_name?: string;
  action: string;
  old_value?: unknown;
  new_value?: unknown;
  description?: string;
  created_at: string;
}

export interface SearchResultItem {
  type: "trip" | "contractor" | "dumper_owner" | "dumper" | "builty";
  id: string;
  label: string;
  href?: string;
}

export interface ExportJob {
  job_id?: string;
  status: string;
  download_url?: string;
}

export interface BrandingSettings {
  company_name: string;
  logo_url?: string | null;
}

export interface DefaultSettings {
  default_commission_type: string;
  default_royalty_paid_by: string;
}

// ── Dashboard ────────────────────────────────────────────────────────────────

export interface DashboardStats {
  total_contractors: number;
  total_addas: number;
  total_dumper_owners: number;
  total_dumpers: number;
  total_drivers: number;
  total_contracts: number;
  total_trips: number;
  trips_today: number;
  active_trips: number;
  completed_trips: number;
  pending_trips: number;
  cancelled_trips: number;
  payment_pending_trips: number;
  total_gross_fare: number;
  total_commission: number;
  total_fuel: number;
  total_royalty: number;
  total_net_payments: number;
  pending_payments_amount: number;
  paid_amount: number;
  receivable_outstanding: number;
  total_material_providers: number;
  total_fuel_providers: number;
  pending_access_requests: number;
  new_contracts: number;
  pending_contract_reviews: number;
  active_offers: number;
  accepted_offers: number;
  unfilled_dumpers: number;
  unpaid_bills: number;
  offers_received: number;
  offers_pending_response: number;
  offers_accepted: number;
  offers_declined: number;
  offers_confirmed: number;
  available_dumpers: number;
  busy_dumpers: number;
  open_contracts: number;
  fuel_transactions: number;
  fuel_liters: number;
  fuel_amount: number;
  material_loadings: number;
  material_amount: number;
}

export interface RecentTripItem {
  id: string;
  trip_number: string;
  builty_number?: string;
  trip_date: string;
  vehicle_number?: string;
  material_name?: string;
  loading_point?: string;
  destination?: string;
  trip_status: string;
  gross_fare?: number;
  net_dumper_payment?: number;
}

export interface DashboardData {
  role?: UserRole;
  stats: DashboardStats;
  recent_trips: RecentTripItem[];
}

// ── API helpers ──────────────────────────────────────────────────────────────

export interface ApiErrorBody {
  detail?: string | { msg: string; type: string }[];
  error?: { code: string; message: string; fields?: Record<string, string> };
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type ListParams = {
  page?: number;
  page_size?: number;
  search?: string;
  sort?: string;
  [key: string]: string | number | undefined;
};

// ── Offers ───────────────────────────────────────────────────────────────────

export type OfferStatus = "OPEN" | "PARTIALLY_ALLOCATED" | "FULLY_ALLOCATED" | "CLOSED" | "CANCELLED";
export type OfferResponseStatus = "PENDING" | "ACCEPTED" | "DECLINED" | "CONFIRMED" | "NOT_SELECTED";
export type OfferRateUnit = "PER_DUMPER" | "PER_TON";

export interface OfferRecipient {
  id: string;
  recipient_type: "ADDA" | "DUMPER_OWNER";
  adda_id?: string | null;
  dumper_owner_id?: string | null;
  name?: string;
  status: OfferResponseStatus;
  dumpers_offered?: number | null;
  dumpers_confirmed: number;
  assigned_trips: number;
  response_note?: string | null;
  responded_at?: string | null;
  responded_by_name?: string | null;
}

export interface TransportOffer {
  id: string;
  offer_number: string;
  material_name?: string | null;
  supplier_name?: string | null;
  fuel_station_name?: string | null;
  loading_point?: string | null;
  destination?: string | null;
  quantity?: number | null;
  quantity_unit?: string | null;
  required_dumpers: number;
  confirmed_dumpers: number;
  remaining_dumpers: number;
  rate: number;
  rate_unit: OfferRateUnit;
  commission_type?: "FIXED_AMOUNT" | "PERCENTAGE" | null;
  commission_amount?: number | null;
  commission_rate?: number | null;
  distance_km?: number | null;
  fuel_limit_liters?: number | null;
  expected_loading_date?: string | null;
  expires_at?: string | null;
  is_expired: boolean;
  terms?: string | null;
  status: OfferStatus;
  published_at?: string | null;
  assigned_trips: number;
  // admin only
  contract_id?: string;
  contract_number?: string;
  project_name?: string;
  contractor_name?: string;
  contract_fare_per_trip?: number | null;
  recipients?: OfferRecipient[];
  // recipient only
  my_response?: OfferRecipient | null;
}

export interface OfferTrip {
  id: string;
  trip_number: string;
  dispatch_code?: string;
  vehicle_number?: string;
  driver_name?: string;
  trip_status: TripStatus;
  offer_recipient_id?: string;
}

// ── Bills / pay orders ───────────────────────────────────────────────────────

export type BillType = "TRANSPORTER" | "FUEL" | "ROYALTY" | "MATERIAL" | "CONTRACTOR";

export interface Bill {
  bill_id: string;
  bill_type: BillType;
  direction: "PAYABLE" | "RECEIVABLE";
  ref_id: string;
  trip_id: string;
  trip_number: string;
  trip_date?: string;
  dispatch_code?: string | null;
  vehicle_number?: string | null;
  party_type: string;
  party_id?: string | null;
  party_name?: string | null;
  description: string;
  amount: number;
  paid: number;
  outstanding: number;
  status: PaymentStatus;
  receipt_document_id?: string | null;
  delivery_confirmed?: boolean;
}

export interface BillsSummary {
  payable_total: number;
  payable_paid: number;
  payable_outstanding: number;
  receivable_total: number;
  receivable_received: number;
  receivable_outstanding: number;
  count: number;
  unpaid_count: number;
}

// ── Notifications ────────────────────────────────────────────────────────────

export interface AppNotification {
  id: string;
  title: string;
  body?: string | null;
  link?: string | null;
  category?: string | null;
  is_read: boolean;
  created_at: string;
}
