import { AuditLog, StrikeAction, StrikeCycle, Tenant, Vault } from './types.js';

export class StrikeService {
  constructor(private readonly audit: AuditLog, private readonly vault: Vault) {}

  enterOverdue(tenant: Tenant, cycle: StrikeCycle): StrikeCycle {
    if (cycle.strikes > 0) return cycle; // already in cycle
    const next = { ...cycle, strikes: 1 };
    void this.audit.record({
      id: crypto.randomUUID(),
      type: 'STRIKE',
      tenantId: tenant.id,
      timestamp: new Date().toISOString(),
      metadata: { strike: 1, reason: 'OVERDUE' },
    });
    return next; // 24.3
  }

  advanceStrike(tenant: Tenant, cycle: StrikeCycle): StrikeCycle {
    if (!tenant.canRetain) throw new Error('Tenant is NON-RETAINABLE'); // 24.8
    if (cycle.strikes >= 3) return cycle;
    const strikes = cycle.strikes + 1;
    const next: StrikeCycle = { ...cycle, strikes };

    void this.audit.record({
      id: crypto.randomUUID(),
      type: 'STRIKE',
      tenantId: tenant.id,
      timestamp: new Date().toISOString(),
      metadata: { strike: strikes },
    });

    if (strikes === 3) {
      next.noticePrepared = true; // 24.4 prepare Notice
      void this.audit.record({
        id: crypto.randomUUID(),
        type: 'NOTICE_PREPARED',
        tenantId: tenant.id,
        timestamp: new Date().toISOString(),
        metadata: { prefilled: true },
      });
    }
    return next;
  }

  getActionsAfterStrike3(): StrikeAction[] {
    return ['BEGIN_LEGAL_REMOVAL', 'PRICE_OUT_RENEWAL']; // 24.7 exactly two actions
  }

  previewNoticeRequired(): boolean {
    return true; // 24.5
  }

  async sendNotice(tenant: Tenant, cycle: StrikeCycle, pdfBytes: Uint8Array): Promise<{ updatedTenant: Tenant; updatedCycle: StrikeCycle; docPath: string }> {
    if (!cycle.noticePrepared || cycle.strikes < 3) {
      throw new Error('Notice not ready');
    }
    const stored = await this.vault.storePdf({
      tenantId: tenant.id,
      unitId: tenant.unitId,
      type: 'NOTICE',
      bytes: pdfBytes,
      filename: `notice-${tenant.id}-${Date.now()}.pdf`,
    }); // 24.10

    await this.audit.record({
      id: crypto.randomUUID(),
      type: 'NOTICE_SENT',
      tenantId: tenant.id,
      timestamp: new Date().toISOString(),
      metadata: { docId: stored.id, path: stored.path },
    }); // 24.12

    const updatedTenant: Tenant = { ...tenant, canRetain: false }; // 24.6 NON-RETAINABLE immediately
    const updatedCycle: StrikeCycle = { ...cycle, noticeSentAt: new Date().toISOString() };

    return { updatedTenant, updatedCycle, docPath: stored.path };
  }
}
