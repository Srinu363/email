// Email Campaign JavaScript - 3-step flow with 10-row paginated tables

const PAGE_SIZE = 10;

let recipients = [];
let deliveryResults = [];
let previewPage = 1;
let previewQuery = '';
let resultsPage = 1;
let resultsQuery = '';
let resultsStatus = 'all';

const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const uploadStatus = document.getElementById('uploadStatus');
const btnUpload = document.getElementById('btnUpload');
const uploadPreview = document.getElementById('uploadPreview');
const previewBody = document.getElementById('previewBody');
const previewPagination = document.getElementById('previewPagination');
const previewCountBadge = document.getElementById('previewCountBadge');
const previewSearch = document.getElementById('previewSearch');

const resultsBody = document.getElementById('resultsBody');
const resultsPagination = document.getElementById('resultsPagination');
const resultsCountBadge = document.getElementById('resultsCountBadge');
const resultsSearch = document.getElementById('resultsSearch');
const resultsStatusFilter = document.getElementById('resultsStatusFilter');

function getVisiblePages(current, total) {
    if (total <= 7) {
        return Array.from({ length: total }, (_, i) => i + 1);
    }
    const pages = [1];
    if (current > 3) pages.push('...');
    for (let p = Math.max(2, current - 1); p <= Math.min(total - 1, current + 1); p++) {
        pages.push(p);
    }
    if (current < total - 2) pages.push('...');
    pages.push(total);
    return pages;
}

function renderPagination(container, totalItems, currentPage, onPageChange) {
    if (!container) return;

    if (totalItems === 0) {
        container.innerHTML = '<span class="pagination-info">Showing 0 of 0 records</span>';
        return;
    }

    const totalPages = Math.max(1, Math.ceil(totalItems / PAGE_SIZE));
    const safePage = Math.min(Math.max(1, currentPage), totalPages);
    const startIdx = (safePage - 1) * PAGE_SIZE + 1;
    const endIdx = Math.min(safePage * PAGE_SIZE, totalItems);
    const pages = getVisiblePages(safePage, totalPages);

    container.innerHTML = `
        <span class="pagination-info">Showing ${startIdx}–${endIdx} of ${totalItems} (Page ${safePage} of ${totalPages})</span>
        <div class="pagination-buttons">
            <button type="button" class="page-btn" data-page="${safePage - 1}" ${safePage <= 1 ? 'disabled' : ''}>Prev</button>
            ${pages.map(p => p === '...'
                ? '<span>...</span>'
                : `<button type="button" class="page-btn ${p === safePage ? 'active' : ''}" data-page="${p}">${p}</button>`
            ).join('')}
            <button type="button" class="page-btn" data-page="${safePage + 1}" ${safePage >= totalPages ? 'disabled' : ''}>Next</button>
        </div>
    `;

    container.querySelectorAll('button.page-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const target = Number(btn.dataset.page);
            if (!Number.isNaN(target) && target >= 1 && target <= totalPages && target !== safePage) {
                onPageChange(target);
            }
        });
    });
}

function renderPreviewTable() {
    if (!previewBody) return;

    const query = previewQuery.trim().toLowerCase();
    const filtered = query
        ? recipients.filter(r =>
            (r.name || '').toLowerCase().includes(query) ||
            (r.email || '').toLowerCase().includes(query)
        )
        : recipients;

    if (previewCountBadge) {
        previewCountBadge.textContent = `${filtered.length} record${filtered.length === 1 ? '' : 's'}`;
    }

    if (filtered.length === 0) {
        previewBody.innerHTML = `<tr><td colspan="3" style="text-align:center;color:#64748b;">No matching recipients found</td></tr>`;
        renderPagination(previewPagination, 0, 1, () => {});
        return;
    }

    const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
    previewPage = Math.min(previewPage, totalPages);
    const start = (previewPage - 1) * PAGE_SIZE;
    const pageRows = filtered.slice(start, start + PAGE_SIZE);

    previewBody.innerHTML = pageRows.map((r, i) => `
        <tr>
            <td>${start + i + 1}</td>
            <td>${escapeHtml(r.name)}</td>
            <td>${escapeHtml(r.email)}</td>
        </tr>
    `).join('');

    renderPagination(previewPagination, filtered.length, previewPage, (newPage) => {
        previewPage = newPage;
        renderPreviewTable();
    });
}

