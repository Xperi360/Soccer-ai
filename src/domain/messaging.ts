import { MessagingOutbox, Tenant } from './types.js';

export class MessagingService {
  constructor(private readonly outbox: MessagingOutbox) {}

  async sendBatched(tenant: Tenant, channel: 'SMS' | 'WHATSAPP', body: string, systemOverride: 'NONE' | 'IMMEDIATE' = 'NONE'): Promise<void> {
    if (!tenant.messagingConsent) throw new Error('Consent required'); // 24.13
    const overrideImmediate = systemOverride === 'IMMEDIATE' ? true : undefined;
    await this.outbox.enqueue({ tenantId: tenant.id, channel, body, overrideImmediate }); // 24.9 batched
  }
}
