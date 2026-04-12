/**
 * AI-CFD Copilot — Frontend Application Logic
 *
 * Handles NL instruction → API calls → result rendering → 
 * draft preview → correction capture → gate status.
 */

const API_BASE = '/api/v1/copilot';

// ═══════════════════════════════════════════════════════════
//  State
// ═══════════════════════════════════════════════════════════

const state = {
    lastExecutionId: null,
    lastDraftId: null,
    draftSections: [],
    originalExplanations: {},  // section_id → original text
    isLoading: false,
};

// ═══════════════════════════════════════════════════════════
//  API Helpers
// ═══════════════════════════════════════════════════════════

async function apiPost(path, body) {
    const res = await fetch(`${API_BASE}${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || `API error ${res.status}`);
    }
    return res.json();
}

async function apiGet(path) {
    const res = await fetch(`${API_BASE}${path}`);
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || `API error ${res.status}`);
    }
    return res.json();
}

// ═══════════════════════════════════════════════════════════
//  Tab Switching
// ═══════════════════════════════════════════════════════════

function switchTab(tabName) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');

    document.getElementById('tab-results').style.display = tabName === 'results' ? '' : 'none';
    document.getElementById('tab-gates').style.display = tabName === 'gates' ? '' : 'none';
    document.getElementById('tab-corrections').style.display = tabName === 'corrections' ? '' : 'none';
}

// ═══════════════════════════════════════════════════════════
//  Toast Notifications
// ═══════════════════════════════════════════════════════════

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
    toast.innerHTML = `<span>${icons[type] || ''}</span> ${message}`;
    
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

// ═══════════════════════════════════════════════════════════
//  Loading State
// ═══════════════════════════════════════════════════════════

function setLoading(loading) {
    state.isLoading = loading;
    const btn = document.getElementById('btn-send');
    if (loading) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span>';
    } else {
        btn.disabled = false;
        btn.innerHTML = '<span>▶</span>';
    }
}

// ═══════════════════════════════════════════════════════════
//  Handle NL Instruction
// ═══════════════════════════════════════════════════════════

async function handleInstruct() {
    const text = document.getElementById('nl-input').value.trim();
    const casePath = document.getElementById('case-path').value.trim();

    if (!text) { showToast('Please enter an instruction', 'warning'); return; }
    if (!casePath) { showToast('Please enter a case path', 'warning'); return; }

    setLoading(true);
    try {
        const data = await apiPost('/instruct', { text, case_path: casePath });

        state.lastExecutionId = data.plan_id;
        renderActionPlan(data);
        document.getElementById('btn-teach').disabled = false;

        showToast(
            `Planned: ${data.steps.length} execution step(s)`,
            'success'
        );

        // Update parse confidence
        const conf = document.getElementById('parse-confidence');
        const confidenceValue = data.source_instruction.parse_confidence || 1.0;
        const intentValue = data.source_instruction.intent || 'visualize';
        conf.textContent = `Confidence: ${(confidenceValue * 100).toFixed(0)}% · ${intentValue}`;

    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        setLoading(false);
    }
}

// ═══════════════════════════════════════════════════════════
//  Render Action Plan
// ═══════════════════════════════════════════════════════════

function renderActionPlan(data) {
    state.lastActionPlan = data; // store locally
    document.getElementById('empty-results').style.display = 'none';
    const container = document.getElementById('results-container');
    container.style.display = '';
    container.innerHTML = '';

    // Summary card
    if (data.source_instruction) {
        const ambiguities = data.source_instruction.ambiguities || [];
        const warnHtml = ambiguities.map(w => `<div style="color:var(--accent-warning);font-size:12px">⚠️ ${w}</div>`).join('');
        container.innerHTML += `
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Parsed Execution Plan</span>
                    <span class="card-badge badge-info">${data.source_instruction.intent}</span>
                </div>
                <div class="card-body">Target Fields: ${data.source_instruction.target_fields.join(", ") || "None"}</div>
                <div class="card-body">Target Patches: ${data.source_instruction.target_patches.join(", ") || "None"}</div>
                ${warnHtml ? `<div class="card-body" style="border-top:1px solid #333;margin-top:8px;padding-top:8px">${warnHtml}</div>` : ''}
                <div class="card-body" style="border-top:1px solid #333;margin-top:8px;padding-top:8px">
                    <label style="display:flex;align-items:center;gap:8px;font-size:12px;color:var(--text-secondary);margin-bottom:8px;cursor:pointer">
                        <input type="checkbox" id="chk-engineer-auth" style="accent-color:var(--accent-primary)">
                        <span>🔓 Engineer Authorization (required for solver execution)</span>
                    </label>
                    <button id="btn-execute-plan" class="btn" onclick="handleExecutePlan()" style="width:100%;margin-top:4px">⚡ Execute Plan</button>
                </div>
            </div>
        `;
    }

    // Step results
    for (const step of data.steps) {
        const iconClass = step.expected_output_type === 'chart' ? 'chart' :
                         step.expected_output_type === 'table' ? 'table' :
                         step.expected_output_type === 'metric' ? 'metric' : 'chart';
        
        const iconEmoji = step.step_type.includes('chart') || step.step_type.includes('plot') ? '📊' :
                         step.step_type.includes('table') ? '📋' :
                         step.step_type.includes('metric') ? '📐' : '⚙️';

        container.innerHTML += `
            <div class="result-item" id="result-item-${step.step_id}">
                <div class="result-icon ${iconClass}">${iconEmoji}</div>
                <div class="result-content">
                    <div class="result-title">${step.step_id} - ${step.step_type}</div>
                    <div class="result-desc">${step.description}</div>
                    <div class="result-desc" style="margin-top:4px;font-size:11px;color:var(--text-tertiary)">
                        ${step.fields.length ? `Fields: [${step.fields.join(',')}]` : ''}
                        ${step.patches.length ? `Patches: [${step.patches.join(',')}]` : ''}
                    </div>
                </div>
                <span class="card-badge badge-pass" id="badge-${step.step_id}">Queue</span>
            </div>
        `;
    }
}

// ═══════════════════════════════════════════════════════════
//  Handle Execution Plan
// ═══════════════════════════════════════════════════════════
async function handleExecutePlan() {
    if (!state.lastActionPlan) return;
    
    const btn = document.getElementById('btn-execute-plan');
    if(btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Executing...';
    }
    
    // Set all badges to running
    for (const step of state.lastActionPlan.steps) {
        const badge = document.getElementById(`badge-${step.step_id}`);
        if(badge) {
            badge.className = "card-badge badge-warn";
            badge.textContent = "Running";
        }
    }
    
    const engineerAuth = document.getElementById('chk-engineer-auth')?.checked || false;
    
    setLoading(true);
    try {
        const data = await apiPost('/execute', { 
            plan: state.lastActionPlan,
            engineer_authorized: engineerAuth,
        });

        // Handle governance-blocked responses (no steps executed)
        if (!data.success && data.step_results.length === 0) {
            const container = document.getElementById('results-container');
            container.innerHTML += `
                <div class="card" style="border-left:3px solid var(--accent-danger);margin-top:12px">
                    <div class="card-header">
                        <span class="card-title">Governance Block</span>
                        <span class="card-badge badge-fail">BLOCKED</span>
                    </div>
                    <div class="card-body" style="color:var(--accent-danger)">${data.summary_explanation}</div>
                </div>
            `;
            // Render warnings
            for (const warn of data.warnings || []) {
                container.innerHTML += `
                    <div class="card" style="border-left:3px solid var(--accent-warning);margin-top:4px">
                        <div class="card-body" style="font-size:12px">⚠️ ${warn}</div>
                    </div>
                `;
            }
            showToast('Execution blocked by governance gate', 'warning');
            return;
        }

        // Update the rendered list for executed steps
        for (const stepres of data.step_results) {
            const badge = document.getElementById(`badge-${stepres.step_id}`);
            if (badge) {
                badge.className = `card-badge ${stepres.success ? 'badge-pass' : 'badge-fail'}`;
                badge.textContent = stepres.success ? 'Passed' : 'Failed';
            }
            const item = document.getElementById(`result-item-${stepres.step_id}`);
            if (stepres.artifact_path) {
                item.querySelector('.result-content').innerHTML += `<div class="result-desc" style="margin-top:4px;color:var(--text-secondary)"><code>${stepres.artifact_path}</code></div>`;
            }
            if (stepres.explanation_draft) {
                item.querySelector('.result-content').innerHTML += `<div class="result-desc" style="margin-top:4px;color:${stepres.success ? 'var(--text-secondary)' : 'var(--accent-danger)'};font-size:11px;">🔍 ${stepres.explanation_draft}</div>`;
            }
        }
        
        // Render governance warnings inline
        if (data.warnings && data.warnings.length > 0) {
            const container = document.getElementById('results-container');
            for (const warn of data.warnings) {
                container.innerHTML += `
                    <div class="card" style="border-left:3px solid var(--accent-warning);margin-top:4px">
                        <div class="card-body" style="font-size:12px">${warn}</div>
                    </div>
                `;
            }
        }
        
        showToast(
            `Execution ${data.success ? 'Successful' : 'Failed'}`,
            data.success ? 'success' : 'error'
        );
        state.lastExecutionId = data.plan_id;
        
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        if(btn) {
            btn.disabled = false;
            btn.innerHTML = '⚡ Execution Complete';
        }
        setLoading(false);
    }
}

// ═══════════════════════════════════════════════════════════
//  Handle Teach Cycle
// ═══════════════════════════════════════════════════════════

async function handleTeachCycle() {
    if (!state.lastExecutionId) {
        showToast('No execution result to assemble', 'warning');
        return;
    }

    const btn = document.getElementById('btn-teach');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Assembling...';

    try {
        // Build a lightweight ExecutionResult from the last execution state
        const lastExecResult = {
            plan_id: state.lastExecutionId,
            success: true,
            step_results: state.lastActionPlan ? state.lastActionPlan.steps.map(s => ({
                step_id: s.step_id,
                success: true,
                artifact_type: s.expected_output_type,
                artifact_path: `/workspace/output/${s.step_id}.png`,
                explanation_draft: `Auto-generated result for ${s.description}`,
            })) : [],
            charts_generated: 0,
            tables_generated: 0,
            metrics_extracted: 0,
            summary_explanation: "Execution completed.",
            warnings: [],
        };
        
        const data = await apiPost('/auto-report', {
            execution_result: lastExecResult,
            case_id: document.getElementById('case-path').value.trim() || 'auto',
        });

        // Map TeachCycleResult to rendering format
        const draft = data.draft || {};
        const sections = draft.sections || [];
        
        state.lastDraftId = draft.draft_id || 'unknown';
        state.draftSections = sections;

        // Store originals for diff
        state.originalExplanations = {};
        sections.forEach(s => {
            state.originalExplanations[s.section_id] = s.explanation_text || '';
        });

        // Convert to the expected render format
        const renderData = {
            draft_id: draft.draft_id || state.lastExecutionId,
            all_gates_passed: data.all_gates_passed || false,
            total_charts: draft.total_charts || 0,
            total_tables: draft.total_tables || 0,
            chart_completeness: draft.chart_completeness || 0,
            table_completeness: draft.table_completeness || 0,
            draft_sections: sections.map((s, i) => ({
                section_id: s.section_id || `s${i}`,
                order: s.order || i + 1,
                title: s.title || `Section ${i + 1}`,
                charts_count: s.charts_count || 0,
                tables_count: s.tables_count || 0,
                complete: s.complete || false,
                explanation_text: s.explanation_text || '',
            })),
        };
        
        renderDraft(renderData);
        renderGates(data.gate_results || []);

        document.getElementById('btn-submit-corrections').disabled = false;

        showToast(
            data.all_gates_passed ? 'Draft assembled — all gates passed ✅' : 'Draft assembled — some gates need attention',
            data.all_gates_passed ? 'success' : 'warning'
        );

    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = 'Assemble Draft';
    }
}

// ═══════════════════════════════════════════════════════════
//  Render Draft Sections
// ═══════════════════════════════════════════════════════════

function renderDraft(data) {
    document.getElementById('empty-draft').style.display = 'none';
    const container = document.getElementById('draft-sections');
    container.style.display = '';
    container.innerHTML = '';

    // Completeness bar
    container.innerHTML += `
        <div class="card">
            <div class="card-header">
                <span class="card-title">Draft #${data.draft_id.substring(0, 8)}</span>
                <span class="card-badge ${data.all_gates_passed ? 'badge-pass' : 'badge-warn'}">
                    ${data.all_gates_passed ? 'Gates Passed' : 'Gates Pending'}
                </span>
            </div>
            <div class="card-body">
                Charts: ${data.total_charts} (${(data.chart_completeness * 100).toFixed(0)}% complete) · 
                Tables: ${data.total_tables} (${(data.table_completeness * 100).toFixed(0)}% complete)
            </div>
        </div>
    `;

    // Sections
    for (const section of data.draft_sections) {
        const sectionId = `section-${section.section_id}`;
        container.innerHTML += `
            <div class="section-card">
                <div class="section-header" onclick="toggleSection('${sectionId}')">
                    <div class="section-label">
                        <span class="section-order">#${section.order}</span>
                        <span class="section-name">${section.title}</span>
                    </div>
                    <div class="section-stats">
                        <span>📊 ${section.charts_count}</span>
                        <span>📋 ${section.tables_count}</span>
                        <span class="card-badge ${section.complete ? 'badge-pass' : 'badge-warn'}" style="font-size:10px">
                            ${section.complete ? '✓' : '○'}
                        </span>
                    </div>
                </div>
                <div class="section-body" id="${sectionId}">
                    <label style="font-size:11px;color:var(--text-tertiary);font-weight:500;margin-bottom:4px;display:block">
                        Explanation Text <span style="color:var(--accent-primary)">(editable)</span>
                    </label>
                    <textarea class="explanation-edit" 
                        data-section-id="${section.section_id}"
                        data-original="${encodeURIComponent(section.explanation_text)}"
                    >${section.explanation_text}</textarea>
                </div>
            </div>
        `;
    }
}

function toggleSection(sectionId) {
    const body = document.getElementById(sectionId);
    body.classList.toggle('open');
}

// ═══════════════════════════════════════════════════════════
//  Render Gates
// ═══════════════════════════════════════════════════════════

function renderGates(gateResults) {
    const grid = document.getElementById('gate-grid');
    grid.innerHTML = '';

    for (const gate of gateResults) {
        const statusClass = gate.passed ? 'passed' : 'failed';
        const statusIcon = gate.passed ? '✅' : '❌';
        
        grid.innerHTML += `
            <div class="gate-card ${statusClass}">
                <div class="gate-id">${gate.gate_id}</div>
                <div class="gate-name">${gate.gate_name}</div>
                <div class="gate-status">${statusIcon}</div>
                ${gate.checks_failed.length ? `<div style="font-size:10px;color:var(--accent-danger);margin-top:4px">${gate.checks_failed.join(', ')}</div>` : ''}
            </div>
        `;
    }
}

// ═══════════════════════════════════════════════════════════
//  Handle Correction Submission
// ═══════════════════════════════════════════════════════════

async function handleSubmitCorrections() {
    if (!state.lastDraftId) {
        showToast('No draft to correct', 'warning');
        return;
    }

    // Collect modifications from editable textareas
    const modifications = [];
    document.querySelectorAll('.explanation-edit').forEach(textarea => {
        const sectionId = textarea.dataset.sectionId;
        const original = decodeURIComponent(textarea.dataset.original);
        const current = textarea.value;

        if (current !== original) {
            modifications.push({
                section_id: sectionId,
                field: 'explanation_text',
                old_value: original,
                new_value: current,
            });
        }
    });

    if (modifications.length === 0) {
        showToast('No modifications detected', 'info');
        return;
    }

    const btn = document.getElementById('btn-submit-corrections');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Capturing...';

    try {
        const data = await apiPost('/corrections', {
            draft_id: state.lastDraftId,
            modifications: modifications,
            engineer_name: 'Engineer',
            rationale: '',
        });

        renderCorrections(data);
        switchTab('corrections');

        showToast(
            `${data.total_corrections} correction(s) captured`,
            data.total_corrections > 0 ? 'success' : 'info'
        );

    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = 'Submit Corrections';
    }
}

// ═══════════════════════════════════════════════════════════
//  Render Corrections
// ═══════════════════════════════════════════════════════════

function renderCorrections(data) {
    document.getElementById('empty-corrections').style.display = 'none';
    const container = document.getElementById('corrections-container');
    container.style.display = '';
    container.innerHTML = '';

    // Summary
    container.innerHTML += `
        <div class="card">
            <div class="card-header">
                <span class="card-title">${data.total_corrections} Correction(s)</span>
                <span class="card-badge ${data.gate_passed ? 'badge-pass' : 'badge-warn'}">
                    G4: ${data.gate_passed ? 'Pass' : 'Advisory'}
                </span>
            </div>
            <div class="card-body">
                Pending rationale: ${data.pending_rationale_count} · 
                Promotion candidates: ${data.promotion_candidates.length}
            </div>
        </div>
    `;

    // Correction items
    for (const corr of data.corrections) {
        container.innerHTML += `
            <div class="correction-item ${corr.has_rationale ? 'has-rationale' : ''}">
                <div class="correction-type">${corr.correction_type} · ${corr.scope} · ${corr.impact}</div>
                <div class="correction-desc">${corr.error_description}</div>
                <div class="correction-meta">
                    ID: <code>${corr.correction_id.substring(0, 8)}</code>
                    ${!corr.has_rationale ? ' · ⚠️ Rationale pending' : ''}
                </div>
            </div>
        `;
    }

    // Promotion candidates
    if (data.promotion_candidates.length > 0) {
        container.innerHTML += '<div style="margin-top:16px"><div class="card-title" style="margin-bottom:8px">🔄 Promotion Candidates</div></div>';
        for (const promo of data.promotion_candidates) {
            container.innerHTML += `
                <div class="card" style="border-left:3px solid var(--accent-secondary)">
                    <div class="card-header">
                        <span class="card-title">${promo.correction_type}</span>
                        <span class="card-badge badge-info">${promo.scope}</span>
                    </div>
                    <div class="card-body">${promo.description}</div>
                </div>
            `;
        }
    }

    // Warnings
    for (const warn of data.warnings || []) {
        container.innerHTML += `
            <div class="card" style="border-left:3px solid var(--accent-warning)">
                <div class="card-body">⚠️ ${warn}</div>
            </div>
        `;
    }
}

// ═══════════════════════════════════════════════════════════
//  Auto-resize textarea
// ═══════════════════════════════════════════════════════════

document.getElementById('nl-input').addEventListener('input', function () {
    this.style.height = 'auto';
    this.style.height = Math.min(this.scrollHeight, 120) + 'px';
});

// Enter to send
document.getElementById('nl-input').addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleInstruct();
    }
});

// ═══════════════════════════════════════════════════════════
//  Init
// ═══════════════════════════════════════════════════════════

console.log('🚀 AI-CFD Copilot UI initialized');
