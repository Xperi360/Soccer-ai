import { ComplianceSettings, Lease, Property } from './types.js';

export function assertLeaseCreationAllowed(
  lease: Pick<Lease, 'startDate' | 'endDate'>,
  property: Pick<Property, 'isCapExempt'>,
  settings: ComplianceSettings,
): void {
  const start = new Date(lease.startDate);
  const end = new Date(lease.endDate);
  const msInYear = 365 * 24 * 60 * 60 * 1000;
  const durationMs = end.getTime() - start.getTime();
  if (durationMs <= 0) throw new Error('Invalid lease dates');

  const moreThanOneYear = durationMs > msInYear + 1000; // tiny tolerance

  if (settings.enforceOneYearCap === 'ON' && moreThanOneYear) {
    throw new Error('Lease duration exceeds 1 year under enforcement');
  }

  if (moreThanOneYear) {
    const allowed = property.isCapExempt && settings.enforceOneYearCap === 'OFF' && !settings.law2025Enacted;
    if (!allowed) {
      throw new Error('Multi-year lease not allowed under current rules');
    }
  }
}
