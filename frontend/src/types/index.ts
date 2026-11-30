/**
 * VYDRAX Platform — TypeScript Interfaces
 *
 * All interfaces are derived from the backend Pydantic schemas in
 * backend/app/schemas/ and ORM models in backend/app/models/.
 * Field names and types match the backend contracts exactly.
 */

// ============================================================
// Enums
// ============================================================

/** Six RBAC roles supported by the platform (R1.4). */
export enum UserRole {
  SUPER_ADMINISTRATOR = "Super Administrator",
  SECURITY_ADMINISTRATOR = "Security Administrator",
  SURVEILLANCE_OPERATOR = "Surveillance Operator",
  EMERGENCY_RESPONSE_OPERATOR = "Emergency Response Operator",
  ORGANISATION_MANAGER = "Organisation Manager",
  READ_ONLY_ANALYST = "Read-only Analyst",
}

/** Camera connection / hardware type (R3.2). */
export enum CameraType {
  IP = "IP",
  USB = "USB",
  RTSP = "RTSP",
  FILE = "FILE",
}

/** Camera operational status (R3.3). */
export enum CameraStatus {
  ONLINE = "ONLINE",
  OFFLINE = "OFFLINE",
  MAINTENANCE = "MAINTENANCE",
  ERROR = "ERROR",
}

/** Asynchronous video processing state machine (R4.4). */
export enum VideoStatus {
  PENDING = "PENDING",
  PROCESSING = "PROCESSING",
  COMPLETED = "COMPLETED",
  FAILED = "FAILED",
}

/** Threat category for detected incidents (R6.2). */
export enum IncidentCategory {
  INTRUSION = "INTRUSION",
  WEAPON_DETECTED = "WEAPON_DETECTED",
  VIOLENCE = "VIOLENCE",
  FALL_DETECTED = "FALL_DETECTED",
  FIRE_SMOKE = "FIRE_SMOKE",
  SUSPICIOUS_OBJECT = "SUSPICIOUS_OBJECT",
  CROWD_ANOMALY = "CROWD_ANOMALY",
  LOITERING = "LOITERING",
  UNAUTHORIZED_ACCESS = "UNAUTHORIZED_ACCESS",
  PERIMETER_BREACH = "PERIMETER_BREACH",
  OTHER = "OTHER",
}

/** Tactical threat severity tiers (R6.2). */
export enum IncidentSeverity {
  INFORMATIONAL = "INFORMATIONAL",
  LOW = "LOW",
  MEDIUM = "MEDIUM",
  HIGH = "HIGH",
  CRITICAL = "CRITICAL",
}

/**
 * Human-in-the-loop verification states for incidents.
 * Also aliased as IncidentStatus and VerificationStatus in the backend.
 */
export enum VerificationStatus {
  PENDING = "PENDING",
  CONFIRMED = "CONFIRMED",
  FALSE_POSITIVE = "FALSE_POSITIVE",
  UNDER_REVIEW = "UNDER_REVIEW",
}

/** Convenience alias matching the backend legacy alias. */
export const IncidentStatus = VerificationStatus;
export type IncidentStatus = VerificationStatus;

/** Alert delivery channel (R7). */
export enum NotificationChannel {
  DASHBOARD = "DASHBOARD",
  EMAIL = "EMAIL",
  SMS = "SMS",
}

/** Notification lifecycle status (R7.5). */
export enum NotificationStatus {
  QUEUED = "QUEUED",
  SENT = "SENT",
  DELIVERED = "DELIVERED",
  FAILED = "FAILED",
  ACKNOWLEDGED = "ACKNOWLEDGED",
}

/** Emergency service provider types (R8.1). */
export enum EmergencyServiceType {
  POLICE = "POLICE",
  AMBULANCE = "AMBULANCE",
  FIRE = "FIRE",
  GENERAL_EMERGENCY = "GENERAL_EMERGENCY",
  ORGANISATION = "ORGANISATION",
  CARETAKER = "CARETAKER",
}

/** Emergency response action types (R8.3). */
export enum EmergencyActionType {
  CALL = "CALL",
  SMS = "SMS",
  EMAIL = "EMAIL",
  ESCALATE = "ESCALATE",
  DISPATCH_SECURITY = "DISPATCH_SECURITY",
  CALL_EMS = "CALL_EMS",
  ALARM = "ALARM",
}

/** Chatbot conversation actor roles (R9). */
export enum ChatRole {
  USER = "USER",
  ASSISTANT = "ASSISTANT",
  SYSTEM = "SYSTEM",
}

// ============================================================
// Auth
// ============================================================

