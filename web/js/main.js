/* TechMotion Studio V2 - Main Application Logic */

const API_BASE = '/api/v1';

class App {
    constructor() {
        this.currentProjectId = null;
        this.currentJobId = null;
        this.eventSource = null;
        this.currentView = 'create'; // 'create', 'progress', 'results', 'detail'
        this.init();
    }

    async init() {
        await this.checkHealth();
        await this.loadProjects();
        this.bindEvents();
        this.pollHealth();
        this.checkMusic();
        try {
            const response = await fetch(`${API_BASE}/assets/catalog`);
            if (response.ok) {
                const library = await response.json();
                const counts = library.counts || {};
                document.getElementById('asset-library-status').textContent =
                    `Project library: ${counts.broll || 0} clips, ${counts.sound_effect || 0} sound effects, ${(counts.reference || 0) + (counts.motion_reference || 0)} style references. Images appear once per video.`;
            }
        } catch (_) { /* The create form still works when the library is unavailable. */ }
    }

    async checkMusic() {
        const note = document.getElementById('music-status');
        const option = document.querySelector('#music-provider option[value="ace_step"]');
        try {
            const response = await fetch(`${API_BASE}/audio/music-status`);
            if (!response.ok) throw new Error('Music status unavailable');
            const data = await response.json();
            const ready = data.installed && data.models_present && data.verified;
            if (option) option.disabled = !ready;
            if (note) note.textContent = ready
                ? 'ACE-Step creates a new instrumental for each video. Choose uploaded music explicitly if you prefer your own track.'
                : 'ACE-Step setup and its generation test must finish first. You can upload music or turn background music off.';
        } catch (_) {
            if (option) option.disabled = true;
            if (note) note.textContent = 'ACE-Step setup has not been verified. Upload music or turn background music off.';
        }
    }

    async checkHealth() {
        try {
            const res = await fetch(`${API_BASE}/health`);
            const data = await res.json();
            this.updateStatus('backend', data.status === 'ok' ? 'online' : 'error');
            const location = document.getElementById('project-location');
            if (location && data.project_root) location.textContent = `V2 workspace: ${data.project_root}`;

            // Check system info
            const sysRes = await fetch(`${API_BASE}/system`);
            const sysData = await sysRes.json();
            console.log('System:', sysData);
        } catch (e) {
            this.updateStatus('backend', 'error');
        }

        // Check Ollama
        try {
            const res = await fetch(`${API_BASE}/models`);
            this.updateStatus('ollama', 'online');
        } catch (e) {
            this.updateStatus('ollama', 'offline');
        }

        // Check Renderer
        this.updateStatus('renderer', 'online');
    }

    updateStatus(service, status) {
        const el = document.getElementById(`${service}-status`);
        if (el) {
            el.className = `status-dot ${status}`;
        }
    }

    async loadProjects() {
        try {
            const res = await fetch(`${API_BASE}/projects`);
            const data = await res.json();
            this.renderProjects(data);
        } catch (e) {
            console.error('Failed to load projects:', e);
        }
    }

    renderProjects(projects) {
        const container = document.getElementById('project-list');
        if (!projects || projects.length === 0) {
            container.innerHTML = '<p class="empty-state">No projects yet. Create one above!</p>';
            return;
        }

        container.innerHTML = projects.map(p => `
            <div class="project-item" data-id="${p.id}">
                <div class="project-item-header">
                    <span class="project-item-name">${this.escapeHtml(p.name)}</span>
                    <span class="project-item-status status-${p.status}">${p.status}</span>
                </div>
                <div class="project-item-meta">
                    <span>${this.formatDate(p.created_at)}</span>
                    <span>${p.status}</span>
                </div>
                <div class="project-item-actions">
                    <button class="btn btn-secondary btn-sm" onclick="app.openProjectDetail('${p.id}')">Open</button>
                    <button class="btn btn-secondary btn-sm" onclick="app.deleteProject('${p.id}')">Delete</button>
                </div>
            </div>
        `).join('');
    }