function renderResultsTable() {
    if (!resultsBody) return;

    const query = resultsQuery.trim().toLowerCase();
    const filtered = deliveryResults.filter(r => {
        if (resultsStatus === 'sent' && !r.success) return false;
        if (resultsStatus === 'failed' && r.success) return false;
        if (query) {
            const name = (r.recipient?.name || '').toLowerCase();
            const email = (r.recipient?.email || '').toLowerCase();
            return name.includes(query) || email.includes(query);
        }
        return true;
    });

    if (resultsCountBadge) {
        resultsCountBadge.textContent = `${filtered.length} record${filtered.length === 1 ? '' : 's'}`;
    }

    if (filtered.length === 0) {
        resultsBody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:#64748b;">No delivery records match your filter</td></tr>`;
        renderPagination(resultsPagination, 0, 1, () => {});
        return;
    }

    const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
    resultsPage = Math.min(resultsPage, totalPages);
    const start = (resultsPage - 1) * PAGE_SIZE;
    const pageRows = filtered.slice(start, start + PAGE_SIZE);

    resultsBody.innerHTML = pageRows.map((r, i) => {
        const statusClass = r.success ? 'status-sent' : 'status-failed';
        const statusText = r.success ? 'Sent' : 'Failed';
        return `
            <tr>
                <td>${start + i + 1}</td>
                <td>${escapeHtml(r.recipient?.email || '')}</td>
                <td>${escapeHtml(r.recipient?.name || '')}</td>
                <td><span class="status-badge ${statusClass}" title="${escapeHtml(r.message || '')}">${statusText}</span></td>
                <td>${escapeHtml(r.message || '-')}</td>
                <td>${escapeHtml(r.time || '')}</td>
            </tr>`;
    }).join('');

    renderPagination(resultsPagination, filtered.length, resultsPage, (newPage) => {
        resultsPage = newPage;
        renderResultsTable();
    });
}

function showUpload() {
    document.querySelector('.upload-step').style.display = 'block';
    document.querySelector('.compose-step').style.display = 'none';
    document.querySelector('.results-step').style.display = 'none';

    if (uploadArea) uploadArea.style.display = 'block';
    if (uploadStatus) {
        uploadStatus.innerHTML = '';
        uploadStatus.style.display = 'none';
    }
    if (btnUpload) {
        btnUpload.disabled = recipients.length === 0;
        btnUpload.style.display = recipients.length > 0 ? 'inline-block' : 'none';
    }
    if (uploadPreview) {
        uploadPreview.style.display = recipients.length > 0 ? 'block' : 'none';
        if (recipients.length > 0) renderPreviewTable();
    }
}

// Click & Drag-and-Drop Upload
if (uploadArea && fileInput) {
    uploadArea.addEventListener('click', () => fileInput.click());

    ['dragenter', 'dragover'].forEach(eventName => {
        uploadArea.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            uploadArea.style.borderColor = '#6366f1';
            uploadArea.style.background = '#f0f4ff';
        });
    });

    ['dragleave', 'drop'].forEach(eventName => {
        uploadArea.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            uploadArea.style.borderColor = '#d1d5db';
            uploadArea.style.background = '#f9fafb';
        });
    });

    uploadArea.addEventListener('drop', (e) => {
        const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
        if (file) processFile(file);
    });

    fileInput.addEventListener('change', (e) => {
        const file = e.target.files && e.target.files[0];
        if (file) processFile(file);
        e.target.value = '';
    });
}

