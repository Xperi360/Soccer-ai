/* NDPA/Security Prototype SPA - no backend. Simulated DB + RLS + audit. */
(function(){
  'use strict';

  // --------- Constants & Utilities ---------
  const SCOPES = ['core','analytics','communications'];
  const PRIVACY_POLICY_VERSION = '1.0.0';
  const STORAGE_KEY = 'ndpa_security_prototype_db_v1';
  const SETTINGS_KEY = 'ndpa_security_prototype_settings_v1';
  const REQUIRED_SCOPE = 'core';
  const MAX_SEND_ATTEMPTS = 5;
  const BATCH_SIZE = 5;

  const textEncoder = new TextEncoder();

  function nowIso(){ return new Date().toISOString(); }

  function generateId(prefix){
    const rand = Math.random().toString(36).slice(2,10);
    return `${prefix}_${Date.now()}_${rand}`;
  }

  function copyToClipboard(text){
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    const ta = document.createElement('textarea');
    ta.value = text; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); document.body.removeChild(ta);
    return Promise.resolve();
  }

  async function sha256Hex(str){
    const buf = await crypto.subtle.digest('SHA-256', textEncoder.encode(str));
    return Array.from(new Uint8Array(buf)).map(b=>b.toString(16).padStart(2,'0')).join('');
  }

  // Demo envelope encryption (XOR + base64). Not secure; visualization only.
  function xorBase64Encode(tenantId, plaintext){
    const salt = Array.from(tenantId).reduce((a,c)=>a + c.charCodeAt(0), 0) % 251;
    const encoded = Array.from(plaintext).map((ch,i)=>String.fromCharCode(ch.charCodeAt(0) ^ ((salt + i) % 251))).join('');
    return 'enc:' + btoa(encoded);
  }
  function xorBase64Decode(tenantId, ciphertext){
    if (!ciphertext || typeof ciphertext !== 'string') return '';
    if (!ciphertext.startsWith('enc:')) return ciphertext;
    const salt = Array.from(tenantId).reduce((a,c)=>a + c.charCodeAt(0), 0) % 251;
    const decoded = atob(ciphertext.slice(4));
    const plaintext = Array.from(decoded).map((ch,i)=>String.fromCharCode(ch.charCodeAt(0) ^ ((salt + i) % 251))).join('');
    return plaintext;
  }

  // --------- DB Simulation with RLS by tenant ---------
  function defaultSettings(){
    return { currentTenantId: 'tenant-alpha', currentRole: 'user', networkOnline: true };
  }
  function loadSettings(){
    try { return JSON.parse(localStorage.getItem(SETTINGS_KEY)) || defaultSettings(); }
    catch { return defaultSettings(); }
  }
  function saveSettings(s){ localStorage.setItem(SETTINGS_KEY, JSON.stringify(s)); }

  function defaultDb(){
    const tenants = [
      { id: 'tenant-alpha', name: 'Alpha Estates' },
      { id: 'tenant-bravo', name: 'Bravo Holdings' },
    ];
    const users = [
      { id: 'user-alpha', tenantId: 'tenant-alpha', emailCipher: '', nameCipher: '', phoneCipher: '', addressCipher: '', accountStatus: 'active' },
      { id: 'user-bravo', tenantId: 'tenant-bravo', emailCipher: '', nameCipher: '', phoneCipher: '', addressCipher: '', accountStatus: 'active' },
    ];
    // Seed profiles with encrypted PII
    users.forEach(u => {
      const seed = u.tenantId === 'tenant-alpha' ? {
        name: 'Avery Alpha', email: 'avery.alpha@example.com', phone: '+15550101', address: '101 Alpha Way, Metro'
      } : {
        name: 'Brin Bravo', email: 'brin.bravo@example.com', phone: '+15550202', address: '202 Bravo Blvd, Metro'
      };
      u.nameCipher = xorBase64Encode(u.tenantId, seed.name);
      u.emailCipher = xorBase64Encode(u.tenantId, seed.email);
      u.phoneCipher = xorBase64Encode(u.tenantId, seed.phone);
      u.addressCipher = xorBase64Encode(u.tenantId, seed.address);
    });

    const legalArtifacts = [
      { id: generateId('artifact'), tenantId: 'tenant-alpha', kind: 'strike', title: 'Strike Notice #A-1001', storageUrl: '#', pdfDigest: 'hex:abc1', immutable: true, createdAt: nowIso() },
      { id: generateId('artifact'), tenantId: 'tenant-alpha', kind: 'service_proof', title: 'Service Proof 2025-01', storageUrl: '#', pdfDigest: 'hex:def2', immutable: true, createdAt: nowIso() },
      { id: generateId('artifact'), tenantId: 'tenant-bravo', kind: 'notice', title: 'Rent Increase Notice', storageUrl: '#', pdfDigest: 'hex:9876', immutable: true, createdAt: nowIso() },
    ];

    return {
      seq: { audit: 0 },
      tenants,
      users,
      consents: [],
      auditEvents: [],
      legalArtifacts,
      outbox: [],
      deletionRequests: []
    };
  }
  function loadDb(){
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY));
      if (!parsed) {
        const seeded = defaultDb();
        saveDb(seeded);
        return seeded;
      }
      return parsed;
    } catch {
      const seeded = defaultDb();
      saveDb(seeded);
      return seeded;
    }
  }
  function saveDb(db){ localStorage.setItem(STORAGE_KEY, JSON.stringify(db)); }

  // --------- RLS helpers ---------
  function requireTenant(record, tenantId){ return record.tenantId === tenantId; }
  function filterByTenant(list, tenantId){ return list.filter(r => requireTenant(r, tenantId)); }

  // --------- Audit log with hash-chain (append-only) ---------
  async function appendAuditEvent(db, tenantId, actorUserId, eventType, target, snapshot){
    const createdAt = nowIso();
    const prev = db.auditEvents.length ? db.auditEvents[db.auditEvents.length - 1] : null;
    const prevHash = prev ? prev.hash : '';
    const body = { tenantId, actorUserId, eventType, target, snapshot, createdAt, prevHash };
    const hash = await sha256Hex(JSON.stringify(body));
    const row = { id: ++db.seq.audit, ...body, hash };
    db.auditEvents.push(row);
    saveDb(db);
    return row;
  }

  // --------- Consent helpers ---------
  function latestConsent(db, tenantId, userId, scope){
    const relevant = db.consents.filter(c => c.tenantId === tenantId && c.userId === userId && c.scope === scope)
      .sort((a,b)=> (a.createdAt < b.createdAt ? -1 : 1));
    return relevant.length ? relevant[relevant.length-1] : null;
  }
  function hasRequiredConsent(db, tenantId, userId){
    const last = latestConsent(db, tenantId, userId, REQUIRED_SCOPE);
    return !!(last && last.granted === true);
  }

  // --------- Identity state ---------
  const settings = loadSettings();
  const state = {
    currentTenantId: settings.currentTenantId,
    currentRole: settings.currentRole,
    networkOnline: settings.networkOnline,
    currentUserId: settings.currentTenantId === 'tenant-bravo' ? 'user-bravo' : 'user-alpha'
  };

  function setTenant(tenantId){
    state.currentTenantId = tenantId;
    state.currentUserId = tenantId === 'tenant-bravo' ? 'user-bravo' : 'user-alpha';
    saveSettings({ ...settings, currentTenantId: tenantId, currentRole: state.currentRole, networkOnline: state.networkOnline });
    renderIdentityBar();
    routeTo(currentView);
  }
  function setRole(role){
    state.currentRole = role;
    saveSettings({ ...settings, currentTenantId: state.currentTenantId, currentRole: role, networkOnline: state.networkOnline });
    renderIdentityBar();
    routeTo(currentView);
  }
  function setNetworkOnline(flag){
    state.networkOnline = flag;
    saveSettings({ ...settings, currentTenantId: state.currentTenantId, currentRole: state.currentRole, networkOnline: flag });
    renderIdentityBar();
  }

  // --------- DOM helpers ---------
  const appEl = document.getElementById('app');
  const navButtons = Array.from(document.querySelectorAll('nav button[data-view]'));
  let currentView = 'consent';

  function h(tag, attrs, ...children){
    const el = document.createElement(tag);
    if (attrs) for (const [k,v] of Object.entries(attrs)){
      if (k === 'class') el.className = v;
      else if (k === 'style') Object.assign(el.style, v);
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else if (v !== undefined && v !== null) el.setAttribute(k, v);
    }
    for (const child of children){
      if (child === null || child === undefined) continue;
      if (Array.isArray(child)) el.append(...child);
      else if (typeof child === 'string') el.appendChild(document.createTextNode(child));
      else el.appendChild(child);
    }
    return el;
  }

  function clearApp(){ appEl.innerHTML = ''; }

  function renderIdentityBar(){
    let bar = document.getElementById('identity-bar');
    if (!bar){
      bar = h('div', { id: 'identity-bar', class: 'badge-bar' });
      const header = document.querySelector('header');
      header.appendChild(bar);
    }
    bar.innerHTML = '';
    const tenantSelect = h('select', { onchange: (e)=> setTenant(e.target.value) },
      ...['tenant-alpha','tenant-bravo'].map(t => h('option', { value: t, selected: state.currentTenantId === t ? 'selected' : null }, t))
    );
    const roleSelect = h('select', { onchange: (e)=> setRole(e.target.value) },
      ...['user','admin'].map(r => h('option', { value: r, selected: state.currentRole === r ? 'selected' : null }, r))
    );
    const netToggle = h('button', { class: 'btn', onclick: ()=> setNetworkOnline(!state.networkOnline) }, state.networkOnline ? 'Network: online' : 'Network: offline');
    bar.append(
      h('span', { class: 'badge pill' }, 'Tenant: '), tenantSelect,
      h('span', { class: 'badge pill' }, 'Role: '), roleSelect,
      netToggle,
      h('span', { class: 'small' }, 'TLS enforced in production; demo is local-only')
    );
  }

  function routeTo(view){
    currentView = view;
    navButtons.forEach(b => b.classList.toggle('active', b.getAttribute('data-view') === view));
    const db = loadDb();
    if (!hasRequiredConsent(db, state.currentTenantId, state.currentUserId) && !['consent','privacy'].includes(view)){
      renderConsent();
      return;
    }
    switch(view){
      case 'consent': renderConsent(); break;
      case 'privacy': renderPrivacy(); break;
      case 'mydata': renderMyData(); break;
      case 'profile': renderProfile(); break;
      case 'deletion': renderDeletion(); break;
      case 'legal': renderLegalArtifacts(); break;
      case 'admin': renderAdminExport(); break;
      case 'audit': renderAuditView(); break;
      case 'outbox': renderOutbox(); break;
      default: renderConsent();
    }
  }

  navButtons.forEach(btn => btn.addEventListener('click', () => routeTo(btn.getAttribute('data-view'))));

  // --------- Views ---------
  function renderConsent(){
    clearApp();
    const db = loadDb();
    const lastCore = latestConsent(db, state.currentTenantId, state.currentUserId, REQUIRED_SCOPE);

    const scopeToggles = SCOPES.map(scope => {
      const last = latestConsent(db, state.currentTenantId, state.currentUserId, scope);
      const granted = last ? last.granted : false;
      const inputId = `scope_${scope}`;
      return h('div', { class: 'card' },
        h('h3', null, `Consent for ${scope}`),
        h('label', { for: inputId }, scope === REQUIRED_SCOPE ? 'Required to use the service' : 'Optional'),
        h('section', { class: 'controls' },
          h('input', { type: 'checkbox', id: inputId, checked: granted ? 'checked' : null }),
          h('span', null, granted ? 'Granted' : 'Not granted')
        )
      );
    });

    const saveBtn = h('button', { class: 'btn', onclick: async ()=>{
      const ua = navigator.userAgent || 'unknown';
      const ip = '127.0.0.1'; // demo only
      for (const scope of SCOPES){
        const checkbox = document.getElementById(`scope_${scope}`);
        const granted = !!checkbox.checked;
        db.consents.push({
          id: generateId('consent'), tenantId: state.currentTenantId, userId: state.currentUserId,
          scope, policyVersion: PRIVACY_POLICY_VERSION, granted, source: 'web', ip, userAgent: ua, createdAt: nowIso()
        });
        await appendAuditEvent(db, state.currentTenantId, state.currentUserId, 'consent.updated', { scope }, { granted, policyVersion: PRIVACY_POLICY_VERSION });
      }
      saveDb(db);
      routeTo('mydata');
    } }, 'Save consent');

    const policyLink = h('div', null,
      h('a', { href: '#', onclick: (e)=>{ e.preventDefault(); routeTo('privacy'); } }, 'Read Privacy Policy (English)')
    );

    appEl.append(
      h('div', { class: 'card' },
        h('h2', null, 'Onboarding consent'),
        h('div', { class: 'alert' }, 'You must accept the required scope to proceed.'),
        h('div', { class: 'grid cols-2' }, scopeToggles),
        h('section', { class: 'controls' }, saveBtn, policyLink),
        lastCore && lastCore.granted ? h('span', { class: 'pill ok' }, `Current: ${REQUIRED_SCOPE} granted`) : h('span', { class: 'pill danger' }, `Current: ${REQUIRED_SCOPE} not granted`)
      )
    );
  }

  function renderPrivacy(){
    clearApp();
    appEl.append(
      h('div', { class: 'card' },
        h('h2', null, `Privacy Policy (v${PRIVACY_POLICY_VERSION})`),
        h('p', null, 'We collect and process personal data for the operation of this service in accordance with the NDPA 2023.'),
        h('ul', null,
          h('li', null, 'We only process what is necessary.'),
          h('li', null, 'You can see, correct, and request deletion of your data.'),
          h('li', null, 'We encrypt data in transit and at rest.'),
          h('li', null, 'Legal artifacts are immutable and preserved.')
        ),
        h('section', { class: 'controls' },
          h('button', { class: 'btn', onclick: ()=> routeTo('consent') }, 'Back to consent')
        )
      )
    );
  }

  function renderMyData(){
    clearApp();
    const db = loadDb();
    const user = db.users.find(u => u.id === state.currentUserId);
    const profile = {
      name: xorBase64Decode(user.tenantId, user.nameCipher),
      email: xorBase64Decode(user.tenantId, user.emailCipher),
      phone: xorBase64Decode(user.tenantId, user.phoneCipher),
      address: xorBase64Decode(user.tenantId, user.addressCipher),
      accountStatus: user.accountStatus
    };

    const myConsents = db.consents.filter(c => c.userId === state.currentUserId && c.tenantId === state.currentTenantId);

    const dataJson = JSON.stringify({
      tenantId: state.currentTenantId,
      userId: state.currentUserId,
      profile,
      consents: myConsents
    }, null, 2);

    const copyBtn = h('button', { class: 'btn', onclick: ()=> copyToClipboard(dataJson) }, 'Copy JSON');
    const downloadBtn = h('button', { class: 'btn', onclick: ()=>{
      if (state.currentRole !== 'admin') { alert('Export restricted to admin/landlord roles.'); return; }
      const blob = new Blob([dataJson], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = h('a', { href: url, download: `dsar_${state.currentTenantId}_${state.currentUserId}.json` });
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } }, 'Download (admin only)');

    appEl.append(
      h('div', { class: 'card' }, h('h2', null, 'My Data (DSAR view)'),
        h('div', { class: 'grid cols-2' },
          h('div', null,
            h('label', null, 'Name'), h('div', null, profile.name),
            h('label', null, 'Email'), h('div', null, profile.email),
            h('label', null, 'Phone'), h('div', null, profile.phone),
            h('label', null, 'Address'), h('div', null, profile.address),
            h('label', null, 'Account status'), h('div', null, profile.accountStatus)
          ),
          h('div', null,
            h('label', null, 'Consent history'),
            h('table', { class: 'table' },
              h('thead', null, h('tr', null, h('th', null, 'Time'), h('th', null, 'Scope'), h('th', null, 'Granted'), h('th', null, 'Version'))),
              h('tbody', null,
                ...myConsents.map(c => h('tr', null, h('td', null, c.createdAt), h('td', null, c.scope), h('td', null, String(c.granted)), h('td', null, c.policyVersion)))
              )
            )
          )
        ),
        h('label', null, 'DSAR JSON'),
        h('code', { class: 'block' }, dataJson),
        h('section', { class: 'controls' }, copyBtn, downloadBtn)
      )
    );
  }

  function renderProfile(){
    clearApp();
    const db = loadDb();
    const user = db.users.find(u => u.id === state.currentUserId);
    const nameInput = h('input', { value: xorBase64Decode(user.tenantId, user.nameCipher) });
    const emailInput = h('input', { value: xorBase64Decode(user.tenantId, user.emailCipher) });
    const phoneInput = h('input', { value: xorBase64Decode(user.tenantId, user.phoneCipher) });
    const addrInput = h('textarea', null, xorBase64Decode(user.tenantId, user.addressCipher));

    const saveBtn = h('button', { class: 'btn', onclick: async ()=>{
      const before = {
        name: xorBase64Decode(user.tenantId, user.nameCipher),
        email: xorBase64Decode(user.tenantId, user.emailCipher),
        phone: xorBase64Decode(user.tenantId, user.phoneCipher),
        address: xorBase64Decode(user.tenantId, user.addressCipher)
      };
      user.nameCipher = xorBase64Encode(user.tenantId, nameInput.value.trim());
      user.emailCipher = xorBase64Encode(user.tenantId, emailInput.value.trim());
      user.phoneCipher = xorBase64Encode(user.tenantId, phoneInput.value.trim());
      user.addressCipher = xorBase64Encode(user.tenantId, addrInput.value.trim());
      saveDb(db);
      await appendAuditEvent(db, state.currentTenantId, state.currentUserId, 'profile.updated', { type: 'user', id: user.id }, { before, after: { name: nameInput.value, email: emailInput.value, phone: phoneInput.value, address: addrInput.value } });
      alert('Profile updated');
      renderMyData();
    } }, 'Save changes');

    appEl.append(
      h('div', { class: 'card' },
        h('h2', null, 'Profile (rectification)'),
        h('div', { class: 'grid cols-2' },
          h('div', null,
            h('label', null, 'Name'), nameInput,
            h('label', null, 'Email'), emailInput
          ),
          h('div', null,
            h('label', null, 'Phone'), phoneInput,
            h('label', null, 'Address'), addrInput
          )
        ),
        h('section', { class: 'controls' }, saveBtn)
      )
    );
  }

  function renderDeletion(){
    clearApp();
    const db = loadDb();
    const user = db.users.find(u => u.id === state.currentUserId);
    const phrase = 'DELETE MY ACCOUNT';
    const confirmInput = h('input', { placeholder: phrase });
    const otpInput = h('input', { placeholder: '2FA code (000000)', inputmode: 'numeric' });

    const submitBtn = h('button', { class: 'btn danger', onclick: async ()=>{
      if (confirmInput.value.trim() !== phrase){ alert('Please type the exact confirmation phrase.'); return; }
      if (otpInput.value.trim() !== '000000'){ alert('Invalid 2FA code.'); return; }
      const req = { id: generateId('erase'), tenantId: state.currentTenantId, userId: state.currentUserId, createdAt: nowIso(), status: 'pending', excluded: ['legal_artifacts'] };
      db.deletionRequests.push(req);
      user.accountStatus = 'deletion-requested';
      saveDb(db);
      await appendAuditEvent(db, state.currentTenantId, state.currentUserId, 'erasure.requested', { type: 'user', id: user.id }, req);
      alert('Deletion request submitted. Legal artifacts will be preserved.');
      renderMyData();
    } }, 'Request deletion');

    appEl.append(
      h('div', { class: 'card' },
        h('h2', null, 'Deletion request (erasure)'),
        h('div', { class: 'alert danger' }, 'Immutable legal artifacts will NOT be deleted.'),
        h('label', null, 'Type the phrase to confirm'), confirmInput,
        h('label', null, '2FA code'), otpInput,
        h('section', { class: 'controls' }, submitBtn)
      )
    );
  }

  function renderLegalArtifacts(){
    clearApp();
    const db = loadDb();
    const rows = filterByTenant(db.legalArtifacts, state.currentTenantId);

    const table = h('table', { class: 'table' },
      h('thead', null, h('tr', null, h('th', null, 'Kind'), h('th', null, 'Title'), h('th', null, 'Digest'), h('th', null, 'Actions'))),
      h('tbody', null,
        ...rows.map(r => h('tr', null,
          h('td', null, r.kind),
          h('td', null, r.title),
          h('td', null, r.pdfDigest),
          h('td', null,
            h('button', { class: 'btn', onclick: ()=> alert('Opened in read-only mode (simulated).') }, 'Open (read-only)'),
            ' ',
            h('button', { class: 'btn readonly lock' }, 'Edit (denied)'),
            ' ',
            h('button', { class: 'btn danger readonly lock' }, 'Delete (denied)')
          )
        ))
      )
    );

    appEl.append(
      h('div', { class: 'card' },
        h('h2', null, 'Legal artifacts (immutable)'),
        h('div', { class: 'small' }, 'Edits and deletions are blocked by policy and DB triggers.'),
        table
      )
    );
  }

  function renderAdminExport(){
    clearApp();
    if (state.currentRole !== 'admin'){
      appEl.append(h('div', { class: 'card' }, h('h2', null, 'Admin Export'), h('div', { class: 'alert danger' }, '403 - Admin/Landlord role required.')));
      return;
    }
    const db = loadDb();
    const users = filterByTenant(db.users, state.currentTenantId);
    const consents = filterByTenant(db.consents, state.currentTenantId);
    const artifacts = filterByTenant(db.legalArtifacts, state.currentTenantId);

    const exportObj = {
      tenantId: state.currentTenantId,
      generatedAt: nowIso(),
      users: users.map(u => ({ id: u.id, name: xorBase64Decode(u.tenantId, u.nameCipher), email: xorBase64Decode(u.tenantId, u.emailCipher), phone: xorBase64Decode(u.tenantId, u.phoneCipher), address: xorBase64Decode(u.tenantId, u.addressCipher), accountStatus: u.accountStatus })),
      consents,
      legalArtifacts: artifacts,
      auditEvents: db.auditEvents.filter(a => a.tenantId === state.currentTenantId)
    };
    const json = JSON.stringify(exportObj, null, 2);

    const downloadBtn = h('button', { class: 'btn', onclick: ()=>{
      const blob = new Blob([json], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = h('a', { href: url, download: `tenant_export_${state.currentTenantId}.json` });
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } }, 'Download export');

    appEl.append(
      h('div', { class: 'card' }, h('h2', null, 'Admin Export (RBAC enforced)'),
        h('label', null, 'Preview'),
        h('code', { class: 'block' }, json),
        h('section', { class: 'controls' }, downloadBtn)
      )
    );
  }

  function renderAuditView(){
    clearApp();
    const db = loadDb();
    const events = db.auditEvents;

    const validateBtn = h('button', { class: 'btn', onclick: async ()=>{
      let prev = '';
      for (const e of events){
        const recomputed = await sha256Hex(JSON.stringify({ tenantId: e.tenantId, actorUserId: e.actorUserId, eventType: e.eventType, target: e.target, snapshot: e.snapshot, createdAt: e.createdAt, prevHash: prev }));
        if (recomputed !== e.hash){ alert(`Hash mismatch at id ${e.id}`); return; }
        prev = e.hash;
      }
      alert('Audit chain validates.');
    } }, 'Validate chain');

    const rows = events.slice().reverse().map(e => h('tr', null,
      h('td', null, String(e.id)),
      h('td', null, e.createdAt),
      h('td', null, e.eventType),
      h('td', null, e.tenantId),
      h('td', null, JSON.stringify(e.target || {})),
      h('td', null, e.hash.slice(0,16) + '…')
    ));

    appEl.append(
      h('div', { class: 'card' },
        h('h2', null, 'Audit log (append-only, hash-chained)'),
        h('section', { class: 'controls' }, validateBtn),
        h('table', { class: 'table' },
          h('thead', null, h('tr', null, h('th', null, 'ID'), h('th', null, 'When'), h('th', null, 'Event'), h('th', null, 'Tenant'), h('th', null, 'Target'), h('th', null, 'Hash'))),
          h('tbody', null, ...rows)
        )
      )
    );
  }

  function renderOutbox(){
    clearApp();
    const db = loadDb();

    const channelSelect = h('select', null,
      h('option', { value: 'sms' }, 'SMS'),
      h('option', { value: 'whatsapp' }, 'WhatsApp')
    );
    const providerSelect = h('select', null,
      h('option', { value: 'twilio' }, 'Twilio'),
      h('option', { value: 'meta' }, 'Meta')
    );
    const toInput = h('input', { placeholder: '+15551234' });
    const bodyInput = h('input', { placeholder: 'Message body' });
    const idempotencyInput = h('input', { placeholder: 'Idempotency key (optional)' });

    const enqueueBtn = h('button', { class: 'btn', onclick: async ()=>{
      const payload = { to: toInput.value.trim(), body: bodyInput.value.trim() };
      if (!payload.to || !payload.body){ alert('Recipient and body required'); return; }
      const key = idempotencyInput.value.trim() || (await sha256Hex(JSON.stringify({ tenantId: state.currentTenantId, payload })));
      if (db.outbox.some(m => m.tenantId === state.currentTenantId && m.idempotencyKey === key)){
        alert('Idempotent: message with this key already exists.'); return;
      }
      db.outbox.push({ id: generateId('msg'), tenantId: state.currentTenantId, channel: channelSelect.value, provider: providerSelect.value, payload, idempotencyKey: key, status: 'pending', attemptCount: 0, notBefore: null, createdAt: nowIso(), lastError: null });
      await appendAuditEvent(db, state.currentTenantId, state.currentUserId, 'outbox.enqueued', { type: 'message' }, { idempotencyKey: key, payload });
      saveDb(db);
      renderOutbox();
    } }, 'Enqueue message');

    const processBtn = h('button', { class: 'btn', onclick: async ()=>{
      await processOutboxBatch();
      renderOutbox();
    } }, 'Process next batch');

    const tableRows = filterByTenant(db.outbox, state.currentTenantId).slice().reverse().map(m => h('tr', null,
      h('td', null, m.channel),
      h('td', null, m.payload.to),
      h('td', null, m.status),
      h('td', null, String(m.attemptCount)),
      h('td', null, m.notBefore ? new Date(m.notBefore).toLocaleString() : ''),
      h('td', null, m.lastError ? m.lastError.slice(0,40)+'…' : '')
    ));

    appEl.append(
      h('div', { class: 'card' }, h('h2', null, 'Outbox (batched, idempotent, retry/backoff)'),
        h('div', { class: 'grid cols-2' },
          h('div', null,
            h('label', null, 'Channel'), channelSelect,
            h('label', null, 'Provider'), providerSelect
          ),
          h('div', null,
            h('label', null, 'Recipient'), toInput,
            h('label', null, 'Body'), bodyInput,
            h('label', null, 'Idempotency key'), idempotencyInput
          )
        ),
        h('section', { class: 'controls' }, enqueueBtn, processBtn),
        h('table', { class: 'table' }, h('thead', null, h('tr', null, h('th', null, 'Channel'), h('th', null, 'To'), h('th', null, 'Status'), h('th', null, 'Attempts'), h('th', null, 'Not before'), h('th', null, 'Last error'))), h('tbody', null, ...tableRows))
      )
    );
  }

  async function processOutboxBatch(){
    const db = loadDb();
    const due = filterByTenant(db.outbox, state.currentTenantId)
      .filter(m => m.status === 'pending' && (!m.notBefore || new Date(m.notBefore) <= new Date()))
      .slice(0, BATCH_SIZE);
    for (const m of due){
      if (!state.networkOnline){
        m.attemptCount += 1;
        m.lastError = 'Network offline';
        const delayMs = Math.min(60_000, 2000 * Math.pow(2, m.attemptCount));
        m.notBefore = new Date(Date.now() + delayMs + Math.floor(Math.random()*500)).toISOString();
        if (m.attemptCount >= MAX_SEND_ATTEMPTS){ m.status = 'dead-letter'; }
        await appendAuditEvent(db, state.currentTenantId, state.currentUserId, 'outbox.attempt_failed', { type: 'message' }, { id: m.id, attempt: m.attemptCount, error: m.lastError });
        continue;
      }
      // Simulate provider send OK
      m.status = 'sent';
      m.attemptCount += 1;
      m.lastError = null;
      m.notBefore = null;
      await appendAuditEvent(db, state.currentTenantId, state.currentUserId, 'outbox.sent', { type: 'message' }, { id: m.id, to: m.payload.to });
    }
    saveDb(db);
  }

  // --------- Boot ---------
  renderIdentityBar();
  routeTo('consent');

})();