    formatDate(iso) {
        const d = new Date(iso);
        return d.toLocaleDateString() + ' ' + d.toLocaleTimeString();
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    bindEvents() {
        // Project form
        document.getElementById('project-form').addEventListener('submit', (e) => this.handleCreateProject(e));

        // Voice file preview
        document.getElementById('voice-file').addEventListener('change', (e) => this.handleVoicePreview(e));

        // Cancel button
        document.getElementById('cancel-btn').addEventListener('click', () => this.cancelJob());

        // Retry button
        document.getElementById('retry-btn').addEventListener('click', () => this.retryJob());

        // Back buttons
        document.getElementById('back-to-create')?.addEventListener('click', () => this.showView('create'));
        document.getElementById('back-to-list')?.addEventListener('click', () => this.showView('create'));
        document.addEventListener('click', (event) => {
            const button = event.target.closest('[data-delete-output]');
            if (button) this.deleteSavedVideo(button);
        });
    }

    async handleCreateProject(e) {
        e.preventDefault();

        const name = document.getElementById('project-name').value.trim();
        const scriptText = document.getElementById('script-input').value.trim();
        const scriptFile = document.getElementById('script-file').files[0];
        const voiceFile = document.getElementById('voice-file').files[0];

        if (!name) {
            alert('Please enter a project name');
            return;
        }

        if (!scriptText && !scriptFile) {
            alert('Please provide a script (paste or upload)');
            return;
        }

        if (!voiceFile) {
            alert('Please select a voiceover audio file');
            return;
        }

        // Get settings
        const settings = this.getSettings();

        try {
            // Create project
            const createRes = await fetch(`${API_BASE}/projects`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, description: '' }),
            });
            const project = await createRes.json();
            this.currentProjectId = project.id;

