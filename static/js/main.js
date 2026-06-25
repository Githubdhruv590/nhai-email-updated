// ---------------------
// Quill Initialization
// ---------------------

const quill = new Quill('#editor', {
    theme: 'snow',

    placeholder: 'Write your email here...',

    modules: {
        toolbar: [
            ['bold', 'italic', 'underline'],

            [{ header: [1, 2, 3, false] }],

            [
                { list: 'ordered' },
                { list: 'bullet' }
            ],

            ['link'],

            ['clean']
        ]
    }
});


// ---------------------
// Excel Upload
// ---------------------

document
    .getElementById('recipientFile')
    .addEventListener('change', async function () {

        const file = this.files[0];

        if (!file) return;

        const formData = new FormData();

        formData.append(
            'recipient_file',
            file
        );

        const response = await fetch(
            '/validate-recipients',
            {
                method: 'POST',
                body: formData
            }
        );

        const data = await response.json();

        if (!data.success) {

            alert(data.error);

            return;
        }

        document
            .getElementById('recipientInfo')
            .classList.remove('d-none');

        document
            .getElementById('variablesSection')
            .classList.remove('d-none');

        document
            .getElementById('recipientCount')
            .innerText =
            `${data.recipient_count} Recipients`;

        document
            .getElementById('uploadedFileName')
            .innerText =
            file.name;

        const variableList =
            document.getElementById(
                'variablesList'
            );

        variableList.innerHTML = '';

        data.columns.forEach(column => {

           

            const chip =
                document.createElement('span');

            chip.className =
                'variable-chip';

            chip.innerText =
                `{{${column}}}`;

            chip.dataset.variable =
                `{{${column}}}`;

            variableList.appendChild(
                chip
            );
        });
    });


// ---------------------
// Variable Insert
// ---------------------

document.addEventListener(
    'click',
    function (e) {

        if (
            e.target.classList.contains(
                'variable-chip'
            )
        ) {

            const variable =
                e.target.dataset.variable;

            const range =
                quill.getSelection(true);

            quill.insertText(
                range.index,
                variable
            );
        }
    }
);

// ---------------------
// Preview Button
// ---------------------

document
    .getElementById('previewBtn')
    .addEventListener(
        'click',
        async function () {

            const recipientFile =
                document.getElementById(
                    'recipientFile'
                ).files[0];

            if (!recipientFile) {
                alert('Please select a recipient Excel file first.');
                return;
            }

            const formData = new FormData();
            formData.append(
                'subject',
                document.getElementById('subject').value
            );
            formData.append(
                'body',
                quill.root.innerHTML
            );
            formData.append(
                'recipient_file',
                recipientFile
            );

            try {
                const response = await fetch('/preview', {
                    method: 'POST',
                    body: formData
                });

                const data = await response.json();

                if (!data.success) {
                    alert(data.error || 'Failed to generate preview.');
                    return;
                }

                document.getElementById('previewContent').innerHTML = `
                    <div class="mb-3">
                        <strong>Total Recipients Detected:</strong> 
                        <span class="badge bg-info">${data.total_recipients}</span>
                    </div>
                    <div class="mb-3">
                        <strong>Test Recipient Email:</strong> <code>${data.recipient}</code>
                    </div>
                    <hr>
                    <div class="mb-3">
                        <strong>Subject:</strong> ${data.subject}
                    </div>
                    <hr>
                    <div class="preview-body-container p-3 rounded bg-dark border text-white" style="max-height: 400px; overflow-y: auto;">
                        ${data.body}
                    </div>
                `;

                const modal = new bootstrap.Modal(
                    document.getElementById('previewModal')
                );
                modal.show();
            } catch (e) {
                alert('An error occurred while loading the preview: ' + e.message);
            }
        }
    );


// ---------------------
// Send Emails
// ---------------------

let statusInterval = null;

