export interface User {
  id: string;
  email: string;
  full_name: string;
  created_at: string;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  segment: string;
  currency: string;
  timezone: string;
  is_active: boolean;
  created_at: string;
}

export interface Role {
  id: string;
  code: "OWNER" | "ADMIN" | "ANALYST" | "VIEWER" | string;
  name: string;
  permissions: string[];
  is_system: boolean;
}

export interface Membership {
  id: string;
  user: User;
  organization: Organization;
  role: Role;
  status: "ACTIVE" | "SUSPENDED";
  is_default: boolean;
  created_at: string;
}

export interface Invitation {
  id: string;
  email: string;
  role: Role;
  status: "PENDING" | "ACCEPTED" | "EXPIRED" | "REVOKED";
  expires_at: string;
  created_at: string;
}

export interface AuditLogEntry {
  id: string;
  actor_email: string | null;
  action: string;
  resource_type: string;
  resource_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface MeResponse {
  user: User;
  memberships: Membership[];
  active_organization: Organization | null;
}
