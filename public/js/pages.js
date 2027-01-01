/* ============================================================================
   YojanaMitra AI — Controllers for Discovery, Detail, Docs DAG, Readiness,
   Manual Application Tracker, and Admin Panel
   ============================================================================ */
document.addEventListener('DOMContentLoaded', () => {
  const page = document.body.dataset.page;
  const esc = YM.escapeHtml;

  // ---------- 1. SCHEME DISCOVERY ----------
  if (document.getElementById('schemesGrid')) {
    const grid = document.getElementById('schemesGrid');
    const qInput = document.getElementById('filterQ');
    const lvlSel = document.getElementById('filterLevel');
    const catSel = document.getElementById('filterCategory');
    const eligSel = document.getElementById('filterEligibility');

    async function loadCategories() {
      const result = await YM.apiFetch('/api/meta');
      if (!result.ok) return;
      (result.data.categories || []).forEach((c) => {
        const opt = document.createElement('option');
        opt.value = c;
        opt.textContent = c;
        catSel.appendChild(opt);
      });
    }

    async function loadSchemes() {
      const params = new URLSearchParams({
        lang: YM.getLang(),
        q: qInput.value.trim(),
        level: lvlSel.value,
        category: catSel.value,
        eligibility: eligSel.value,
      });
      const result = await YM.apiFetch(`/api/schemes?${params}`);
      if (!result.ok) {
        grid.innerHTML = `<div class="alert alert-error" style="grid-column:1/-1;">${esc(result.error)}</div>`;
        return;
      }
      const res = result.data;
      document.getElementById('noProfileNotice').classList.toggle('hidden', res.has_profile);
      document.getElementById('statTotal').textContent = res.summary.total;
      document.getElementById('statElig').textContent = res.summary.eligible;
      document.getElementById('statPot').textContent = res.summary.potentially_eligible;
      document.getElementById('statNot').textContent = res.summary.not_eligible;

      if (!res.schemes.length) {
        grid.innerHTML = `<div class="glass info-card" style="grid-column:1/-1; text-align:center;">No schemes match your current filters.</div>`;
        return;
      }

      grid.innerHTML = res.schemes.map((s) => `
        <article class="glass scheme-card tilt-card">
          <div class="scheme-meta">
            ${YM.statusBadge(s.overall_status)}
            <span class="badge ${s.level === 'central' ? 'badge-central' : 'badge-state'}">${s.level === 'central' ? 'Central' : esc(s.state_scope)}</span>
            <span class="badge" style="background:rgba(255,255,255,0.06); color:#cbd5e1;">${esc(s.category_tag)}</span>
            ${YM.statusBadge(s.verification_status)}
          </div>
          <h3>${esc(s.title)}</h3>
          <p class="muted" style="margin:0; font-size:0.89rem;">${esc(s.summary)}</p>
          <div class="scheme-benefit">${esc(s.benefit)}</div>
          <div class="soft" style="font-size:0.78rem;">
            Rules: <strong style="color:#86efac;">${s.counts.met} Met</strong> ·
            <strong style="color:#fda4af;">${s.counts.not_met} Not Met</strong> ·
            <strong style="color:#fcd34d;">${s.counts.missing} Missing</strong>
            · Match: <strong>${s.match_pct}%</strong>
          </div>
          <div class="scheme-footer">
            <a href="${esc(s.source_url)}" target="_blank" rel="noopener noreferrer" class="soft" style="font-size:0.76rem; text-decoration:underline;">
              Official source ↗ (${esc(s.last_checked_date)})
            </a>
            <a href="/schemes/${s.scheme_id}" class="btn btn-primary btn-sm">${esc(YM.t('btn_view_details', 'Explain Eligibility'))} →</a>
          </div>
        </article>
      `).join('');
      YM.bindTiltCards(grid);
    }

    loadCategories().then(loadSchemes);
    [qInput, lvlSel, catSel, eligSel].forEach((el) => el.addEventListener('input', loadSchemes));
    document.addEventListener('ym:lang-changed', loadSchemes);
  }

  // ---------- 2. SCHEME DETAIL (Explainable Eligibility) ----------
  const detailHost = document.querySelector('[data-scheme-id]');
  if (detailHost) {
    const schemeId = detailHost.dataset.schemeId;

    async function loadDetail() {
      const result = await YM.apiFetch(`/api/schemes/${schemeId}?lang=${YM.getLang()}`);
      if (!result.ok) {
        document.getElementById('detailTitle').textContent = result.status === 404 ? 'Scheme not found' : 'Could not load scheme';
        document.getElementById('detailMinistry').textContent = result.error || '';
        return;
      }
      const res = result.data;
      const s = res.scheme;
      const rd = res.readiness;
      document.getElementById('detailTitle').textContent = s.title;
      document.getElementById('detailMinistry').textContent = s.ministry;
      document.getElementById('detailBadges').innerHTML = `
        ${YM.statusBadge(s.overall_status)}
        <span class="badge ${s.level === 'central' ? 'badge-central' : 'badge-state'}">${s.level === 'central' ? 'Central' : esc(s.state_scope)}</span>
        <span class="badge" style="background:rgba(255,255,255,0.06); color:#cbd5e1;">${esc(s.category_tag)}</span>
        ${YM.statusBadge(s.verification_status)}
      `;
      document.getElementById('detailSummary').textContent = s.summary;
      document.getElementById('detailBenefit').textContent = s.benefit;
      document.getElementById('detailSourceRow').innerHTML = `
        Official source: <a href="${esc(s.source_url)}" target="_blank" rel="noopener noreferrer" style="color:var(--chakra); text-decoration:underline;">${esc(s.source_url)} ↗</a>
        · Last checked: <strong>${esc(s.last_checked_date)}</strong> · Apply mode: ${esc(s.apply_mode)}
      `;
      const vNote = document.getElementById('detailVerifNote');
      if (s.verification_note) {
        vNote.textContent = s.verification_note;
        vNote.classList.remove('hidden');
      }
      document.getElementById('detailApplyLink').href = s.apply_url;
      document.getElementById('detailDocsLink').href = `/documents?scheme_id=${s.scheme_id}`;

      YM.animateRing(
        document.getElementById('detailRingArc'),
        document.getElementById('detailReadinessVal'),
        rd.readiness_score
      );

      document.getElementById('detailRules').innerHTML = s.rules.map((r) => `
        <div class="rule-row ${r.status}">
          <div style="flex:1;">
            <div class="flex-row mb-1">
              ${YM.statusBadge(r.status)}
              <strong style="font-size:0.86rem;">${esc(r.field_name.replace(/_/g, ' '))}</strong>
              ${r.actual_value !== null && r.actual_value !== undefined && r.actual_value !== ''
                ? `<span class="soft" style="font-size:0.78rem;">Your value: <strong>${esc(r.actual_value)}</strong></span>`
                : ''}
            </div>
            <div style="font-size:0.89rem;">${esc(r.explanation)}</div>
            ${r.detail_note ? `<div class="soft" style="font-size:0.78rem; margin-top:3px;">ℹ️ ${esc(r.detail_note)}</div>` : ''}
            ${r.missing_hint ? `<div style="font-size:0.8rem; color:#fcd34d; margin-top:4px;">→ ${esc(r.missing_hint)}</div>` : ''}
          </div>
        </div>
      `).join('');

      document.getElementById('detailDocsPreview').innerHTML = res.documents.nodes.map((d) => `
        <div class="doc-item" style="padding:0.72rem 0.9rem;">
          <div>
            <strong style="font-size:0.88rem;">${d.step_order}. ${esc(d.name)}</strong>
            <div class="soft" style="font-size:0.76rem;">
              Tier ${d.prep_tier} · ~${d.estimated_days} days ${d.depends_on_name ? `· Needs: ${esc(d.depends_on_name)}` : ''}
            </div>
          </div>
          <span class="badge ${d.status === 'ready' ? 'badge-ready' : d.status === 'in_progress' ? 'badge-in_progress' : 'badge-central'}">${esc(d.status.replace('_', ' '))}</span>
        </div>
      `).join('');

      document.getElementById('detailNextSteps').innerHTML = rd.next_steps.map((ns) => `
        <div style="padding:0.55rem 0; border-bottom:1px solid rgba(255,255,255,0.06); font-size:0.86rem;">
          <strong style="color:var(--saffron);">Step ${ns.step}:</strong> ${esc(ns.action)}
        </div>
      `).join('');

      document.getElementById('detailContent').classList.remove('hidden');

      const trackBtn = document.getElementById('btnTrackScheme');
      if (res.application) {
        trackBtn.textContent = `Tracked: ${res.application.status}`;
      }
      trackBtn.onclick = async () => {
        const tr = await YM.apiFetch('/api/applications', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ scheme_id: Number(schemeId), status: 'Preparing', reference_note: 'Added from scheme details' }),
        });
        if (!tr.ok) return YM.toast(tr.error || 'Save your profile first.');
        trackBtn.textContent = `Tracked: ${tr.data.application.status}`;
        YM.toast('Added to your Application Tracker!');
      };
    }

    loadDetail();
    document.addEventListener('ym:lang-changed', loadDetail);
  }

  // ---------- 3. DOCUMENT PLANNER & VISUAL SVG DEPENDENCY FLOW ----------
  if (document.getElementById('docChecklist')) {
    const sel = document.getElementById('docSchemeSelect');
    const urlScheme = new URLSearchParams(window.location.search).get('scheme_id') || '';

    function renderDag(plan) {
      const container = document.getElementById('dagContainer');
      const nodes = plan.nodes || [];
      if (!nodes.length) {
        container.innerHTML = '<p class="soft">No documents linked.</p>';
        return;
      }

      // Group nodes by depth column (Tier flow left -> right)
      const cols = {};
      nodes.forEach((n) => {
        const c = Math.min(3, n.depth || 0);
        cols[c] = cols[c] || [];
        cols[c].push(n);
      });
      const colKeys = Object.keys(cols).map(Number).sort((a, b) => a - b);
      const maxRows = Math.max(...colKeys.map((k) => cols[k].length), 1);

      const nodeW = 225;
      const nodeH = 66;
      const gapX = 72;
      const gapY = 22;
      const padX = 24;
      const padY = 28;
      const width = Math.max(760, padX * 2 + colKeys.length * nodeW + Math.max(0, colKeys.length - 1) * gapX);
      const height = padY * 2 + maxRows * nodeH + Math.max(0, maxRows - 1) * gapY;

      const pos = {};
      colKeys.forEach((ck, ci) => {
        cols[ck].forEach((n, ri) => {
          pos[n.id] = {
            x: padX + ci * (nodeW + gapX),
            y: padY + ri * (nodeH + gapY),
            n,
          };
        });
      });

      const edgesSvg = (plan.edges || []).map((e) => {
        const a = pos[e.from];
        const b = pos[e.to];
        if (!a || !b) return '';
        const x1 = a.x + nodeW;
        const y1 = a.y + nodeH / 2;
        const x2 = b.x;
        const y2 = b.y + nodeH / 2;
        const cx = (x1 + x2) / 2;
        const ready = a.n.status === 'ready';
        return `<path d="M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}" fill="none"
          stroke="${ready ? '#22c55e' : '#ff9933'}" stroke-width="2.2" stroke-opacity="${ready ? '0.9' : '0.65'}"
          marker-end="url(#arrow-${ready ? 'g' : 'o'})" />`;
      }).join('');

      const nodesSvg = nodes.map((n) => {
        const p = pos[n.id];
        if (!p) return '';
        const stroke = n.status === 'ready' ? '#22c55e' : n.status === 'in_progress' ? '#f59e0b' : n.blocked_by_prereq ? '#f43f5e' : '#38bdf8';
        const shortName = n.name.length > 30 ? n.name.slice(0, 29) + '…' : n.name;
        return `
          <g transform="translate(${p.x}, ${p.y})">
            <rect width="${nodeW}" height="${nodeH}" rx="12" fill="#0f2040" stroke="${stroke}" stroke-width="1.8" />
            <text x="12" y="23" fill="#ffd7a6" font-size="10.5" font-weight="700">STEP ${n.step_order} · TIER ${n.prep_tier} (~${n.estimated_days}d)</text>
            <text x="12" y="42" fill="#f8fafc" font-size="12" font-weight="700">${esc(shortName)}</text>
            <text x="12" y="57" fill="${stroke}" font-size="10">${esc(n.status.replace('_', ' ').toUpperCase())}${n.blocked_by_prereq ? ' · WAIT PREREQ' : ''}</text>
          </g>
        `;
      }).join('');

      container.innerHTML = `
        <svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" style="display:block;">
          <defs>
            <marker id="arrow-o" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
              <path d="M0,0 L8,4 L0,8 Z" fill="#ff9933"/>
            </marker>
            <marker id="arrow-g" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
              <path d="M0,0 L8,4 L0,8 Z" fill="#22c55e"/>
            </marker>
          </defs>
          ${edgesSvg}
          ${nodesSvg}
        </svg>
      `;
    }

    async function loadDocs() {
      const sid = sel.value;
      const qs = new URLSearchParams({ lang: YM.getLang() });
      if (sid) qs.set('scheme_id', sid);
      const result = await YM.apiFetch(`/api/documents/plan?${qs}`);
      if (!result.ok) {
        document.getElementById('dagContainer').innerHTML = `<div class="alert alert-error">${esc(result.error)}</div>`;
        document.getElementById('docChecklist').innerHTML = '';
        return;
      }
      const res = result.data;

      if (sel.options.length <= 1) {
        (res.schemes || []).forEach((s) => {
          const opt = document.createElement('option');
          opt.value = s.id;
          opt.textContent = s.title_en;
          sel.appendChild(opt);
        });
        if (urlScheme) sel.value = urlScheme;
      }

      const plan = res.plan;
      document.getElementById('docTotal').textContent = plan.total_docs;
      document.getElementById('docReady').textContent = plan.ready_count;
      document.getElementById('docPending').textContent = plan.total_docs - plan.ready_count;
      document.getElementById('docDays').textContent = `${plan.remaining_estimated_days}d`;

      renderDag(plan);

      const list = document.getElementById('docChecklist');
      list.innerHTML = plan.nodes.map((d) => `
        <div class="doc-item">
          <div style="flex:1;">
            <div class="flex-row mb-1">
              <span class="badge badge-central">Step ${d.step_order} · Tier ${d.prep_tier}</span>
              ${d.is_required ? '<span class="badge badge-state">Required</span>' : '<span class="badge" style="background:rgba(255,255,255,0.06);">Optional</span>'}
              ${d.blocked_by_prereq ? `<span class="badge badge-not_met">Prepare '${esc(d.depends_on_name)}' first</span>` : ''}
            </div>
            <strong style="font-size:0.98rem;">${esc(d.name)}</strong>
            <p class="muted" style="margin:0.25rem 0; font-size:0.84rem;">${esc(d.description)}</p>
            <div class="soft" style="font-size:0.78rem;">
              Authority: ${esc(d.issuing_authority)} · Est. ~${d.estimated_days} days
              ${d.portal_url ? `· <a href="${esc(d.portal_url)}" target="_blank" rel="noopener noreferrer" style="color:var(--chakra); text-decoration:underline;">Portal ↗</a>` : ''}
            </div>
            ${d.is_sensitive_id_note ? `<div style="font-size:0.76rem; color:#bbf7d0; margin-top:4px;">🔒 ${esc(d.is_sensitive_id_note)}</div>` : ''}
          </div>
          <div style="min-width:155px;">
            <select class="doc-status-sel" data-doc-id="${d.id}" aria-label="Status for ${esc(d.name)}">
              <option value="not_started" ${d.status === 'not_started' ? 'selected' : ''}>Not Started</option>
              <option value="in_progress" ${d.status === 'in_progress' ? 'selected' : ''}>In Progress</option>
              <option value="ready" ${d.status === 'ready' ? 'selected' : ''}>Ready</option>
            </select>
          </div>
        </div>
      `).join('');

      list.querySelectorAll('.doc-status-sel').forEach((dropdown) => {
        dropdown.addEventListener('change', async () => {
          const result = await YM.apiFetch('/api/documents/status', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ document_id: Number(dropdown.dataset.docId), status: dropdown.value }),
          });
          if (!result.ok) {
            YM.toast(result.error || 'Please save your profile first!');
            return;
          }
          YM.toast('Document readiness updated!');
          loadDocs();
        });
      });
    }

    if (urlScheme) {
      YM.apiFetch(`/api/documents/plan?lang=${YM.getLang()}`).then((result) => {
        if (result.ok) {
          (result.data.schemes || []).forEach((s) => {
            const opt = document.createElement('option');
            opt.value = s.id;
            opt.textContent = s.title_en;
            sel.appendChild(opt);
          });
          sel.value = urlScheme;
        }
        loadDocs();
      });
    } else {
      loadDocs();
    }
    sel.addEventListener('change', loadDocs);
    document.addEventListener('ym:lang-changed', loadDocs);
  }

  // ---------- 4. APPLICATION READINESS ----------
  if (document.getElementById('readinessList')) {
    async function loadReadiness() {
      const result = await YM.apiFetch(`/api/readiness?lang=${YM.getLang()}`);
      if (!result.ok) {
        document.getElementById('readinessList').innerHTML = `<div class="alert alert-error">${esc(result.error)}</div>`;
        return;
      }
      const res = result.data;
      YM.animateRing(
        document.getElementById('overallRingArc'),
        document.getElementById('overallRingVal'),
        res.overall_readiness_score
      );
      document.getElementById('readinessList').innerHTML = res.reports.map((rep) => `
        <article class="glass mb-2" style="padding:1.25rem;">
          <div class="flex-between">
            <div>
              <div class="scheme-meta mb-1">
                ${YM.statusBadge(rep.overall_status)}
                <span class="badge ${rep.level === 'central' ? 'badge-central' : 'badge-state'}">${rep.level}</span>
                ${YM.statusBadge(rep.verification_status)}
              </div>
              <h3 style="margin:0;">${esc(rep.scheme_title)}</h3>
              <div class="soft" style="font-size:0.82rem;">
                Rules Match: <strong>${rep.rule_match_pct}%</strong> · Docs Ready: <strong>${rep.doc_readiness_pct}%</strong>
              </div>
            </div>
            <div style="text-align:right;">
              <strong style="font-size:1.75rem; color:${rep.readiness_score >= 75 ? '#22c55e' : rep.readiness_score >= 45 ? '#ff9933' : '#f43f5e'};">
                ${rep.readiness_score}%
              </strong>
              <div class="soft" style="font-size:0.72rem;">READINESS</div>
            </div>
          </div>

          <div class="grid-3 mt-2" style="gap:0.9rem;">
            <div class="flat-panel" style="padding:0.85rem;">
              <strong style="font-size:0.82rem; color:var(--amber);">Missing Info (${rep.missing_info.length})</strong>
              <ul style="margin:0.4rem 0 0; padding-left:1.1rem; font-size:0.82rem;" class="muted">
                ${rep.missing_info.length ? rep.missing_info.map((m) => `<li>${esc(m.label)}</li>`).join('') : '<li>All rule fields provided ✓</li>'}
              </ul>
            </div>
            <div class="flat-panel" style="padding:0.85rem;">
              <strong style="font-size:0.82rem; color:var(--chakra);">Incomplete Docs (${rep.incomplete_docs.length})</strong>
              <ul style="margin:0.4rem 0 0; padding-left:1.1rem; font-size:0.82rem;" class="muted">
                ${rep.incomplete_docs.length ? rep.incomplete_docs.slice(0, 4).map((d) => `<li>${esc(d.name)} (${esc(d.status)})</li>`).join('') : '<li>All documents ready ✓</li>'}
              </ul>
            </div>
            <div class="flat-panel" style="padding:0.85rem;">
              <strong style="font-size:0.82rem; color:#fda4af;">Potential Issues (${rep.potential_issues.length})</strong>
              <ul style="margin:0.4rem 0 0; padding-left:1.1rem; font-size:0.82rem;" class="muted">
                ${rep.potential_issues.length ? rep.potential_issues.slice(0, 3).map((i) => `<li>${esc(i.message)}</li>`).join('') : '<li>No major flags ✓</li>'}
              </ul>
            </div>
          </div>

          <div class="flex-between mt-2">
            <span class="soft" style="font-size:0.8rem;">Next: ${esc((rep.next_steps[0] || {}).action || '')}</span>
            <div class="flex-row">
              <a href="/documents?scheme_id=${rep.scheme_id}" class="btn btn-secondary btn-sm">Plan Docs</a>
              <a href="/schemes/${rep.scheme_id}" class="btn btn-primary btn-sm">View Rules</a>
            </div>
          </div>
        </article>
      `).join('');
    }
    loadReadiness();
    document.addEventListener('ym:lang-changed', loadReadiness);
  }

  // ---------- 5. MANUAL APPLICATION TRACKER ----------
  if (document.getElementById('trackerForm')) {
    const schemeSel = document.getElementById('trackScheme');
    const list = document.getElementById('trackerList');

    async function loadTracker() {
      const [sResult, aResult] = await Promise.all([
        YM.apiFetch(`/api/schemes?lang=${YM.getLang()}`),
        YM.apiFetch(`/api/applications?lang=${YM.getLang()}`),
      ]);
      if (!sResult.ok || !aResult.ok) {
        list.innerHTML = `<div class="alert alert-error">${esc(!aResult.ok ? aResult.error : sResult.error)}</div>`;
        return;
      }
      const sRes = sResult.data;
      const aRes = aResult.data;
      if (!schemeSel.options.length) {
        (sRes.schemes || []).forEach((s) => {
          const opt = document.createElement('option');
          opt.value = s.scheme_id;
          opt.textContent = s.title;
          schemeSel.appendChild(opt);
        });
      }
      if (!aRes.has_profile) {
        list.innerHTML = `<div class="alert alert-info">Please <a href="/profile" style="text-decoration:underline; font-weight:700;">create your citizen profile</a> first to track applications.</div>`;
        return;
      }
      if (!aRes.applications.length) {
        list.innerHTML = `<div class="glass info-card" style="text-align:center;">No applications tracked yet. Select a scheme above and click <strong>Save</strong> to begin tracking.</div>`;
        return;
      }
      list.innerHTML = aRes.applications.map((a) => {
        const cls = 'badge-' + a.status.toLowerCase().replace(/\s+/g, '_');
        return `
          <article class="glass mb-2" style="padding:1.2rem;">
            <div class="flex-between">
              <div>
                <div class="scheme-meta mb-1">
                  <span class="badge ${cls}">${esc(a.status)}</span>
                  <span class="badge ${a.level === 'central' ? 'badge-central' : 'badge-state'}">${esc(a.level)}</span>
                </div>
                <h3 style="margin:0;">${esc(a.title_en)}</h3>
                <div class="soft" style="font-size:0.8rem;">
                  ${a.reference_note ? `Note: ${esc(a.reference_note)} · ` : ''}Updated: ${esc(a.updated_at)}
                </div>
              </div>
              <div class="flex-row">
                <a href="${esc(a.apply_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-sm">Portal ↗</a>
                <button type="button" class="btn btn-danger btn-sm" data-del-app="${a.id}">Remove</button>
              </div>
            </div>
            ${a.history && a.history.length ? `
              <div class="mt-2 soft" style="font-size:0.78rem; border-top:1px solid rgba(255,255,255,0.08); padding-top:0.6rem;">
                <strong>History:</strong>
                ${a.history.map((h) => `${esc(h.new_status)} (${esc(h.changed_at)})`).join(' ← ')}
              </div>` : ''}
          </article>
        `;
      }).join('');

      list.querySelectorAll('[data-del-app]').forEach((b) => {
        b.addEventListener('click', async () => {
          const del = await YM.apiFetch(`/api/applications/${b.dataset.delApp}`, { method: 'DELETE' });
          if (!del.ok) return YM.toast(del.error || 'Could not remove application.');
          YM.toast('Removed from tracker.');
          loadTracker();
        });
      });
    }

    document.getElementById('trackerForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const result = await YM.apiFetch('/api/applications', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scheme_id: Number(schemeSel.value),
          status: document.getElementById('trackStatus').value,
          reference_note: document.getElementById('trackNote').value.trim(),
        }),
      });
      if (!result.ok) return YM.toast(result.error || 'Could not update application.');
      document.getElementById('trackNote').value = '';
      YM.toast('Application status saved!');
      loadTracker();
    });

    loadTracker();
  }

  // ---------- 6. ADMIN PANEL ----------
  if (document.getElementById('adminLoginForm')) {
    const loginCard = document.getElementById('adminLoginCard');
    const dashboard = document.getElementById('adminDashboard');
    const logoutBtn = document.getElementById('adminLogoutBtn');
    const loginErr = document.getElementById('adminLoginErr');

    async function loadAdminCatalog() {
      const result = await YM.apiFetch('/api/admin/catalog');
      if (!result.ok) {
        YM.toast(result.error || 'Could not load admin catalog.');
        return;
      }
      const res = result.data;

      const sBody = document.querySelector('#adminSchemesTable tbody');
      sBody.innerHTML = res.schemes.map((s) => `
        <tr>
          <td>${s.id}</td>
          <td><strong>${esc(s.title_en)}</strong><div class="soft">${esc(s.slug)}</div></td>
          <td>${esc(s.level)}<div class="soft">${esc(s.category_tag)}</div></td>
          <td><a href="${esc(s.source_url)}" target="_blank" style="color:var(--chakra);">${esc(s.source_url)}</a><div class="soft">${esc(s.last_checked_date)}</div></td>
          <td>${YM.statusBadge(s.verification_status)}</td>
          <td><button class="btn btn-secondary btn-sm" data-toggle-verif="${s.id}" data-cur="${s.verification_status}">Cycle Verify</button></td>
        </tr>
      `).join('');

      sBody.querySelectorAll('[data-toggle-verif]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const order = ['verified', 'partial', 'unverified'];
          const next = order[(order.indexOf(btn.dataset.cur) + 1) % order.length];
          const upd = await YM.apiFetch(`/api/admin/schemes/${btn.dataset.toggleVerif}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ verification_status: next }),
          });
          if (!upd.ok) return YM.toast(upd.error || 'Update failed.');
          YM.toast(`Verification updated → ${next}`);
          loadAdminCatalog();
        });
      });

      const schemeMap = {};
      const ruleSel = document.getElementById('ruleSchemeSelect');
      const attachSel = document.getElementById('docAttachSchemeSelect');
      ruleSel.innerHTML = '';
      attachSel.innerHTML = '<option value="">None</option>';
      res.schemes.forEach((s) => {
        schemeMap[s.id] = s.title_en;
        ruleSel.innerHTML += `<option value="${s.id}">${esc(s.title_en)}</option>`;
        attachSel.innerHTML += `<option value="${s.id}">${esc(s.title_en)}</option>`;
      });

      const rBody = document.querySelector('#adminRulesTable tbody');
      rBody.innerHTML = res.rules.map((r) => `
        <tr>
          <td>${esc(schemeMap[r.scheme_id] || r.scheme_id)}</td>
          <td><code>${esc(r.field_name)}</code><div class="soft">${esc(r.operator)}</div></td>
          <td><code>${esc(r.rule_value_json)}</code></td>
          <td>${esc(r.explanation_en)}</td>
          <td><button class="btn btn-danger btn-sm" data-del-rule="${r.id}">Delete</button></td>
        </tr>
      `).join('');
      rBody.querySelectorAll('[data-del-rule]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const del = await YM.apiFetch(`/api/admin/rules/${btn.dataset.delRule}`, { method: 'DELETE' });
          if (!del.ok) return YM.toast(del.error || 'Delete failed.');
          YM.toast('Rule deleted.');
          loadAdminCatalog();
        });
      });

      const dBody = document.querySelector('#adminDocsTable tbody');
      const depSel = document.getElementById('docDepSelect');
      depSel.innerHTML = '<option value="">None</option>';
      dBody.innerHTML = res.documents.map((d) => {
        depSel.innerHTML += `<option value="${d.id}">${esc(d.name_en)}</option>`;
        return `
          <tr>
            <td>${d.id}</td>
            <td><code>${esc(d.doc_code)}</code></td>
            <td><strong>${esc(d.name_en)}</strong></td>
            <td>Tier ${d.prep_tier} · ${d.estimated_days}d</td>
            <td>${esc(d.issuing_authority_en)}</td>
          </tr>
        `;
      }).join('');
    }

    async function checkAuth() {
      const result = await YM.apiFetch('/api/admin/me');
      if (!result.ok) {
        loginErr.textContent = result.error || 'Could not verify server status.';
        loginErr.classList.remove('hidden');
        return;
      }
      const me = result.data;
      loginCard.classList.toggle('hidden', me.authenticated);
      dashboard.classList.toggle('hidden', !me.authenticated);
      logoutBtn.classList.toggle('hidden', !me.authenticated);
      if (me.authenticated) loadAdminCatalog();
    }

    document.getElementById('adminLoginForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      loginErr.classList.add('hidden');
      const result = await YM.apiFetch('/api/admin/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: document.getElementById('adminUser').value.trim(),
          password: document.getElementById('adminPass').value,
        }),
      });
      if (!result.ok) {
        loginErr.textContent = result.error || 'Login failed.';
        loginErr.classList.remove('hidden');
        return;
      }
      checkAuth();
    });

    logoutBtn.addEventListener('click', async () => {
      await YM.apiFetch('/api/admin/logout', { method: 'POST' });
      checkAuth();
    });

    document.querySelectorAll('[data-admin-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-admin-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        ['schemes', 'rules', 'documents'].forEach((t) => {
          document.getElementById(`tab-${t}`).classList.toggle('hidden', t !== btn.dataset.adminTab);
        });
      });
    });

    document.getElementById('addSchemeForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = Object.fromEntries(new FormData(e.target).entries());
      const result = await YM.apiFetch('/api/admin/schemes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(fd),
      });
      if (!result.ok) return YM.toast(result.error || 'Could not add scheme.');
      e.target.reset();
      YM.toast('New scheme added!');
      loadAdminCatalog();
    });

    document.getElementById('addRuleForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = Object.fromEntries(new FormData(e.target).entries());
      fd.scheme_id = Number(fd.scheme_id);
      fd.weight = Number(fd.weight || 20);
      const result = await YM.apiFetch('/api/admin/rules', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(fd),
      });
      if (!result.ok) return YM.toast(result.error || 'Could not add rule.');
      e.target.reset();
      YM.toast('Eligibility rule added!');
      loadAdminCatalog();
    });

    document.getElementById('addDocForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = Object.fromEntries(new FormData(e.target).entries());
      fd.estimated_days = Number(fd.estimated_days || 7);
      fd.prep_tier = Number(fd.prep_tier || 1);
      if (!fd.depends_on_doc_id) delete fd.depends_on_doc_id;
      if (!fd.attach_scheme_id) delete fd.attach_scheme_id;
      const result = await YM.apiFetch('/api/admin/documents', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(fd),
      });
      if (!result.ok) return YM.toast(result.error || 'Could not add document.');
      e.target.reset();
      YM.toast('Document added!');
      loadAdminCatalog();
    });

    checkAuth();
  }
});