            // Upload script
            if (scriptText) {
                await fetch(`${API_BASE}/projects/${project.id}/script`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'text/plain' },
                    body: scriptText,
                });
            } else if (scriptFile) {
                const formData = new FormData();
                formData.append('file', scriptFile);
                await fetch(`${API_BASE}/projects/${project.id}/script`, {
                    method: 'POST',
                    body: formData,
                });
            }

            // Upload voiceover
            const voiceFormData = new FormData();
            voiceFormData.append('file', voiceFile);
            await fetch(`${API_BASE}/projects/${project.id}/voiceover`, {
                method: 'POST',
                body: voiceFormData,
            });

            for (const media of document.getElementById('background-media').files) {
                const form = new FormData();
                form.append('file', media);
                const response = await fetch(`${API_BASE}/projects/${project.id}/media`, {method:'POST', body:form});
                if (!response.ok) throw new Error((await response.json()).detail || 'Background media upload failed');
            }
            // Start generation
            await this.startGeneration(project.id, settings);

        } catch (err) {
            console.error('Error creating project:', err);
            alert('Failed to create project: ' + err.message);
        }
    }

    getSettings() {
        const orientations = Array.from(document.getElementById('orientation').selectedOptions).map(o => o.value);
        return {
            orientations,
            quality: document.getElementById('quality').value,
            model: document.getElementById('model').value,
            whisper_model: document.getElementById('whisper-model').value,
            enable_research: document.getElementById('enable-research').checked,
            enable_captions: document.getElementById('enable-captions').checked,
            renderer: 'hyperframes',
            auto_media: document.getElementById('auto-media').checked,
            creative_direction: document.getElementById('creative-direction').checked,
            enable_sfx: document.getElementById('enable-sfx').checked,
            enable_music: document.getElementById('enable-music').checked,
            music_provider: document.getElementById('music-provider').value,
            music_prompt: document.getElementById('music-prompt').value,
            language: 'en',
            clean_audio: document.getElementById('enhance-voice').checked,
            noise_cancellation: document.getElementById('noise-cancellation').checked,
        };
    }

    handleVoicePreview(e) {
        const file = e.target.files[0];
        const audio = document.getElementById('voice-preview');
        if (file) {
            const url = URL.createObjectURL(file);
            audio.src = url;
            audio.style.display = 'block';
        } else {
            audio.style.display = 'none';
        }
    }

    async startGeneration(projectId, settings) {
        this.currentProjectId = projectId;

        // Show progress panel
        this.showView('progress');

        // Update UI
        document.getElementById('progress-fill').style.width = '0%';
        document.getElementById('progress-text').textContent = 'Starting generation...';
        document.getElementById('progress-details').textContent = '';
        document.getElementById('progress-stages').innerHTML = '';
        const blueprintLink = document.getElementById('production-blueprint-link');
        if (blueprintLink) { blueprintLink.style.display = 'none'; blueprintLink.removeAttribute('href'); }

        try {
            const res = await fetch(`${API_BASE}/projects/${projectId}/generate`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(settings),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || 'Generation could not start');
            this.currentJobId = data.job_id;

            // Connect to SSE stream
            this.connectSSE(data.job_id);

        } catch (err) {
            console.error('Generation failed:', err);
            this.showError('Failed to start generation: ' + err.message);
        }
    }

    connectSSE(jobId) {
        if (this.eventSource) {
            this.eventSource.close();
        }

        this.eventSource = new EventSource(`${API_BASE}/jobs/${jobId}/stream`);

        this.eventSource.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.type === 'complete') {
                    this.handleJobComplete(data.status);
                } else {
                    this.handleJobEvent(data);
                }
            } catch (e) {
                console.error('SSE parse error:', e);
            }
        };

        this.eventSource.onerror = (err) => {
            console.error('SSE error:', err);
            this.eventSource.close();
        };
    }

    handleJobEvent(event) {
        if ((event.message || '').startsWith('Blueprint ready:')) {
            const link = document.getElementById('production-blueprint-link');
            if (link) { link.href = this.outputUrl('production-blueprint.html'); link.style.display = 'inline-block'; }
        }
        let details = event.data;
        if (typeof details === 'string') {
            try { details = JSON.parse(details); } catch { details = null; }
        }
        if (typeof details?.progress === 'number') {
            document.getElementById('progress-fill').style.width = `${Math.round(details.progress * 100)}%`;
        }
        // Update progress from job events
        if (event.stage) {
            document.getElementById('progress-text').textContent = event.message || event.stage;
            document.getElementById('progress-details').textContent = event.timestamp;

            // Add stage to stages list
            const stagesContainer = document.getElementById('progress-stages');
            if (stagesContainer) {
                const stageEl = document.createElement('div');
                stageEl.className = 'stage-item';
                stageEl.innerHTML = `
                    <span class="stage-time">${new Date(event.timestamp).toLocaleTimeString()}</span>
                    <span class="stage-name">${this.escapeHtml(event.stage)}</span>
                    <span class="stage-message">${this.escapeHtml(event.message || '')}</span>
                `;
                stagesContainer.insertBefore(stageEl, stagesContainer.firstChild);
            }
        }
    }

    async handleJobComplete(status) {
        this.eventSource.close();

        if (status === 'completed') {
            document.getElementById('progress-fill').style.width = '100%';
            document.getElementById('progress-text').textContent = 'Generation complete!';
            await this.showResults();
        } else if (status === 'failed') {
            const job = await this.getJob(this.currentJobId);
            this.showError(`Generation failed: ${job?.error || 'Unknown error'}`);
        } else if (status === 'cancelled') {
            this.showError('Generation was cancelled');
        } else if (status === 'needs_review') {
            document.getElementById('progress-text').textContent = 'Needs review';
            await this.showResults();
        }
    }

    async getJob(jobId) {
        try {
            const res = await fetch(`${API_BASE}/jobs/${jobId}`);
            return await res.json();
        } catch (e) {
            return null;
        }
    }

    async cancelJob() {
        if (!this.currentJobId) return;

        try {
            await fetch(`${API_BASE}/jobs/${this.currentJobId}/cancel`, { method: 'POST' });
            document.getElementById('progress-text').textContent = 'Cancelling...';
        } catch (err) {
            console.error('Cancel failed:', err);
        }
    }

    async retryJob() {
        if (!this.currentJobId) return;

        try {
            const res = await fetch(`${API_BASE}/jobs/${this.currentJobId}/retry`, { method: 'POST' });
            const data = await res.json();
            this.currentJobId = data.job_id;
            this.connectSSE(data.job_id);

            document.getElementById('progress-fill').style.width = '0%';
            document.getElementById('progress-text').textContent = 'Retrying...';
            document.getElementById('retry-btn').style.display = 'none';
            document.getElementById('cancel-btn').style.display = 'inline-flex';
            this.showView('progress');
        } catch (err) {
            console.error('Retry failed:', err);
        }
    }

    async showResults() {
        const projectId = this.currentProjectId;
        this.showView('results');

        try {
            const res = await fetch(`${API_BASE}/projects/${encodeURIComponent(projectId)}/outputs`);
            const data = await res.json();
            if (this.currentProjectId !== projectId || this.currentView !== 'results') return;

            const container = document.getElementById('results-content');
            if (!data.files || data.files.length === 0) {
                container.innerHTML = '<p>No output files found.</p>';
                return;
            }

            container.innerHTML = data.files.map(f => `
                <div class="result-card">
                    <h4>${this.escapeHtml(f.name === 'voice_enhanced.wav' ? 'Cleaned voice' : f.name === 'audio_master.wav' ? 'Voice, music and scene effects' : f.name)}</h4>
                    ${f.name.endsWith('.mp4') ? `
                        <video controls preload="metadata" src="${this.outputUrl(f.name, projectId)}"></video>
                    ` : /\.(wav|mp3|m4a|ogg|flac)$/i.test(f.name) ? `
                        <audio controls preload="none" src="${this.outputUrl(f.name, projectId)}" style="width:100%"></audio>
                    ` : `
                        <div class="file-info">
                            <span class="name">${this.escapeHtml(f.name)}</span>
                            <span>${this.formatBytes(f.size)}</span>
                        </div>
                    `}
                    <div class="actions">
                        <a href="${this.outputUrl(f.name, projectId)}" class="btn btn-primary btn-sm" download>Download</a>
                        ${this.deleteVideoButton(f.name, projectId)}
                    </div>
                </div>
            `).join('');

        } catch (err) {
            console.error('Failed to load results:', err);
        }

        await this.loadProjects();
    }

    async openProjectDetail(projectId) {
        this.currentProjectId = projectId;
        await this.loadProjectDetail(projectId);
        if (this.currentProjectId === projectId) this.showView('detail');
    }

    async loadProjectDetail(projectId) {
        try {
            // Load project info
            const projectRes = await fetch(`${API_BASE}/projects/${projectId}`);
            const project = await projectRes.json();

            // Load jobs
            const jobsRes = await fetch(`${API_BASE}/projects/${projectId}/jobs`);
            const jobsData = await jobsRes.json();

            // Load storyboard
            let storyboard = null;
            try {
                const sbRes = await fetch(`${API_BASE}/projects/${projectId}/storyboard`);
                storyboard = await sbRes.json();
            } catch (e) {}

            // Load sources
            let sources = { sources: [] };
            try {
                const srcRes = await fetch(`${API_BASE}/projects/${projectId}/sources`);
                sources = await srcRes.json();
            } catch (e) {}

            // Load quality report
            let quality = null;
            try {
                const qRes = await fetch(`${API_BASE}/projects/${projectId}/quality`);
                quality = await qRes.json();
            } catch (e) {}

            // Load outputs
            const outputsRes = await fetch(`${API_BASE}/projects/${projectId}/outputs`);
            const outputsData = await outputsRes.json();

            // Render detail view
            if (this.currentProjectId !== projectId) return;
            this.renderProjectDetail(project, jobsData.jobs || [], storyboard, sources, quality, outputsData.files || []);
        } catch (err) {
            console.error('Failed to load project detail:', err);
            alert('Failed to load project details');
        }
    }

    renderProjectDetail(project, jobs, storyboard, sources, quality, outputs) {
        const container = document.getElementById('detail-content');
        if (!container) return;

        const latestJob = jobs[0];
        const jobStatus = latestJob?.status || 'unknown';
        const jobProgress = latestJob?.progress || 0;

        container.innerHTML = `
            <div class="detail-header">
                <h2>${this.escapeHtml(project.name)}</h2>
                <div class="detail-meta">
                    <span class="status-badge status-${project.status}">${project.status}</span>
                    <span>Created: ${this.formatDate(project.created_at)}</span>
                    ${latestJob ? `<span>Latest Job: ${jobStatus} (${Math.round(jobProgress * 100)}%)</span>` : ''}
                </div>
            </div>

            <div class="detail-tabs">
                <button class="tab-btn active" onclick="app.showDetailTab('overview')">Overview</button>
                <button class="tab-btn" onclick="app.showDetailTab('storyboard')">Storyboard</button>
                <button class="tab-btn" onclick="app.showDetailTab('quality')">Quality Report</button>
                <button class="tab-btn" onclick="app.showDetailTab('sources')">Sources</button>
                <button class="tab-btn" onclick="app.showDetailTab('outputs')">Outputs</button>
            </div>

            <div class="detail-tab-content">
                <div id="tab-overview" class="tab-panel active">
                    ${this.renderOverviewTab(project, latestJob, storyboard)}
                </div>
                <div id="tab-storyboard" class="tab-panel">
                    ${this.renderStoryboardTab(storyboard)}
                </div>
                <div id="tab-quality" class="tab-panel">
                    ${this.renderQualityTab(quality)}
                </div>
                <div id="tab-sources" class="tab-panel">
                    ${this.renderSourcesTab(sources)}
                </div>
                <div id="tab-outputs" class="tab-panel">
                    ${this.renderOutputsTab(outputs, project.id)}
                </div>
            </div>
        `;
    }

    renderOverviewTab(project, job, storyboard) {
        let html = `
            <div class="overview-grid">
                <div class="overview-card">
                    <h4>Project Info</h4>
                    <dl>
                        <dt>ID</dt><dd>${project.id}</dd>
                        <dt>Status</dt><dd><span class="status-badge status-${project.status}">${project.status}</span></dd>
                        <dt>Created</dt><dd>${this.formatDate(project.created_at)}</dd>
                        <dt>Updated</dt><dd>${this.formatDate(project.updated_at)}</dd>
                    </dl>
                </div>
        `;

        if (job) {
            html += `
                <div class="overview-card">
                    <h4>Latest Job</h4>
                    <dl>
                        <dt>ID</dt><dd>${job.id}</dd>
                        <dt>Type</dt><dd>${job.type}</dd>
                        <dt>Status</dt><dd><span class="status-badge status-${job.status}">${job.status}</span></dd>
                        <dt>Progress</dt><dd>${Math.round((job.progress || 0) * 100)}%</dd>
                        <dt>Stage</dt><dd>${job.current_stage || 'N/A'}</dd>
                        <dt>Frames</dt><dd>${job.current_frame || 0} / ${job.total_frames || 0}</dd>
                        ${job.error ? `<dt>Error</dt><dd class="error">${job.error}</dd>` : ''}
                    </dl>
                </div>
            `;
        }

        if (storyboard) {
            const shotCount = storyboard.shots?.length || 0;
            const totalFrames = storyboard.total_frames || 0;
            html += `
                <div class="overview-card">
                    <h4>Storyboard</h4>
                    <dl>
                        <dt>Shots</dt><dd>${shotCount}</dd>
                        <dt>Total Frames</dt><dd>${totalFrames} (${(totalFrames / 30).toFixed(1)}s @ 30fps)</dd>
                        <dt>Continuity Groups</dt><dd>${Object.keys(storyboard.continuity_groups || {}).length}</dd>
                    </dl>
                </div>
            `;
        }

        html += '</div>';
        return html;
    }

    renderStoryboardTab(storyboard) {
        if (!storyboard || !storyboard.shots) {
            return '<p class="empty-state">No storyboard available. Generate a video first.</p>';
        }

        return `
            <div class="storyboard-list">
                ${storyboard.shots.map((shot, i) => `
                    <div class="storyboard-shot">
                        <div class="shot-header">
                            <span class="shot-number">Shot ${i + 1}</span>
                            <span class="shot-id">${shot.shot_id}</span>
                            <span class="shot-type">${shot.shot_type}</span>
                            <span class="shot-frames">${shot.start_frame} - ${shot.end_frame} (${shot.end_frame - shot.start_frame} frames)</span>
                        </div>
                        <div class="shot-details">
                            <p><strong>Intent:</strong> ${shot.visual_intent?.primary_action || 'N/A'}</p>
                            <p><strong>Key Entities:</strong> ${(shot.visual_intent?.key_entities || []).join(', ') || 'None'}</p>
                            <p><strong>Relationship:</strong> ${shot.visual_intent?.relationship || 'N/A'}</p>
                            <p><strong>Continuity:</strong> ${shot.continuity_group || 'None'}</p>
                            <p><strong>Transition:</strong> ${shot.transition_in} → ${shot.transition_out}</p>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    renderQualityTab(quality) {
        if (!quality) {
            return '<p class="empty-state">No quality report available.</p>';
        }

        const overall = quality.overall_status || 'unknown';
        const gates = quality.gates || {};

        let html = `
            <div class="quality-overview">
                <h4>Overall Status: <span class="status-badge status-${overall}">${overall.toUpperCase()}</span></h4>
                <p>Storyboard Hash: ${quality.storyboard_hash || 'N/A'}</p>
                <p>Generated: ${quality.generated_at || 'N/A'}</p>
            </div>
        `;

        for (const [gateName, gateResult] of Object.entries(gates)) {
            const status = gateResult.status || 'unknown';
            html += `
                <div class="quality-gate">
                    <h5>${gateName.charAt(0).toUpperCase() + gateName.slice(1)} Gate: <span class="status-badge status-${status}">${status.toUpperCase()}</span></h5>
                    <ul class="checks-list">
                        ${(gateResult.checks || []).map(check => `
                            <li class="check-item ${check.status}">
                                <span class="check-status">${check.status.toUpperCase()}</span>
                                <span class="check-name">${check.name}</span>
                                <span class="check-message">${check.message}</span>
                            </li>
                        `).join('')}
                    </ul>
                </div>
            `;
        }

        if (quality.issues && quality.issues.length > 0) {
            html += `
                <div class="quality-issues">
                    <h5>Issues (${quality.issues.length})</h5>
                    <ul class="issues-list">
                        ${quality.issues.map(issue => `
                            <li class="issue-item severity-${issue.severity}">
                                <span class="issue-severity">${issue.severity.toUpperCase()}</span>
                                <span class="issue-category">${issue.category}</span>
                                <span class="issue-message">${issue.message}</span>
                                ${issue.shot_id ? `<span class="issue-shot">${issue.shot_id}</span>` : ''}
                                ${issue.suggested_fix ? `<span class="issue-fix">${issue.suggested_fix}</span>` : ''}
                            </li>
                        `).join('')}
                    </ul>
                </div>
            `;
        }

        return html;
    }

    renderSourcesTab(sources) {
        const sourceList = sources?.sources || [];
        if (sourceList.length === 0) {
            return '<p class="empty-state">No research sources.</p>';
        }

        return `
            <div class="sources-list">
                ${sourceList.map(s => `
                    <div class="source-item">
                        <div class="source-header">
                            <a href="${s.url}" target="_blank" class="source-title">${this.escapeHtml(s.title)}</a>
                            <span class="source-score">${(s.relevance_score * 100).toFixed(0)}%</span>
                        </div>
                        <div class="source-meta">
                            <span>${s.publisher || 'Unknown'}</span>
                            <span>${s.date ? new Date(s.date).toLocaleDateString() : 'Unknown date'}</span>
                        </div>
                        <p class="source-excerpt">${this.escapeHtml(s.excerpt?.substring(0, 300) || '')}...</p>
                    </div>
                `).join('')}
            </div>
        `;
    }

    renderOutputsTab(outputs, projectId = this.currentProjectId) {
        if (!outputs || outputs.length === 0) {
            return '<p class="empty-state">No output files.</p>';
        }

        return `
            <div class="outputs-grid">
                ${outputs.map(f => `
                    <div class="output-card">
                        <h4>${this.escapeHtml(f.name === 'production-blueprint.json' ? 'Scene blueprint and asset coverage' : f.name === 'voice_enhanced.wav' ? 'Cleaned voice' : f.name === 'audio_master.wav' ? 'Voice, music and scene effects' : f.name)}</h4>
                        ${f.name.endsWith('.mp4') ? `
                            <video controls preload="metadata" src="${this.outputUrl(f.name, projectId)}"></video>
                        ` : /\.(wav|mp3|m4a|ogg|flac)$/i.test(f.name) ? `
                            <audio controls preload="none" src="${this.outputUrl(f.name, projectId)}" style="width:100%"></audio>
                        ` : `
                            <div class="file-info">
                                <span class="name">${this.escapeHtml(f.name)}</span>
                                <span>${this.formatBytes(f.size)}</span>
                            </div>
                        `}
                        <div class="actions">
                            <a href="${this.outputUrl(f.name, projectId)}" class="btn btn-primary btn-sm" download>Download</a>
                            ${this.deleteVideoButton(f.name, projectId)}
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    outputUrl(filename, projectId = this.currentProjectId) {
        return `${API_BASE}/projects/${encodeURIComponent(projectId)}/outputs/${encodeURIComponent(filename)}`;
    }

    deleteVideoButton(filename, projectId = this.currentProjectId) {
        if (!/\.(mp4|webm|mov|mkv|avi|m4v)$/i.test(filename)) return '';
        // URI encoding keeps filenames safe in HTML attributes, including quotes.
        return `<button type="button" class="btn btn-danger btn-sm" data-delete-output="${encodeURIComponent(filename)}" data-project="${encodeURIComponent(projectId)}">Delete permanently</button>`;
    }

    async deleteSavedVideo(button) {
        const filename = decodeURIComponent(button.dataset.deleteOutput);
        const projectId = decodeURIComponent(button.dataset.project);
        if (!window.confirm(`Permanently delete "${filename}"?\n\nThis removes the saved video from disk and cannot be undone.`)) return;
        const card = button.closest('.result-card, .output-card');
        const video = card?.querySelector('video');
        if (video) {
            video.pause();
            video.removeAttribute('src');
            video.load();
        }
        button.disabled = true;
        button.textContent = 'Deleting...';
        try {
            const response = await fetch(`${this.outputUrl(filename, projectId)}?confirm=true`, {method: 'DELETE'});
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Could not delete the video');
            }
            const parent = card?.parentElement;
            card?.remove();
            if (parent && !parent.querySelector('.result-card, .output-card')) {
                const empty = document.createElement('p');
                empty.className = 'empty-state';
                empty.textContent = 'No saved videos or output files.';
                parent.replaceChildren(empty);
            }
        } catch (error) {
            if (video) video.src = this.outputUrl(filename, projectId);
            button.disabled = false;
            button.textContent = 'Delete permanently';
            window.alert(error.message);
        }
    }

    showDetailTab(tabName) {
        // Hide all tabs
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));

        // Show selected
        const panel = document.getElementById(`tab-${tabName}`);
        const btn = document.querySelector(`.tab-btn[onclick="app.showDetailTab('${tabName}')"]`);
        if (panel) panel.classList.add('active');
        if (btn) btn.classList.add('active');
    }

    showView(viewName) {
        this.currentView = viewName;

        // Hide all panels
        document.getElementById('create-panel').style.display = 'none';
        document.getElementById('progress-panel').style.display = 'none';
        document.getElementById('results-panel').style.display = 'none';
        document.getElementById('detail-panel').style.display = 'none';

        // Show selected
        const panel = document.getElementById(`${viewName}-panel`);
        if (panel) panel.style.display = 'block';

        // If going back to create, reset form
        if (viewName === 'create') {
            document.getElementById('project-form').reset();
            document.getElementById('voice-preview').style.display = 'none';
        }
    }

    showError(message) {
        this.showView('create');
        alert(message);
    }

    async deleteProject(projectId) {
        if (!confirm('Delete this project? This cannot be undone.')) return;

        try {
            await fetch(`${API_BASE}/projects/${projectId}?confirm=true`, { method: 'DELETE' });
            await this.loadProjects();
        } catch (err) {
            console.error('Delete failed:', err);
            alert('Failed to delete project');
        }
    }

    formatBytes(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
        return (bytes / (1024 * 1024 * 1024)).toFixed(1) + ' GB';
    }

    async pollHealth() {
        setInterval(() => { this.checkHealth(); this.checkMusic(); }, 30000);
    }
}

// Initialize app
const app = new App();

// Make app globally accessible for inline handlers
window.app = app;
