import { Vault, VaultDocumentMeta } from './types.js';

export class InMemoryImmutableVault implements Vault {
  private store = new Map<string, VaultDocumentMeta & { bytes: Uint8Array }>();

  async storePdf(input: {
    tenantId: string;
    unitId: string;
    type: VaultDocumentMeta['type'];
    bytes: Uint8Array;
    filename: string;
  }): Promise<VaultDocumentMeta> {
    const id = crypto.randomUUID();
    const path = `/vault/${input.tenantId}/${id}/${input.filename}`;
    const meta: VaultDocumentMeta = {
      id,
      tenantId: input.tenantId,
      unitId: input.unitId,
      type: input.type,
      createdAt: new Date().toISOString(),
      immutable: true,
      path,
    };
    this.store.set(id, { ...meta, bytes: input.bytes });
    return meta;
  }
}
