(() => {
  'use strict';

  // ---------- Utilities ----------
  const $ = (id) => document.getElementById(id);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function toast(message, type = 'info', timeout = 3600) {
    const container = $('toast-container');
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, timeout);
  }

  function setStatus(ok, text) {
    const pill = $('api-status');
    pill.classList.toggle('ok', !!ok);
    pill.classList.toggle('err', ok === false);
    pill.innerHTML = `<span class="status-dot"></span>${escapeHtml(text)}`;
  }

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function fmtMs(ms) {
    if (ms === null || ms === undefined || Number.isNaN(Number(ms))) return '-';
    const sign = ms < 0 ? '-' : '';
    let v = Math.abs(Math.trunc(ms));
    const h = Math.floor(v / 3600000);
    v %= 3600000;
    const m = Math.floor(v / 60000);
    v %= 60000;
    const s = Math.floor(v / 1000);
    const milli = v % 1000;
    return `${sign}${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')},${String(milli).padStart(3,'0')}`;
  }

  function getSelectedFile(inputId) {
    const input = $(inputId);
    return input && input.files && input.files[0] ? input.files[0] : null;
  }

  function getSelectedFiles(inputId) {
    const input = $(inputId);
    return input && input.files ? Array.from(input.files) : [];
  }

  function setButtonLoading(btn, loading, label) {
    if (!btn) return;
    btn.disabled = loading;
    btn.dataset.originalLabel = btn.dataset.originalLabel || label || btn.textContent;
    btn.textContent = loading ? 'Working...' : (btn.dataset.originalLabel || label);
  }

  function showWarnings(containerId, warnings) {
    const el = $(containerId);
    if (!el) return;
    el.innerHTML = '';
    (warnings || []).forEach(w => {
      const item = document.createElement('div');
      item.className = 'warning-item';
      item.textContent = w;
      el.appendChild(item);
    });
  }

  function parseWarningsHeader(response) {
    const raw = response.headers.get('X-SubtitleForge-Warnings');
    if (!raw) return [];
    try {
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function parseSummaryHeader(response) {
    const raw = response.headers.get('X-SubtitleForge-Summary');
    if (!raw) return null;
    try { return JSON.parse(raw); } catch { return null; }
  }

  async function readError(response) {
    const ct = (response.headers.get('content-type') || '').toLowerCase();
    if (ct.includes('application/json')) {
      try {
        const data = await response.json();
        if (data && data.detail) return String(data.detail);
        return JSON.stringify(data);
      } catch { /* fallthrough */ }
    }
    try {
      const text = await response.text();
      return text || `Request failed (${response.status})`;
    } catch {
      return `Request failed (${response.status})`;
    }
  }

  function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename || 'download';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function filenameFromDisposition(response, fallback) {
    const disp = response.headers.get('Content-Disposition') || '';
    const match = disp.match(/filename="?([^";]+)"?/i);
    return match ? match[1] : fallback;
  }

  async function postForm(url, formData) {
    return fetch(url, { method: 'POST', body: formData });
  }

  // ---------- Navigation ----------
  const viewMeta = {
    dashboard: { title: 'Dashboard', subtitle: 'Process subtitle files locally with professional-grade tools.' },
    convert: { title: 'Convert', subtitle: 'Convert subtitle files between SRT, WebVTT, and ASS formats.' },
    validate: { title: 'Validate', subtitle: 'Check subtitle files for errors, warnings, and readability issues.' },
    timing: { title: 'Timing', subtitle: 'Shift subtitle timing with millisecond precision and preview.' },
    cleanup: { title: 'Cleanup', subtitle: 'Normalize and clean subtitle files with safe, previewable operations.' },
    'merge-split': { title: 'Merge / Split', subtitle: 'Combine multiple subtitle files or split one at timestamp boundaries.' },
    batch: { title: 'Batch', subtitle: 'Run operations across multiple files and download a ZIP result.' },
  };

  function showView(name) {
    $$('.nav-item').forEach(btn => btn.classList.toggle('active', btn.dataset.view === name));
    $$('.view').forEach(v => v.classList.toggle('active', v.id === `view-${name}`));
    const meta = viewMeta[name] || viewMeta.dashboard;
    $('page-title').textContent = meta.title;
    $('page-subtitle').textContent = meta.subtitle;
  }

  $$('.nav-item').forEach(btn => {
    btn.addEventListener('click', () => showView(btn.dataset.view));
  });
  $$('.quick-action[data-goto]').forEach(btn => {
    btn.addEventListener('click', () => showView(btn.dataset.goto));
  });

  // ---------- Dropzones ----------
  function setupDropzone(dropzoneId, inputId, nameId) {
    const zone = $(dropzoneId);
    const input = $(inputId);
    const nameEl = $(nameId);
    if (!zone || !input) return;

    const updateName = () => {
      const f = getSelectedFile(inputId);
      if (nameEl) nameEl.textContent = f ? `${f.name} (${(f.size / 1024).toFixed(1)} KB)` : 'No file selected';
    };

    zone.addEventListener('click', (e) => {
      if (e.target === input) return;
      input.click();
    });
    zone.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        input.click();
      }
    });
    input.addEventListener('change', updateName);

    ['dragenter', 'dragover'].forEach(evt => {
      zone.addEventListener(evt, (e) => { e.preventDefault(); zone.classList.add('dragover'); });
    });
    ['dragleave', 'drop'].forEach(evt => {
      zone.addEventListener(evt, (e) => { e.preventDefault(); zone.classList.remove('dragover'); });
    });
    zone.addEventListener('drop', (e) => {
      const files = e.dataTransfer && e.dataTransfer.files;
      if (files && files.length) {
        input.files = files;
        updateName();
      }
    });
  }

  setupDropzone('convert-dropzone', 'convert-file', 'convert-file-name');
  setupDropzone('validate-dropzone', 'validate-file', 'validate-file-name');
  setupDropzone('timing-dropzone', 'timing-file', 'timing-file-name');
  setupDropzone('cleanup-dropzone', 'cleanup-file', 'cleanup-file-name');
  setupDropzone('split-dropzone', 'split-file', 'split-file-name');

  function setupMultiFileHint(inputId, hintId) {
    const input = $(inputId);
    const hint = $(hintId);
    if (!input || !hint) return;
    input.addEventListener('change', () => {
      const files = getSelectedFiles(inputId);
      if (!files.length) { hint.textContent = 'No files selected.'; return; }
      const total = files.reduce((s, f) => s + f.size, 0);
      hint.textContent = `${files.length} file(s) selected (${(total / 1024).toFixed(1)} KB total)`;
    });
  }
  setupMultiFileHint('merge-files', 'merge-files-hint');
  setupMultiFileHint('batch-files', 'batch-files-hint');

  // ---------- API health ----------
  async function checkHealth() {
    try {
      const res = await fetch('/api/health');
      if (!res.ok) throw new Error('not ok');
      setStatus(true, 'Local API connected');
    } catch {
      setStatus(false, 'API not reachable');
    }
  }

  // ---------- Convert ----------
  $('convert-preview-btn').addEventListener('click', async () => {
    const file = getSelectedFile('convert-file');
    if (!file) { toast('Select a subtitle file first.', 'warn'); return; }
    const btn = $('convert-preview-btn');
    setButtonLoading(btn, true);
    showWarnings('convert-warnings', []);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('target_format', $('convert-target-format').value);
      const src = $('convert-source-format').value;
      if (src) fd.append('source_format', src);
      const res = await postForm('/api/convert/preview', fd);
      if (!res.ok) throw new Error(await readError(res));
      const data = await res.json();
      $('convert-preview').textContent = data.preview || '(empty output)';
      showWarnings('convert-warnings', data.warnings || []);
      if (data.truncated) toast('Preview was truncated for display.', 'warn');
    } catch (err) {
      toast(err.message || 'Preview failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  $('convert-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const file = getSelectedFile('convert-file');
    if (!file) { toast('Select a subtitle file first.', 'warn'); return; }
    const btn = $('convert-submit-btn');
    setButtonLoading(btn, true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('target_format', $('convert-target-format').value);
      const src = $('convert-source-format').value;
      if (src) fd.append('source_format', src);
      const res = await postForm('/api/convert', fd);
      if (!res.ok) throw new Error(await readError(res));
      const warnings = parseWarningsHeader(res);
      showWarnings('convert-warnings', warnings);
      const blob = await res.blob();
      const name = filenameFromDisposition(res, 'converted.srt');
      downloadBlob(blob, name);
      toast(`Converted file downloaded: ${name}`, 'success');
    } catch (err) {
      toast(err.message || 'Conversion failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // ---------- Validate ----------
  function renderValidation(report) {
    const summary = $('validate-summary');
    summary.innerHTML = '';
    const badges = [
      { cls: report.error_count ? 'badge-error' : 'badge-ok', text: `${report.error_count} error(s)` },
      { cls: report.warning_count ? 'badge-warning' : 'badge-neutral', text: `${report.warning_count} warning(s)` },
      { cls: report.info_count ? 'badge-info' : 'badge-neutral', text: `${report.info_count} info` },
      { cls: 'badge-neutral', text: report.format ? `Format: ${report.format.toUpperCase()}` : 'Format: unknown' },
    ];
    badges.forEach(b => {
      const el = document.createElement('span');
      el.className = `badge ${b.cls}`;
      el.textContent = b.text;
      summary.appendChild(el);
    });

    const tbody = $('validate-tbody');
    tbody.innerHTML = '';
    const issues = report.issues || [];
    if (!issues.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="empty-row">No issues found.</td></tr>';
      return;
    }
    issues.forEach(issue => {
      const tr = document.createElement('tr');
      const sev = String(issue.severity || '').toLowerCase();
      tr.innerHTML = `
        <td class="sev-${escapeHtml(sev)}">${escapeHtml(sev.toUpperCase())}</td>
        <td>${escapeHtml(issue.code || '')}</td>
        <td>${escapeHtml(issue.cue_index ?? '-')}</td>
        <td>${escapeHtml(issue.message || '')}</td>
        <td>${escapeHtml(issue.suggestion || '')}</td>
      `;
      tbody.appendChild(tr);
    });
  }

  $('validate-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const file = getSelectedFile('validate-file');
    if (!file) { toast('Select a subtitle file first.', 'warn'); return; }
    const btn = $('validate-submit-btn');
    setButtonLoading(btn, true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const src = $('validate-source-format').value;
      if (src) fd.append('source_format', src);
      const res = await postForm('/api/validate', fd);
      if (!res.ok) throw new Error(await readError(res));
      const report = await res.json();
      renderValidation(report);
      toast('Validation completed.', 'success');
    } catch (err) {
      toast(err.message || 'Validation failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // ---------- Timing ----------
  function renderTimingPreview(rows) {
    const tbody = $('timing-preview-tbody');
    tbody.innerHTML = '';
    if (!rows || !rows.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="empty-row">No cues to preview.</td></tr>';
      return;
    }
    rows.forEach(row => {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td>${escapeHtml(row.index)}</td>
        <td>${escapeHtml(fmtMs(row.before_start_ms))}</td>
        <td>${escapeHtml(fmtMs(row.after_start_ms))}</td>
        <td>${escapeHtml(fmtMs(row.before_end_ms))}</td>
        <td>${escapeHtml(fmtMs(row.after_end_ms))}</td>
        <td>${escapeHtml(row.text || '')}</td>
      `;
      tbody.appendChild(tr);
    });
  }

  $('timing-preview-btn').addEventListener('click', async () => {
    const file = getSelectedFile('timing-file');
    if (!file) { toast('Select a subtitle file first.', 'warn'); return; }
    const btn = $('timing-preview-btn');
    setButtonLoading(btn, true);
    showWarnings('timing-warnings', []);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('offset_ms', String(parseInt($('timing-offset').value || '0', 10)));
      fd.append('dry_run', 'true');
      const src = $('timing-source-format').value;
      if (src) fd.append('source_format', src);
      const res = await postForm('/api/offset', fd);
      if (!res.ok) throw new Error(await readError(res));
      const data = await res.json();
      renderTimingPreview(data.preview || []);
      toast(`Previewed offset for ${data.cue_count ?? 0} cue(s).`, 'success');
    } catch (err) {
      toast(err.message || 'Preview failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  $('timing-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const file = getSelectedFile('timing-file');
    if (!file) { toast('Select a subtitle file first.', 'warn'); return; }
    const btn = $('timing-submit-btn');
    setButtonLoading(btn, true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('offset_ms', String(parseInt($('timing-offset').value || '0', 10)));
      fd.append('dry_run', 'false');
      const src = $('timing-source-format').value;
      if (src) fd.append('source_format', src);
      const res = await postForm('/api/offset', fd);
      if (!res.ok) throw new Error(await readError(res));
      showWarnings('timing-warnings', parseWarningsHeader(res));
      const blob = await res.blob();
      const name = filenameFromDisposition(res, 'offset.srt');
      downloadBlob(blob, name);
      toast(`Adjusted file downloaded: ${name}`, 'success');
    } catch (err) {
      toast(err.message || 'Timing adjustment failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // ---------- Cleanup ----------
  function cleanupOptions(prefix) {
    const p = prefix; // 'clean' or 'batch-clean'
    if (prefix === 'clean') {
      return {
        remove_duplicates: $('clean-remove-duplicates').checked,
        normalize_whitespace: $('clean-normalize-whitespace').checked,
        remove_empty_cues: $('clean-remove-empty').checked,
        trim_text: $('clean-trim-text').checked,
        fix_numbering: $('clean-fix-numbering').checked,
      };
    }
    return {
      remove_duplicates: $('batch-clean-duplicates').checked,
      normalize_whitespace: $('batch-clean-whitespace').checked,
      remove_empty_cues: $('batch-clean-empty').checked,
      trim_text: $('batch-clean-trim').checked,
      fix_numbering: true,
    };
  }

  function appendCleanupOptions(fd, opts) {
    fd.append('remove_duplicates', String(opts.remove_duplicates));
    fd.append('normalize_whitespace', String(opts.normalize_whitespace));
    fd.append('remove_empty_cues', String(opts.remove_empty_cues));
    fd.append('trim_text', String(opts.trim_text));
    fd.append('fix_numbering', String(opts.fix_numbering));
  }

  function renderCleanupPreview(data) {
    const summary = $('cleanup-summary');
    summary.innerHTML = '';
    const stats = data.stats || {};
    const badges = [
      { cls: 'badge-neutral', text: `Original: ${data.original_cue_count ?? '-'}` },
      { cls: 'badge-neutral', text: `Result: ${data.result_cue_count ?? '-'}` },
      { cls: (stats.removed_duplicates || 0) > 0 ? 'badge-warning' : 'badge-neutral', text: `Duplicates removed: ${stats.removed_duplicates || 0}` },
      { cls: (stats.removed_empty_cues || 0) > 0 ? 'badge-warning' : 'badge-neutral', text: `Empty removed: ${stats.removed_empty_cues || 0}` },
    ];
    badges.forEach(b => {
      const el = document.createElement('span');
      el.className = `badge ${b.cls}`;
      el.textContent = b.text;
      summary.appendChild(el);
    });
    const lines = [];
    (data.changes || []).forEach(c => lines.push(`- ${c}`));
    if ((data.warnings || []).length) {
      lines.push('');
      lines.push('Warnings:');
      data.warnings.forEach(w => lines.push(`- ${w}`));
    }
    $('cleanup-preview').textContent = lines.length ? lines.join('\n') : 'No changes.';
  }

  $('cleanup-preview-btn').addEventListener('click', async () => {
    const file = getSelectedFile('cleanup-file');
    if (!file) { toast('Select a subtitle file first.', 'warn'); return; }
    const btn = $('cleanup-preview-btn');
    setButtonLoading(btn, true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const src = $('cleanup-source-format').value;
      if (src) fd.append('source_format', src);
      const opts = cleanupOptions('clean');
      appendCleanupOptions(fd, opts);
      fd.append('dry_run', 'true');
      const res = await postForm('/api/clean', fd);
      if (!res.ok) throw new Error(await readError(res));
      const data = await res.json();
      renderCleanupPreview(data);
      toast('Cleanup preview ready.', 'success');
    } catch (err) {
      toast(err.message || 'Cleanup preview failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  $('cleanup-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const file = getSelectedFile('cleanup-file');
    if (!file) { toast('Select a subtitle file first.', 'warn'); return; }
    const btn = $('cleanup-submit-btn');
    setButtonLoading(btn, true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const src = $('cleanup-source-format').value;
      if (src) fd.append('source_format', src);
      const opts = cleanupOptions('clean');
      appendCleanupOptions(fd, opts);
      fd.append('dry_run', 'false');
      const res = await postForm('/api/clean', fd);
      if (!res.ok) throw new Error(await readError(res));
      const warnings = parseWarningsHeader(res);
      const changesRaw = res.headers.get('X-SubtitleForge-Changes');
      let changes = [];
      try { changes = JSON.parse(changesRaw || '[]'); } catch { changes = []; }
      renderCleanupPreview({
        stats: {},
        original_cue_count: '-',
        result_cue_count: '-',
        changes,
        warnings,
      });
      const blob = await res.blob();
      const name = filenameFromDisposition(res, 'cleaned.srt');
      downloadBlob(blob, name);
      toast(`Cleaned file downloaded: ${name}`, 'success');
    } catch (err) {
      toast(err.message || 'Cleanup failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // ---------- Merge ----------
  $('merge-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const files = getSelectedFiles('merge-files');
    if (files.length < 2) { toast('Select at least two subtitle files to merge.', 'warn'); return; }
    const btn = $('merge-submit-btn');
    setButtonLoading(btn, true);
    showWarnings('merge-split-warnings', []);
    try {
      const fd = new FormData();
      files.forEach(f => fd.append('files', f));
      fd.append('output_format', $('merge-output-format').value);
      const src = $('merge-source-format').value;
      if (src) fd.append('source_format', src);
      const res = await postForm('/api/merge', fd);
      if (!res.ok) throw new Error(await readError(res));
      showWarnings('merge-split-warnings', parseWarningsHeader(res));
      const blob = await res.blob();
      const name = filenameFromDisposition(res, 'merged.srt');
      downloadBlob(blob, name);
      toast(`Merged file downloaded: ${name}`, 'success');
    } catch (err) {
      toast(err.message || 'Merge failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // ---------- Split ----------
  $('split-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const file = getSelectedFile('split-file');
    if (!file) { toast('Select a subtitle file first.', 'warn'); return; }
    const points = $('split-points').value.trim();
    if (!points) { toast('Enter split points in milliseconds.', 'warn'); return; }
    const btn = $('split-submit-btn');
    setButtonLoading(btn, true);
    showWarnings('merge-split-warnings', []);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('split_points_ms', points);
      const outFmt = $('split-output-format').value;
      if (outFmt) fd.append('output_format', outFmt);
      const res = await postForm('/api/split', fd);
      if (!res.ok) throw new Error(await readError(res));
      showWarnings('merge-split-warnings', parseWarningsHeader(res));
      const blob = await res.blob();
      const name = filenameFromDisposition(res, 'split.zip');
      downloadBlob(blob, name);
      toast(`Split archive downloaded: ${name}`, 'success');
    } catch (err) {
      toast(err.message || 'Split failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // ---------- Batch ----------
  function updateBatchOptionVisibility() {
    const op = $('batch-operation').value;
    $('batch-target-wrap').style.display = op === 'convert' ? '' : 'none';
    $('batch-offset-wrap').style.display = op === 'offset' ? '' : 'none';
    $('batch-clean-wrap').style.display = op === 'clean' ? '' : 'none';
  }
  $('batch-operation').addEventListener('change', updateBatchOptionVisibility);
  updateBatchOptionVisibility();

  function renderBatchSummary(summary) {
    const bar = $('batch-summary');
    bar.innerHTML = '';
    if (!summary) return;
    [
      { cls: 'badge-neutral', text: `Total: ${summary.total}` },
      { cls: 'badge-ok', text: `Succeeded: ${summary.succeeded}` },
      { cls: summary.failed ? 'badge-error' : 'badge-neutral', text: `Failed: ${summary.failed}` },
    ].forEach(b => {
      const el = document.createElement('span');
      el.className = `badge ${b.cls}`;
      el.textContent = b.text;
      bar.appendChild(el);
    });
  }

  function renderBatchRowsFromReport(report) {
    const tbody = $('batch-tbody');
    tbody.innerHTML = '';
    const results = (report && report.results) || [];
    if (!results.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="empty-row">No per-file results available.</td></tr>';
      return;
    }
    results.forEach(r => {
      const tr = document.createElement('tr');
      const status = r.success ? '<span class="sev-info">OK</span>' : '<span class="sev-error">FAIL</span>';
      tr.innerHTML = `
        <td>${status}</td>
        <td>${escapeHtml(r.source_name || '')}</td>
        <td>${escapeHtml(r.output_name || '-')}</td>
        <td>${escapeHtml(r.message || '')}</td>
      `;
      tbody.appendChild(tr);
    });
  }

  async function readBatchReportFromZipBlob(blob) {
    // Use JSZip-like approach? Not available. Instead we rely on summary header and show basic rows.
    // For a full report, the ZIP contains batch-report.json; we can't parse zip in-browser without a lib.
    // So we show summary from header and a note.
    return null;
  }

  $('batch-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const files = getSelectedFiles('batch-files');
    if (!files.length) { toast('Select at least one file.', 'warn'); return; }
    const op = $('batch-operation').value;
    const btn = $('batch-submit-btn');
    setButtonLoading(btn, true);
    try {
      const fd = new FormData();
      files.forEach(f => fd.append('files', f));
      fd.append('operation', op);
      if (op === 'convert') fd.append('target_format', $('batch-target-format').value);
      if (op === 'offset') fd.append('offset_ms', String(parseInt($('batch-offset-ms').value || '0', 10)));
      if (op === 'clean') {
        appendCleanupOptions(fd, {
          remove_duplicates: $('batch-clean-duplicates').checked,
          normalize_whitespace: $('batch-clean-whitespace').checked,
          remove_empty_cues: $('batch-clean-empty').checked,
          trim_text: $('batch-clean-trim').checked,
          fix_numbering: true,
        });
      }
      const res = await postForm('/api/batch', fd);
      if (!res.ok) throw new Error(await readError(res));
      const summary = parseSummaryHeader(res);
      renderBatchSummary(summary);
      // We can't parse ZIP client-side without dependency; show summary and instruct user.
      const tbody = $('batch-tbody');
      tbody.innerHTML = '';
      if (summary) {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td colspan="4" class="empty-row">Batch completed. Total ${summary.total}, succeeded ${summary.succeeded}, failed ${summary.failed}. See <code>batch-report.json</code> inside the downloaded ZIP for per-file details.</td>`;
        tbody.appendChild(tr);
      }
      const blob = await res.blob();
      const name = filenameFromDisposition(res, 'subtitleforge-batch.zip');
      downloadBlob(blob, name);
      toast(`Batch ZIP downloaded: ${name}`, 'success');
    } catch (err) {
      toast(err.message || 'Batch processing failed.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // ---------- Init ----------
  checkHealth();
})();