function startPollingStatus() {
    if (statusInterval) clearInterval(statusInterval);
    
    const statusSection = document.getElementById('statusSection');
    statusSection.classList.remove('d-none');
    
    statusInterval = setInterval(async () => {
        try {
            const response = await fetch('/status');
            const data = await response.json();
            
            const progressBar = document.getElementById('campaignProgressBar');
            const progressPercentage = document.getElementById('progressPercentage');
            const campaignStatusText = document.getElementById('campaignStatusText');
            
            const statTotal = document.getElementById('statTotal');
            const statSent = document.getElementById('statSent');
            const statFailed = document.getElementById('statFailed');
            const logsContainer = document.getElementById('campaignLogs');
            
            statTotal.innerText = data.total;
            statSent.innerText = data.sent;
            statFailed.innerText = data.failed;
            
            const percentage = data.total > 0 ? Math.round(((data.sent + data.failed) / data.total) * 100) : 0;
            progressBar.style.width = `${percentage}%`;
            progressBar.setAttribute('aria-valuenow', percentage);
            progressPercentage.innerText = `${percentage}%`;
            
            if (data.running) {
                campaignStatusText.innerText = "Running";
                campaignStatusText.className = "badge bg-primary";
            } else {
                campaignStatusText.innerText = "Finished";
                campaignStatusText.className = "badge bg-success";
                clearInterval(statusInterval);
                statusInterval = null;
            }
            
            if (data.logs && data.logs.length > 0) {
                logsContainer.innerHTML = '';
                data.logs.forEach(log => {
                    const logEl = document.createElement('div');
                    logEl.className = `log-entry log-${log.status}`;
                    
                    let prefix = ">";
                    if (log.status === "sent") prefix = "✓";
                    else if (log.status === "failed") prefix = "✗";
                    else if (log.status === "info") prefix = "ℹ";
                    
                    let logText = `[${log.time}] ${prefix} ${log.recipient}`;
                    if (log.error) {
                        logText += ` - Error: ${log.error}`;
                    } else if (log.status === "sent") {
                        logText += ` - Sent successfully`;
                    }
                    
                    logEl.innerText = logText;
                    logsContainer.appendChild(logEl);
                });
                
                logsContainer.scrollTop = logsContainer.scrollHeight;
            }
        } catch (error) {
            console.error("Error polling campaign status:", error);
        }
    }, 1000);
}

document
    .getElementById('sendBtn')
    .addEventListener(
        'click',
        async function () {
            const provider = document.getElementById('provider').value;
            const email = document.getElementById('email').value.trim();
            const password = document.getElementById('password').value;
            const subject = document.getElementById('subject').value.trim();
            const body = quill.root.innerHTML.trim();
            const recipientFile = document.getElementById('recipientFile').files[0];

            if (!email) {
                alert('Please enter your sender email address.');
                return;
            }
            if (!password) {
                alert('Please enter your App Password.');
                return;
            }
            if (!recipientFile) {
                alert('Please upload a recipient Excel file.');
                return;
            }
            if (!subject) {
                alert('Please specify a subject (placeholders allowed).');
                return;
            }

            const formData = new FormData();
            formData.append('provider', provider);
            formData.append('email', email);
            formData.append('password', password);
            formData.append('subject', subject);
            formData.append('body', body);
            formData.append('recipient_file', recipientFile);

            const attachments = document.getElementById('attachments').files;
            for (let i = 0; i < attachments.length; i++) {
                formData.append('attachments', attachments[i]);
            }

            try {
                const response = await fetch('/send', {
                    method: 'POST',
                    body: formData
                });

                const data = await response.json();

                if (data.status === "error") {
                    alert(data.message);
                    return;
                }

                startPollingStatus();
            } catch (e) {
                alert('Failed to start campaign: ' + e.message);
            }
        }
    );

// ---------------------
// Initialize on Page Load
// ---------------------
window.addEventListener('DOMContentLoaded', async () => {
    try {
        const response = await fetch('/status');
        const data = await response.json();
        if (data.running) {
            startPollingStatus();
        }
    } catch (e) {
        console.error("Error checking initial status on page load:", e);
    }
});



// ---------------------
// Clickable Stat Cards
// ---------------------

let latestLogs = [];

