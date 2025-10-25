export type Toggle = 'ON' | 'OFF';

export interface ComplianceSettings {
  enforceOneYearCap: Toggle; // ENFORCE_1YR_CAP
  law2025Enacted: boolean; // whether 2025 law is enacted
}

export interface Property {
  id: string;
  isCapExempt: boolean;
}

export interface Tenant {
  id: string;
  unitId: string;
  canRetain: boolean; // inverse of NON-RETAINABLE
  messagingConsent: boolean; // consent for outbound messaging
}

export type LeaseStatus = 'DRAFT' | 'ACTIVE' | 'TERMINATED';

export interface Lease {
  id: string;
  tenantId: string;
  propertyId: string;
  startDate: string; // ISO date
  endDate: string; // ISO date
  status: LeaseStatus;
}

export type PaymentStatus = 'CURRENT' | 'OVERDUE';

export type StrikeAction = 'BEGIN_LEGAL_REMOVAL' | 'PRICE_OUT_RENEWAL';

export interface StrikeCycle {
  tenantId: string;
  strikes: number; // 0..3
  noticePrepared: boolean; // Notice prepared at strike 3
  noticeSentAt?: string; // ISO timestamp
}

export interface AuditEvent {
  id: string;
  type: 'STRIKE' | 'NOTICE_PREPARED' | 'NOTICE_SENT' | 'SERVICE_EVENT';
  tenantId: string;
  timestamp: string; // ISO
  metadata?: Record<string, unknown>;
}

export interface VaultDocumentMeta {
  id: string;
  tenantId: string;
  unitId: string;
  type: 'RECEIPT' | 'NOTICE';
  createdAt: string;
  immutable: true;
  path: string; // storage path
}

export interface Vault {
  storePdf: (input: {
    tenantId: string;
    unitId: string;
    type: VaultDocumentMeta['type'];
    bytes: Uint8Array;
    filename: string;
  }) => Promise<VaultDocumentMeta>;
}

export interface AuditLog {
  record: (event: AuditEvent) => Promise<void>;
}

export interface MessagingOutbox {
  enqueue: (msg: {
    tenantId: string;
    channel: 'SMS' | 'WHATSAPP';
    body: string;
    overrideImmediate?: boolean; // system override, but NONE in MVP
  }) => Promise<void>;
}