if (previewSearch) {
    previewSearch.addEventListener('input', () => {
        previewQuery = previewSearch.value;
        previewPage = 1;
        renderPreviewTable();
    });
}

if (resultsSearch) {
    resultsSearch.addEventListener('input', () => {
        resultsQuery = resultsSearch.value;
        resultsPage = 1;
        renderResultsTable();
    });
}

if (resultsStatusFilter) {
    resultsStatusFilter.addEventListener('change', () => {
        resultsStatus = resultsStatusFilter.value;
        resultsPage = 1;
        renderResultsTable();
    });
}

function processFile(file) {
    const validExtensions = ['.csv', '.xls', '.xlsx', '.xlsm', '.xltx', '.xltm'];
    const dotIndex = file.name.lastIndexOf('.');
    const ext = dotIndex !== -1 ? file.name.toLowerCase().slice(dotIndex) : '';
    if (!validExtensions.includes(ext)) {
        uploadStatus.innerHTML = '<div class="status error">Invalid file type. Please upload a CSV or Excel file (.csv, .xls, .xlsx).</div>';
        uploadStatus.style.display = 'block';
        return;
    }

    const formData = new FormData();
    formData.append('file', file);

    uploadStatus.innerHTML = '<div class="status info">Uploading and validating file...</div>';
    uploadStatus.style.display = 'block';
    if (uploadPreview) uploadPreview.style.display = 'none';
    if (btnUpload) btnUpload.disabled = true;

    fetch('/api/upload', {
        method: 'POST',
        body: formData
    })
    .then(async response => {
        const contentType = response.headers.get('content-type') || '';
        if (!contentType.includes('application/json')) {
            const text = await response.text();
            throw new Error(`Server error (${response.status}): ${text.slice(0, 120)}`);
        }
        return response.json();
    })
    .then(data => {
        if (data.success) {
            recipients = data.recipients || [];
            previewPage = 1;
            previewQuery = '';
            if (previewSearch) previewSearch.value = '';

            const fileLabel = (data.file_type || 'file').toUpperCase();
            uploadStatus.innerHTML = `<div class="status success">✓ ${recipients.length} recipients loaded from ${escapeHtml(fileLabel)} (${escapeHtml(file.name)})</div>`;
            uploadStatus.style.display = 'block';

            if (uploadPreview) {
                renderPreviewTable();
                uploadPreview.style.display = 'block';
            }

            if (btnUpload) {
                btnUpload.disabled = recipients.length === 0;
                btnUpload.textContent = 'Continue to Compose →';
                btnUpload.style.display = 'inline-block';
            }
        } else {
            const errList = Array.isArray(data.errors) && data.errors.length > 0
                ? data.errors.map(e => escapeHtml(e)).join('<br>')
                : escapeHtml(data.error || 'Upload failed');
            uploadStatus.innerHTML = `<div class="status error">${errList}</div>`;
            uploadStatus.style.display = 'block';
            if (btnUpload) {
                btnUpload.disabled = true;
            }
        }
    })
    .catch(err => {
        console.error('Upload error:', err);
        const msg = err instanceof TypeError
            ? 'Network error. Please make sure the server is running and try again.'
            : escapeHtml(err.message || 'Upload failed. Please try again.');
        uploadStatus.innerHTML = `<div class="status error">${msg}</div>`;
        uploadStatus.style.display = 'block';
    });
}

function updateComposePreview() {
    const previewEl = document.getElementById('composePreview');
    const labelEl = document.getElementById('previewRecipientLabel');
    const subjectEl = document.getElementById('subject');
    const bodyEl = document.getElementById('body');
    if (!previewEl || !subjectEl || !bodyEl) return;

    const sample = (recipients && recipients.length > 0)
        ? recipients[0]
        : { name: 'John Doe', email: 'john@example.com' };

    if (labelEl) {
        labelEl.textContent = `(for ${sample.name} <${sample.email}>)`;
    }

    const replaceVars = (str) => str
        .replace(/\{\{\s*name\s*\}\}/gi, sample.name || '')
        .replace(/\{\{\s*email\s*\}\}/gi, sample.email || '');

    const previewSubject = replaceVars(subjectEl.value || '');
    const previewBody = replaceVars(bodyEl.value || '');
    previewEl.innerHTML = `<strong>Subject:</strong> ${escapeHtml(previewSubject)}<br><br>${escapeHtml(previewBody).replace(/\n/g, '<br>')}`;
}