// Save logs on every poll (patch into existing polling — override startPollingStatus fetch handler)
const _origFetch = window.fetch;
// Instead, we patch latestLogs inside DOMContentLoaded after page load via a wrapper
// Simpler: just duplicate the save in the existing interval via a MutationObserver on statTotal
// Cleanest: patch campaign_status logs via the /status response already being fetched

// We add a second interval that just keeps latestLogs fresh
setInterval(async () => {
    try {
        const r = await fetch('/status');
        const d = await r.json();
        if (d.logs) latestLogs = d.logs;
    } catch(e) {}
}, 1500);

function showEmailListModal(type) {
    let emails = [];
    if (type === 'sent') {
        emails = latestLogs.filter(l => l.status === 'sent').map(l => ({ email: l.recipient, error: '' }));
    } else if (type === 'failed') {
        emails = latestLogs.filter(l => l.status === 'failed').map(l => ({ email: l.recipient, error: l.error || '' }));
    } else {
        emails = latestLogs.filter(l => l.status === 'sent' || l.status === 'failed').map(l => ({ email: l.recipient, error: l.error || '' }));
    }

    const labelMap = { sent: 'Sent', failed: 'Failed', all: 'All' };
    const colorMap = { sent: 'success', failed: 'danger', all: 'primary' };
    document.getElementById('emailListTitle').innerHTML =
        `<span class="badge bg-${colorMap[type]} me-2">${emails.length}</span>${labelMap[type]} Emails`;

    const thead = document.getElementById('emailListHead');
    thead.innerHTML = type === 'failed'
        ? '<tr><th>#</th><th>Email</th><th>Error</th></tr>'
        : '<tr><th>#</th><th>Email</th></tr>';

    const tbody = document.getElementById('emailListBody');
    tbody.innerHTML = '';
    if (emails.length === 0) {
        tbody.innerHTML = `<tr><td colspan="3" class="text-center text-white-50 py-3">No emails in this category yet.</td></tr>`;
    } else {
        emails.forEach((item, idx) => {
            const tr = document.createElement('tr');
            tr.innerHTML = type === 'failed'
                ? `<td>${idx + 1}</td><td><code>${item.email}</code></td><td class="text-danger small">${item.error || '—'}</td>`
                : `<td>${idx + 1}</td><td><code>${item.email}</code></td>`;
            tbody.appendChild(tr);
        });
    }

    document.getElementById('copyEmailsBtn').dataset.listType = type;
    document.getElementById('downloadEmailsBtn').dataset.listType = type;
    new bootstrap.Modal(document.getElementById('emailListModal')).show();
}

document.getElementById('statCardTotal').addEventListener('click', () => showEmailListModal('all'));
document.getElementById('statCardSent').addEventListener('click', () => showEmailListModal('sent'));
document.getElementById('statCardFailed').addEventListener('click', () => showEmailListModal('failed'));

document.getElementById('copyEmailsBtn').addEventListener('click', function () {
    const type = this.dataset.listType;
    const emails = latestLogs
        .filter(l => type === 'all' ? (l.status === 'sent' || l.status === 'failed') : l.status === type)
        .map(l => l.recipient);
    navigator.clipboard.writeText(emails.join('\n')).then(() => {
        const orig = this.innerText;
        this.innerText = 'Copied!';
        setTimeout(() => { this.innerText = orig; }, 2000);
    });
});

document.getElementById('downloadEmailsBtn').addEventListener('click', function () {
    const type = this.dataset.listType;
    const rows = latestLogs
        .filter(l => type === 'all' ? (l.status === 'sent' || l.status === 'failed') : l.status === type)
        .map(l => ({ email: l.recipient, error: l.error || '' }));
    const csv = type === 'failed'
        ? 'Email,Error\n' + rows.map(r => `"${r.email}","${r.error.replace(/"/g, '""')}"`).join('\n')
        : 'Email\n' + rows.map(r => `"${r.email}"`).join('\n');
    const a = Object.assign(document.createElement('a'), {
        href: URL.createObjectURL(new Blob([csv], { type: 'text/csv' })),
        download: `${type}_emails.csv`
    });
    a.click();
});