export interface LoginRequest {
  /** User email address (preferred login method). */
  email?: string;
  /** Username — OAuth2 form-compatible alternative to email. */
  username?: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  /** Token lifetime in seconds. */
  expires_in: number;
  user?: UserMeResponse;
  refresh_token?: string;
}

export interface RoleResponse {
  id: string;
  name: string;
  permissions: Record<string, unknown>;
}

/** Authenticated user profile returned by GET /api/auth/me. */
export interface UserMeResponse {
  id: string;
  email: string;
  username: string;
  full_name?: string | null;
  is_active: boolean;
  is_superuser: boolean;
  role?: RoleResponse | null;
  organisation_id?: string | null;
  last_login?: string | null;
  created_at: string;
}

export interface PasswordResetRequest {
  email: string;
}

export interface PasswordResetConfirm {
  token: string;
  new_password: string;
}

export interface LogoutResponse {
  message: string;
}

// ============================================================
// User
// ============================================================

export interface User {
  id: number;
  email: string;
  username: string;
  full_name?: string | null;
  /** Role name string (resolved from the role object by the backend). */
  role?: string | null;
  role_id?: number | null;
  is_active: boolean;
  is_superadmin: boolean;
  last_login?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface UserCreate {
  email: string;
  username: string;
  full_name?: string;
  password: string;
  role_id?: number;
  is_active?: boolean;
  is_superadmin?: boolean;
}

export interface UserUpdate {
  email?: string;
  username?: string;
  full_name?: string;
  password?: string;
  role_id?: number;
  is_active?: boolean;
  is_superadmin?: boolean;
}

// ============================================================
// Organisation
// ============================================================

export interface Organisation {
  id: number;
  name: string;
  description?: string | null;
  address?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  phone?: string | null;
  email?: string | null;
  logo_url?: string | null;
  settings?: Record<string, unknown> | null;
  user_count: number;
  location_count: number;
  created_at: string;
}

export interface OrganisationCreate {
  name: string;
  description?: string;
  address?: string;
  city?: string;
  state?: string;
  country?: string;
  phone?: string;
  email?: string;
  logo_url?: string;
  settings?: Record<string, unknown>;
}

export interface OrganisationUpdate {
  name?: string;
  description?: string;
  address?: string;
  city?: string;
  state?: string;
  country?: string;
  phone?: string;
  email?: string;
  logo_url?: string;
  settings?: Record<string, unknown>;
}

// ============================================================
// Location
// ============================================================

export interface Location {
  id: string;
  name: string;
  description?: string | null;
  address?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  /** Location category (campus, hospital, warehouse, etc.). */
  location_type?: string | null;
  is_active: boolean;
  organisation_id: string;
  created_at: string;
  updated_at: string;
}

export interface LocationCreate {
  name: string;
  description?: string;
  address?: string;
  latitude?: number;
  longitude?: number;
  is_active?: boolean;
}

export interface LocationUpdate {
  name?: string;
  description?: string;
  address?: string;
  latitude?: number;
  longitude?: number;
  is_active?: boolean;
}

// ============================================================
// Camera
// ============================================================

export interface Camera {
  id: string;
  name: string;
  description?: string | null;
  location_id?: string | null;
  camera_type: CameraType;
  stream_url?: string | null;
  resolution?: string | null;
  fps?: number | null;
  status: CameraStatus;
  is_recording: boolean;
  last_heartbeat?: string | null;
  location_name?: string | null;
  created_at: string;
}

export interface CameraCreate {
  name: string;
  description?: string;
  location_id?: string;
  camera_type?: CameraType;
  stream_url?: string;
  resolution?: string;
  fps?: number;
  is_recording?: boolean;
}

export interface CameraUpdate {
  name?: string;
  description?: string;
  location_id?: string;
  camera_type?: CameraType;
  stream_url?: string;
  resolution?: string;
  fps?: number;
  is_recording?: boolean;
  status?: CameraStatus;
}

export interface CameraConnectRequest {
  stream_url: string;
  stream_type?: string;
}

// ============================================================
// Restricted Zone
// ============================================================

export interface RestrictedZone {
  id: string;
  name: string;
  description?: string | null;
  location_id: string;
  camera_id?: string | null;
  zone_type: string;
  /** Polygon vertices: [[x1, y1], [x2, y2], ...] */
  polygon_coords: number[][];
  schedule?: Record<string, unknown> | null;
  is_active: boolean;
  severity: string;
  created_at: string;
  updated_at: string;
}

export interface RestrictedZoneCreate {
  name: string;
  description?: string;
  location_id: string;
  camera_id?: string;
  zone_type?: string;
  polygon_coords?: number[][];
  schedule?: Record<string, unknown>;
  is_active?: boolean;
  severity?: string;
}

export interface RestrictedZoneUpdate {
  name?: string;
  description?: string;
  location_id?: string;
  camera_id?: string;
  zone_type?: string;
  polygon_coords?: number[][];
  schedule?: Record<string, unknown>;
  severity?: string;
  is_active?: boolean;
}

// ============================================================
// Video
// ============================================================

export interface Video {
  id: string;
  filename: string;
  original_filename: string;
  file_size: number;
  duration?: number | null;
  resolution?: string | null;
  fps?: number | null;
  format?: string | null;
  camera_id?: string | null;
  upload_by?: string | null;
  processing_status: VideoStatus;
  /** Analysis completion percentage (0.0–100.0). */
  processing_progress: number;
  analysis_results?: Record<string, unknown> | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface VideoUploadResponse {
  id: string;
  filename: string;
  file_size: number;
  status: VideoStatus;
  message: string;
}

export interface VideoStatusResponse {
  id: string;
  filename: string;
  status: VideoStatus;
  /** Analysis completion percentage (0–100). */
  progress: number;
  camera_id?: string | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface VideoAnalysisResult {
  video_id: string;
  detections_count: number;
  incidents_created: number;
  processing_time_seconds: number;
  is_simulated: boolean;
  summary: string;
  analysis_data?: Record<string, unknown> | null;
}

// ============================================================
// Detection
// ============================================================

export interface Detection {
  detection_type: string;
  confidence: number;
  bounding_box?: Record<string, unknown> | null;
  metadata?: Record<string, unknown> | null;
  model_name?: string | null;
}

export interface VideoAnalysisRequest {
  video_id: string | number;
  detection_types?: string[];
  confidence_threshold?: number;
}

export interface VideoAnalysisResponse {
  video_id: string | number;
  status: string;
  detections: Detection[];
  incidents_created: number;
  processing_time: number;
}

export interface ModelStatusResponse {
  name: string;
  version?: string | null;
  is_active: boolean;
  is_loaded: boolean;
  model_type?: string | null;
}

// ============================================================
// Incident
// ============================================================

export interface Incident {
  /** VYDRAX-INC-XXXXXXXX formatted identifier. */
  id: string;
  category: IncidentCategory;
  severity: IncidentSeverity;
  title: string;
  description?: string | null;
  camera_id?: string | null;
  camera_name?: string | null;
  location_id?: string | null;
  location_name?: string | null;
  detection_confidence?: number | null;
  verification_status: VerificationStatus;
  assigned_to?: string | null;
  assigned_name?: string | null;
  created_at: string;
  updated_at: string;
  resolved_at?: string | null;
  is_demo: boolean;
}

export interface IncidentDetail extends Incident {
  notes: IncidentNote[];
  response_actions: ResponseAction[];
  evidence_snapshot_path?: string | null;
  detection_data?: Record<string, unknown> | null;
  resolution_notes?: string | null;
}

export interface IncidentCreate {
  category?: IncidentCategory;
  severity?: IncidentSeverity;
  title: string;
  description?: string;
  camera_id?: string;
  location_id?: string;
  confidence?: number;
  evidence_snapshot_path?: string;
  is_demo?: boolean;
  detection_data?: Record<string, unknown>;
}

export interface IncidentUpdate {
  title?: string;
  description?: string;
  severity?: IncidentSeverity;
  verification_status?: VerificationStatus;
  assigned_to?: string;
  resolution_notes?: string;
}

export interface IncidentNote {
  id: string;
  incident_id: string;
  user_id: string;
  content: string;
  created_at: string;
  author_name?: string | null;
}

export interface IncidentNoteCreate {
  content: string;
}

export interface ResponseAction {
  id: string;
  incident_id: string;
  action_type: string;
  description?: string | null;
  contact_id?: string | null;
  contact_name?: string | null;
  operator_id?: string | null;
  operator_name?: string | null;
  confirmed: boolean;
  status: string;
  result?: Record<string, unknown> | null;
  created_at: string;
}

export interface ResponseActionCreate {
  incident_id: string;
  action_type: string;
  description?: string;
  contact_id?: string;
  confirmed: boolean;
}

// Incident workflow request bodies
export interface IncidentVerifyRequest {
  verification_status: VerificationStatus;
  notes?: string;
}

export interface IncidentAssignRequest {
  assigned_to: string;
  notes?: string;
}

export interface IncidentEscalateRequest {
  severity?: IncidentSeverity;
  notes?: string;
  notify_contacts?: boolean;
}

export interface IncidentResolveRequest {
  resolution_notes: string;
  false_positive?: boolean;
}

// ============================================================
// Notification
// ============================================================

export interface Notification {
  id: string;
  user_id?: string | null;
  incident_id?: string | null;
  channel: NotificationChannel;
  title: string;
  message: string;
  severity: string;
  status: NotificationStatus;
  created_at: string;
  sent_at?: string | null;
  delivered_at?: string | null;
  acknowledged_at?: string | null;
  error_message?: string | null;
  retry_count: number;
}

export interface NotificationCreate {
  title: string;
  message: string;
  severity?: string;
  channel?: NotificationChannel;
  incident_id?: string;
  user_id?: string;
}

export interface AcknowledgeRequest {
  note?: string;
}

export interface UnreadCountResponse {
  count: number;
}

export interface NotificationTestRequest {
  channel: NotificationChannel;
  recipient: string;
}

// ============================================================
// Emergency
// ============================================================

export interface EmergencyContact {
  id: string;
  name: string;
  role?: string | null;
  phone: string;
  email?: string | null;
  service_type: EmergencyServiceType;
  priority: number;
  notes?: string | null;
  organisation_id?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at?: string | null;
}

export interface EmergencyContactCreate {
  name: string;
  role?: string;
  phone: string;
  email?: string;
  service_type?: EmergencyServiceType;
  priority?: number;
  notes?: string;
  organisation_id?: string;
  is_active?: boolean;
}

export interface EmergencyContactUpdate {
  name?: string;
  role?: string;
  phone?: string;
  email?: string;
  service_type?: EmergencyServiceType;
  priority?: number;
  notes?: string;
  is_active?: boolean;
  organisation_id?: string;
}

export interface EmergencyActionRequest {
  incident_id: string;
  contact_id?: string;
  action_type: EmergencyActionType;
  description?: string;
  confirmed: boolean;
}

export interface EmergencyActionResponse {
  id: string;
  action_type: string;
  status: string;
  contact_name?: string | null;
  incident_id: string;
  created_at: string;
}

// ============================================================
// Chatbot / AI Assistant
// ============================================================

export interface ChatMessage {
  id: string;
  conversation_id: string;
  /** Actor role: USER, ASSISTANT, or SYSTEM. */
  role: ChatRole | string;
  content: string;
  incident_refs?: string[] | null;
  created_at: string;
}

export interface ChatRequest {
  message: string;
  conversation_id?: string;
  incident_refs?: string[];
}

export interface ChatResponse {
  message: string;
  conversation_id: string;
  sources?: Array<Record<string, unknown>>;
  suggested_actions?: string[];
}

export interface Conversation {
  id: string;
  title: string;
  is_active: boolean;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessage[];
}

// ============================================================
// Audit Log
// ============================================================

export interface AuditLog {
  id: number;
  user_email?: string | null;
  action: string;
  resource_type?: string | null;
  resource_id?: string | null;
  details?: Record<string, unknown> | null;
  ip_address?: string | null;
  created_at: string;
}

// ============================================================
// System Settings
// ============================================================

export interface SystemSetting {
  id: number;
  key: string;
  value?: string | null;
  category?: string | null;
  description?: string | null;
  updated_at?: string | null;
}

export interface SystemSettingUpdate {
  value: string;
}

// ============================================================
// RBAC Roles (admin)
// ============================================================

export interface Role {
  id: number;
  name: string;
  description?: string | null;
  permissions?: Record<string, unknown> | null;
  user_count: number;
}

export interface RoleCreate {
  name: string;
  description?: string;
  permissions?: string[] | Record<string, unknown>;
}

export interface RoleUpdate {
  name?: string;
  description?: string;
  permissions?: string[] | Record<string, unknown>;
}

// ============================================================
// Dashboard Overview
// ============================================================

/** Live camera and incident counts returned by GET /api/dashboard/overview. */
export interface DashboardOverview {
  total_cameras: number;
  connected_cameras: number;
  offline_cameras: number;
  active_incidents: number;
  critical_incidents: number;
  pending_verification: number;
  resolved_incidents: number;
}

/** Legacy dashboard overview shape (includes system_health). */
export interface DashboardOverviewLegacy {
  total_cameras: number;
  online_cameras: number;
  offline_cameras: number;
  active_incidents: number;
  critical_incidents: number;
  pending_verification: number;
  resolved_today: number;
  system_health: string | Record<string, unknown>;
}

/** System health metrics. */
export interface SystemHealth {
  cpu_usage: number;
  memory_usage: number;
  disk_usage: number;
  ai_models_loaded: number;
  websocket_connections: number;
  uptime_seconds: number;
  database_status: string;
  redis_status: string;
}

// ============================================================
// Analytics Data
// ============================================================

/** A single (timestamp, value) point in a time-series chart. */
export interface TimeSeriesPoint {
  timestamp: string;
  value: number;
}

/** Incident count grouped by severity level. */
export interface SeverityCount {
  severity: string;
  count: number;
}

/** Incident count grouped by category. */
export interface CategoryCount {
  category: string;
  count: number;
}

/** Analytics data returned by GET /api/dashboard/analytics. */
export interface AnalyticsData {
  incidents_by_severity: SeverityCount[];
  incidents_by_category: CategoryCount[];
  incident_trend: TimeSeriesPoint[];
  avg_response_time_seconds: number;
  min_response_time_seconds: number;
  max_response_time_seconds: number;
  notification_delivery_rate: number;
  notification_total: number;
  notification_delivered: number;
  period_days: number;
}

/** Legacy analytics shape. */
export interface DashboardAnalytics {
  incident_by_category: Record<string, number>;
  incident_by_severity: Record<string, number>;
  incident_trend: Array<Record<string, unknown>>;
  camera_status_distribution: Record<string, number>;
  top_locations: Array<Record<string, unknown>>;
  detection_accuracy: number;
  avg_response_time: number;
}

// ============================================================
// Reports
// ============================================================

export interface ReportRequest {
  incident_id?: number;
  date_from?: string;
  date_to?: string;
  categories?: string[];
  include_resolved?: boolean;
}

export interface ReportSummary {
  total_incidents: number;
  by_severity: Record<string, number>;
  by_category: Record<string, number>;
  avg_response_time: number;
  false_positive_rate: number;
  top_cameras: Array<Record<string, unknown>>;
}

export interface AfterActionReport {
  incident_id: number;
  incident_summary: string;
  timeline: Array<Record<string, unknown>>;
  detection_accuracy?: number | null;
  response_time_seconds?: number | null;
  actions_taken: Array<Record<string, unknown>>;
  outcome: string;
  lessons_learned?: string | null;
  recommendations: string[];
  generated_at: string;
}

// ============================================================
// Pagination
// ============================================================

/** Generic paginated response envelope. */
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

/** Query parameters for paginated list endpoints. */
export interface PaginationParams {
  page?: number;
  page_size?: number;
}

// Backend list response shapes that use different wrapper keys:

export interface UserListResponse {
  users: User[];
  total: number;
  page: number;
  per_page: number;
}

export interface OrganisationListResponse {
  organisations: Organisation[];
  total: number;
}

export interface LocationListResponse {
  locations: Location[];
  total: number;
}

export interface CameraListResponse {
  cameras: Camera[];
  total: number;
}

export interface RestrictedZoneListResponse {
  zones: RestrictedZone[];
  total: number;
}

export interface VideoListResponse {
  videos: VideoStatusResponse[];
  total: number;
  page: number;
  page_size: number;
}

export interface IncidentListResponse {
  items: Incident[];
  total: number;
  page: number;
  page_size: number;
}

export interface NotificationListResponse {
  items: Notification[];
  total: number;
  page: number;
  page_size: number;
}

export interface EmergencyContactListResponse {
  contacts: EmergencyContact[];
  total: number;
}

export interface AuditLogListResponse {
  logs: AuditLog[];
  total: number;
  page: number;
  per_page: number;
}

export interface ConversationListResponse {
  conversations: Conversation[];
  total: number;
  page: number;
  page_size: number;
}

// ============================================================
// API Response Envelope
// ============================================================

/**
 * Standard mutation response envelope: {"data": ..., "message": "...", "success": true}.
 * Read endpoints return objects/lists directly, not wrapped.
 */
export interface ApiResponse<T = unknown> {
  data: T;
  message: string;
  success: boolean;
}

/** Standard error response from FastAPI. */
export interface ApiError {
  detail: string;
}

// ============================================================
// WebSocket Events
// ============================================================

export interface WsEvent<T = unknown> {
  type:
    | "incident_created"
    | "incident_updated"
    | "notification"
    | "camera_status"
    | "ping"
    | string;
  data: T;
}

// ============================================================
// Incident filter query params
// ============================================================

export interface IncidentFilterParams extends PaginationParams {
  category?: IncidentCategory | string;
  severity?: IncidentSeverity;
  verification_status?: VerificationStatus | string;
  camera_id?: string;
  location_id?: string;
  date_from?: string;
  date_to?: string;
  assigned_to?: string;
  search?: string;
}
