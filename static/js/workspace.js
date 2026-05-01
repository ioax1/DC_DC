document.addEventListener('DOMContentLoaded', function () {
    const contextElement = document.getElementById('workspace-context');
    const context = contextElement ? JSON.parse(contextElement.textContent || '{}') : (window.WORKSPACE_CONTEXT || {});
    const historyList = document.getElementById('historyList');
    const reportList = document.getElementById('reportList');
    const recommendationList = document.getElementById('recommendationList');
    const refreshHistoryBtn = document.getElementById('refreshHistoryBtn');
    const refreshReportsBtn = document.getElementById('refreshReportsBtn');
    const generateRecommendationsBtn = document.getElementById('generateRecommendationsBtn');
    const recommendationForm = document.getElementById('recommendationForm');

    async function requestJson(url, method = 'GET', payload = null) {
        const response = await fetch(url, {
            method,
            headers: payload ? { 'Content-Type': 'application/json' } : undefined,
            body: payload ? JSON.stringify(payload) : null
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.message || '请求失败');
        return data;
    }

    function renderItems(container, items, formatter, emptyText) {
        if (!container) return;
        if (!Array.isArray(items) || items.length === 0) {
            container.innerHTML = `<div class="workspace-item muted">${emptyText}</div>`;
            return;
        }
        container.innerHTML = items.map(formatter).join('');
    }

    function downloadTextFile(filename, content, mimeType) {
        const blob = new Blob([content || ''], { type: mimeType || 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(url);
    }

    async function loadHistory() {
        if (!context.authenticated || !historyList) return;
        historyList.innerHTML = '<div class="workspace-item muted">正在加载历史记录...</div>';
        try {
            const result = await requestJson('/api/user/history');
            renderItems(historyList, result.data, item => `
                <article class="workspace-item history-fillback-item" data-topology="${item.topology || 'buck'}" data-vin="${item.vin || ''}" data-vout="${item.vout || ''}" data-iout="${item.iout || ''}" data-fs="${item.fs || ''}">
                    <div class="workspace-item-title">${String(item.topology || '').toUpperCase()} · ${Number(item.efficiency || 0).toFixed(2)}%</div>
                    <div class="workspace-item-meta">Vin ${item.vin} V → Vout ${item.vout} V ｜ Iout ${item.iout} A ｜ Fs ${item.fs} kHz</div>
                    <div class="workspace-item-desc">${item.summary || '暂无摘要'}</div>
                    <div class="workspace-item-actions"><button class="mini-action history-fillback-btn" type="button">回填到功能页</button></div>
                </article>
            `, '还没有分析历史。');
            bindHistoryFillback();
        } catch (error) {
            historyList.innerHTML = `<div class="workspace-item muted">${error.message}</div>`;
        }
    }

    function bindHistoryFillback() {
        document.querySelectorAll('.history-fillback-item').forEach(item => {
            item.addEventListener('click', function(event) {
                if (event.target.closest('.history-fillback-btn') || event.target === this) {
                    const query = new URLSearchParams({
                        topology: this.dataset.topology || 'buck',
                        Vin: this.dataset.vin || '',
                        Vout: this.dataset.vout || '',
                        Iout: this.dataset.iout || '',
                        Fs: this.dataset.fs || '',
                    });
                    window.location.href = `/dashboard?${query.toString()}`;
                }
            });
        });
    }

    async function loadReports() {
        if (!context.authenticated || !reportList) return;
        reportList.innerHTML = '<div class="workspace-item muted">正在加载报告...</div>';
        try {
            const result = await requestJson('/api/user/reports');
            renderItems(reportList, result.data, item => `
                <article class="workspace-item report-item">
                    <div class="workspace-item-title">${item.title || '未命名报告'}</div>
                    <div class="workspace-item-meta">生成时间：${item.created_at || '--'} ｜ 格式：${item.report_format || 'markdown'}</div>
                    <div class="workspace-item-desc prewrap">${item.report_body || ''}</div>
                    <div class="workspace-item-actions">
                        <button class="mini-action report-download-btn" type="button" data-filename="${(item.title || '设计报告').replace(/\s+/g, '_')}" data-format="${item.report_format || 'markdown'}">下载当前格式</button>
                    </div>
                </article>
            `, '还没有保存报告。你可以先回到首页完成一次分析并点击“保存当前报告”。');
            document.querySelectorAll('.report-download-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    const card = this.closest('.report-item');
                    const content = card?.querySelector('.workspace-item-desc')?.textContent || '';
                    const format = this.dataset.format || 'markdown';
                    const ext = format === 'html' ? 'html' : 'md';
                    const mime = format === 'html' ? 'text/html;charset=utf-8' : 'text/markdown;charset=utf-8';
                    downloadTextFile(`${this.dataset.filename}.${ext}`, content, mime);
                });
            });
        } catch (error) {
            reportList.innerHTML = `<div class="workspace-item muted">${error.message}</div>`;
        }
    }

    async function loadRecommendations() {
        if (!context.authenticated) {
            recommendationList.innerHTML = '<div class="workspace-item muted">请先登录后再使用智能参数推荐。</div>';
            return;
        }
        if (!recommendationForm || !recommendationList) return;
        recommendationList.innerHTML = '<div class="workspace-item muted">正���生成推荐...</div>';
        try {
            const payload = Object.fromEntries(new FormData(recommendationForm).entries());
            payload.ai_mode = 'offline';
            const result = await requestJson('/api/v2/recommendations', 'POST', payload);
            renderItems(recommendationList, result.data, item => `
                <article class="workspace-item">
                    <div class="workspace-item-title">${item.title || '推荐'}</div>
                    <div class="workspace-item-desc">${item.detail || ''}</div>
                </article>
            `, '暂无推荐。');
        } catch (error) {
            recommendationList.innerHTML = `<div class="workspace-item muted">${error.message || '推荐生成失败'}</div>`;
        }
    }

    if (refreshHistoryBtn) refreshHistoryBtn.addEventListener('click', loadHistory);
    if (refreshReportsBtn) refreshReportsBtn.addEventListener('click', loadReports);
    if (generateRecommendationsBtn) {
        generateRecommendationsBtn.addEventListener('click', async function () {
            this.disabled = true;
            recommendationList.innerHTML = '<div class="empty-block">正在生成智能推荐，请稍候...</div>';
            try {
                const formData = new FormData(recommendationForm);
                const payload = Object.fromEntries(formData.entries());
                if (!['buck', 'boost', 'flyback', 'forward'].includes(payload.topology)) payload.topology = 'buck';
                const result = await requestJson('/api/v2/recommendations', 'POST', payload);
                const list = result.data || [];
                if (list.length === 0) {
                    recommendationList.innerHTML = '<div class="empty-block">暂无针对此工况的特别建议。</div>';
                } else {
                    recommendationList.innerHTML = list.map(item => `
                        <article class="workspace-item">
                            <div class="workspace-item-title">${item.title || '推荐'}</div>
                            <div class="workspace-item-desc">${item.detail || ''}</div>
                        </article>
                    `).join('');
                }
            } catch (error) {
                recommendationList.innerHTML = `<div class="workspace-item muted">${error.message || '推荐生成失败'}</div>`;
            } finally {
                this.disabled = false;
            }
        });
    }

    if (context.authenticated) {
        loadHistory();
        loadReports();
    }
});