const subjectInputEl = document.getElementById('subject');
const bodyInputEl = document.getElementById('body');
if (subjectInputEl) subjectInputEl.addEventListener('input', updateComposePreview);
if (bodyInputEl) bodyInputEl.addEventListener('input', updateComposePreview);

function showCompose() {
    if (!recipients || recipients.length === 0) {
        alert('Please upload a CSV or Excel file first');
        return;
    }
    const sendBtn = document.getElementById('sendBtn');
    if (sendBtn) sendBtn.style.display = 'inline-block';
    document.querySelector('.upload-step').style.display = 'none';
    document.querySelector('.compose-step').style.display = 'block';
    document.querySelector('.results-step').style.display = 'none';
    updateComposePreview();
}

function showResults() {
    document.querySelector('.upload-step').style.display = 'none';
    document.querySelector('.compose-step').style.display = 'none';
    document.querySelector('.results-step').style.display = 'block';
}

// Send Campaign
function sendCampaign() {
    const subject = document.getElementById('subject').value.trim();
    const body = document.getElementById('body').value.trim();

    if (!recipients || recipients.length === 0) { alert('Please upload recipients first'); return; }
    if (!subject) { alert('Please enter subject'); return; }
    if (!body) { alert('Please enter email body'); return; }

    showResults();

    deliveryResults = [];
    resultsPage = 1;
    resultsQuery = '';
    resultsStatus = 'all';
    if (resultsSearch) resultsSearch.value = '';
    if (resultsStatusFilter) resultsStatusFilter.value = 'all';
    renderResultsTable();

    const progressFill = document.getElementById('fill');
    const progressText = document.getElementById('progressText');
    const currentRecipient = document.getElementById('currentRecipient');
    const summaryDiv = document.getElementById('summary');

    if (currentRecipient) currentRecipient.textContent = `Sending to ${recipients.length} recipients...`;
    if (progressFill) progressFill.style.width = '50%';
    if (progressText) progressText.textContent = `0 / ${recipients.length}`;

    fetch('/api/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            recipients: recipients,
            subject: subject,
            body: body,
            is_html: false
        })
    })
    .then(async r => {
        const contentType = r.headers.get('content-type') || '';
        if (!contentType.includes('application/json')) {
            const text = await r.text();
            throw new Error(`Server error (${r.status}): ${text.slice(0, 120)}`);
        }
        return r.json();
    })
    .then(data => {
        if (data.success) {
            const completedTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
            deliveryResults = (data.results || []).map(r => ({
                ...r,
                time: completedTime
            }));

            renderResultsTable();

            summaryDiv.innerHTML = `
                <strong>${data.summary.sent}</strong> sent &bull;
                <strong>${data.summary.failed}</strong> failed &bull;
                <strong>${data.summary.total}</strong> total
            `;

            if (currentRecipient) currentRecipient.textContent = 'Campaign completed';
            if (progressFill) progressFill.style.width = '100%';
            if (progressText) progressText.textContent = `${data.summary.total} / ${data.summary.total}`;
        } else {
            alert(data.error || 'Failed to send campaign');
            showCompose();
        }
    })
    .catch(err => {
        console.error('Send error:', err);
        const msg = err instanceof TypeError
            ? 'Network error. Please check your connection and try again.'
            : (err.message || 'Failed to send campaign.');
        alert(msg);
        showCompose();
    });
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text == null ? '' : String(text);
    return div.innerHTML;
}

// Initialize
showUpload();
