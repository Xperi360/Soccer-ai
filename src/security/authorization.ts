import { VaultDocumentMeta } from '../domain/types.js';

export function canTenantViewDocument(input: { doc: VaultDocumentMeta; tenantId: string; unitId: string }): boolean {
  // 24.11 Tenant can only view documents linked to their own unit
  return input.doc.tenantId === input.tenantId && input.doc.unitId === input.unitId;
}

export function confirmDestructiveAction(confirmed: boolean): void {
  // 24.15 restrict destructive behind explicit irreversible confirmations
  if (!confirmed) throw new Error('Confirmation required for destructive action');
}
