import { AuditEvent, AuditLog } from './types.js';

export class InMemoryAuditLog implements AuditLog {
  public events: AuditEvent[] = [];
  async record(event: AuditEvent): Promise<void> {
    this.events.push(event);
  }
}
