document.addEventListener('DOMContentLoaded', function () {
    const appContextElement = document.getElementById('app-context');
    const appContext = appContextElement ? JSON.parse(appContextElement.textContent || '{}') : {};

    const calcForm = document.getElementById('calcForm');
    const topologySelect = document.getElementById('topology');
    const topologyAlias = document.getElementById('topologyAlias');
    const topologyBadge = document.getElementById('topologyBadge');
    const topologyImage = document.getElementById('topologyImage');
    const powerPathText = document.getElementById('powerPathText');
    const systemStatusText = document.getElementById('systemStatusText');
    const radarText = document.getElementById('radarText');
    const metricsContainer = document.getElementById('resultMetrics');
    const optimizationResults = document.getElementById('optimizationResults');
    const paretoFigure = document.getElementById('paretoFigure');
    const sensitivityFigure = document.getElementById('sensitivityFigure');
    const paretoBriefText = document.getElementById('paretoBriefText');
    const sensitivityBriefText = document.getElementById('sensitivityBriefText');
    const modelModeText = document.getElementById('modelModeText');
    const statusProviderChip = document.getElementById('statusProviderChip');
    const statusModeChip = document.getElementById('statusModeChip');
    const statusTopologyChip = document.getElementById('statusTopologyChip');
    const summaryTopology = document.getElementById('summaryTopology');
    const summaryMode = document.getElementById('summaryMode');
    const summaryStatus = document.getElementById('summaryStatus');
    const summaryUpdatedAt = document.getElementById('summaryUpdatedAt');
    const activityTimeline = document.getElementById('activityTimeline');
    const snapshotHighlight = document.getElementById('snapshotHighlight');
    const topologyStrategyText = document.getElementById('topologyStrategyText');
    const topologyFocusText = document.getElementById('topologyFocusText');
    const topologyInnovationNote = document.getElementById('topologyInnovationNote');
    const engineeringCapsules = document.getElementById('engineeringCapsules');

    const aiModeSelect = document.getElementById('aiMode');
    const qwenModelSelect = document.getElementById('qwenModel');
    const modeSelectorCard = document.getElementById('modeSelectorCard');
    const qwenModelSelectorCard = document.getElementById('qwenModelSelectorCard');
    const modeSelectorSubtitle = document.getElementById('modeSelectorSubtitle');
    const qwenModelSubtitle = document.getElementById('qwenModelSubtitle');
    const modelTagChip = document.getElementById('modelTagChip');
    const modelSceneChip = document.getElementById('modelSceneChip');
    const modeHint = document.getElementById('modeHint');

    const btnAnalyze = document.getElementById('btnAnalyze');
    const btnOptimize = document.getElementById('btnOptimize');
    const btnSaveReport = document.getElementById('btnSaveReport');
    const btnModelPing = document.getElementById('btnQwenPing');
    const logoutBtn = document.getElementById('logoutBtn');

    const agentFab = document.getElementById('agentFab');
    const agentDrawer = document.getElementById('agentDrawer');
    const agentDrawerClose = document.getElementById('agentDrawerClose');
    const agentChat = document.getElementById('agentChat');
    const agentModelHint = document.getElementById('agentModelHint');
    const agentUserInput = document.getElementById('agentUserInput');
    const agentSendBtn = document.getElementById('agentSendBtn');

    const imageViewer = document.getElementById('imageViewer');
    const imageViewerBackdrop = document.getElementById('imageViewerBackdrop');
    const imageViewerTitle = document.getElementById('imageViewerTitle');
    const imageViewerImg = document.getElementById('imageViewerImg');
    const imageZoomIn = document.getElementById('imageZoomIn');
    const imageZoomOut = document.getElementById('imageZoomOut');
    const imageReset = document.getElementById('imageReset');
    const imageFit = document.getElementById('imageFit');
    const imageOpenNewWindow = document.getElementById('imageOpenNewWindow');
    const imageViewerClose = document.getElementById('imageViewerClose');
    const modelSwitchToast = document.getElementById('modelSwitchToast');

    const isAuthenticated = Boolean(appContext.currentUser && appContext.currentUser.id);
    const metricOrder = ['efficiency', 'ripple', 'duty_cycle', 'inductor_val', 'capacitor_val', 'thermal_estimate'];
    const displayMap = {
        efficiency: '效率 (%)',
        ripple: '纹波率 (%)',
        duty_cycle: '占空比',
        inductor_val: '电感 (uH)',
        capacitor_val: '电容 (uF)',
        thermal_estimate: '预估温升 (°C)'
    };
    const optimizationTagLabels = {
        best_efficiency: '效率最优方案',
        lowest_ripple: '纹波最优方案',
        best_balanced: '综合平衡方案'
    };

    let lossChartInstance = null;
    let currentImageSrc = '';
    let imageScale = 1;
    let imageTranslateX = 0;
    let imageTranslateY = 0;
    let agentThinkingMessage = null;
    let chatHistory = [];

    const topologyConfig = {
        buck: {
            badge: 'BUCK', alias: 'Buck 高效稳压', image: '/static/images/buck_schematic.png',
            path: '输入侧 → 降压调节 → 负载侧', focus: '输出稳定性与降压效率',
            note: '当前为 Buck 拓扑，适合中高输入电压向低压负载稳压输出场景。',
            capsules: ['Buck 降压', '稳压优先', '效率评估']
        },
        boost: {
            badge: 'BOOST', alias: 'Boost 升压驱动', image: '/static/images/boost.jpg',
            path: '输入侧 → 升压储能 → 输出侧', focus: '升压能力与器件应力',
            note: '当前为 Boost 拓扑，更适合低输入电压向较高母线或负载端升压供能场景。',
            capsules: ['Boost 升压', '变换比关注', '器件应力']
        },
        flyback: {
            badge: 'FLYBACK', alias: 'Flyback 隔离反激', image: '/static/images/buck_schematic.png', // Fallback image if not exist, will probably need actual flyback image later
            path: '输入侧 → 变压器储能 → 隔离输出', focus: '变压器设计与漏感吸收',
            note: '当前为 Flyback 反激拓扑，适合多路隔离输出及中小功率场景。',
            capsules: ['隔离反激', '漏感吸收', '变压器储能']
        },
        forward: {
            badge: 'FORWARD', alias: 'Forward 隔离正激', image: '/static/images/buck_schematic.png', // Fallback image
            path: '输入侧 → 变压器正向传输 → 隔离输出', focus: '磁复位与输出滤波',
            note: '当前为 Forward 正激拓扑，适合中等功率隔离输出，强调磁复位。',
            capsules: ['隔离正激', '磁复位技术', '输出滤波']
        }
    };

    function nowTimeString() { return new Date().toLocaleTimeString('zh-CN', { hour12: false }); }
    function formatNumber(value, digits = 2) { const num = Number(value); return Number.isFinite(num) ? num.toFixed(digits) : '--'; }

    function pushTimeline(title, description) {
        if (!activityTimeline) return;
        const item = document.createElement('div');
        item.className = 'timeline-item';
        item.innerHTML = `<span class="timeline-dot"></span><div><strong>${title}</strong><p>${description}</p></div>`;
        activityTimeline.prepend(item);
        while (activityTimeline.children.length > 5) activityTimeline.removeChild(activityTimeline.lastElementChild);
    }

    function setSnapshotHighlight(text) { if (snapshotHighlight) snapshotHighlight.textContent = text; }
    function toggleDrawer(show) { if (agentDrawer) agentDrawer.classList.toggle('open', typeof show === 'boolean' ? show : !agentDrawer.classList.contains('open')); }
    function renderEngineeringCapsules(tags) { if (engineeringCapsules) engineeringCapsules.innerHTML = (tags || []).map(tag => `<span class="capsule-tag">${tag}</span>`).join(''); }

    function updateSummary(statusText) {
        const topology = topologySelect ? topologySelect.options[topologySelect.selectedIndex].text : 'Buck';
        if (summaryTopology) summaryTopology.textContent = topology;
        if (summaryMode) summaryMode.textContent = modelModeText ? modelModeText.textContent : '--';
        if (summaryStatus) summaryStatus.textContent = statusText || systemStatusText.textContent || '--';
        if (summaryUpdatedAt) summaryUpdatedAt.textContent = nowTimeString();
    }

    function addAgentMessage(agentName, content, type = 'info', options = {}) {
        if (!agentChat) return null;
        const msgDiv = document.createElement('div');
        msgDiv.className = `agent-msg ${type}${options.isThinking ? ' is-thinking' : ''}`;
        msgDiv.innerHTML = `<div class="agent-title">${agentName}</div><div class="agent-content">${String(content || '').replace(/\n/g, '<br>')}</div>`;
        agentChat.appendChild(msgDiv);
        agentChat.scrollTop = agentChat.scrollHeight;
        if (!options.skipHistory) {
            const role = options.role || (type === 'llm' ? 'assistant' : 'system');
            const plainContent = String(content || '').replace(/<[^>]+>/g, '').trim();
            if (plainContent) {
                chatHistory.push({ role, content: plainContent });
                chatHistory = chatHistory.slice(-12);
            }
        }
        return msgDiv;
    }

    function setAgentLoadingState(loading) {
        if (!agentSendBtn) return;
        agentSendBtn.disabled = loading || !isAuthenticated;
        agentSendBtn.classList.toggle('is-loading', Boolean(loading));
        agentSendBtn.textContent = loading ? '正在思考...' : '发送问题';
    }

    function showAgentThinkingMessage() {
        clearAgentThinkingMessage();
        agentThinkingMessage = addAgentMessage('智能助手', '正在思考<span class="thinking-dots"><i></i><i></i><i></i></span>', 'llm', { isThinking: true, skipHistory: true });
        return agentThinkingMessage;
    }

    function clearAgentThinkingMessage() {
        if (agentThinkingMessage) {
            agentThinkingMessage.remove();
            agentThinkingMessage = null;
            if (agentChat) agentChat.scrollTop = agentChat.scrollHeight;
        }
    }

    function getAllowedModelsByMode(mode, status) {
        if (mode === 'qwen') return status?.available_qwen_models || ['qwen3.5-flash', 'qwen3.5-plus', 'qwen3-max'];
        if (mode === 'deepseek') return status?.available_deepseek_models || ['deepseek-v3.2', 'deepseek-r1'];
        return ['offline-simulated-engine'];
    }

    function getPreferredModelForMode(mode, status) {
        if (mode === 'qwen') return (status?.available_qwen_models || ['qwen3.5-flash'])[0];
        if (mode === 'deepseek') return (status?.available_deepseek_models || ['deepseek-v3.2'])[0];
        return 'offline-simulated-engine';
    }

    function showModelSwitchToast(text) {
        if (!modelSwitchToast) return;
        modelSwitchToast.textContent = text;
        modelSwitchToast.classList.add('show');
        window.clearTimeout(showModelSwitchToast._timer);
        showModelSwitchToast._timer = window.setTimeout(() => modelSwitchToast.classList.remove('show'), 2200);
    }

    function syncModelOptionsByMode(mode, status) {
        if (!qwenModelSelect) return;
        const allModels = status?.available_ai_models || [];
        const allowed = getAllowedModelsByMode(mode, status);
        qwenModelSelect.classList.add('model-select-transition');
        qwenModelSelect.innerHTML = allModels.filter(item => allowed.includes(item.id)).map(item => `<option value="${item.id}">${item.id}</option>`).join('');
        window.requestAnimationFrame(() => qwenModelSelect.classList.remove('model-select-transition'));
    }

    function applyQueryFillback() {
        if (!calcForm) return;
        const params = new URLSearchParams(window.location.search);
        const queryTopology = (params.get('topology') || '').toLowerCase();
        let allowedTopology = 'buck';
        if (['buck', 'boost', 'flyback', 'forward'].includes(queryTopology)) {
            allowedTopology = queryTopology;
        }
        const fieldIds = ['Vin', 'Vout', 'Iout', 'Fs'];
        let hasFilledValue = false;
        if (topologySelect && params.has('topology')) {
            topologySelect.value = allowedTopology;
            hasFilledValue = true;
        }
        fieldIds.forEach((fieldId) => {
            const value = params.get(fieldId);
            if (value !== null) {
                const input = document.getElementById(fieldId);
                if (input) {
                    input.value = value;
                    hasFilledValue = true;
                }
            }
        });
        if (hasFilledValue) {
            applyTopologyTheme(false);
            updateSummary('已从工作台回填参数');
            setSnapshotHighlight(`已回填 ${topologySelect.options[topologySelect.selectedIndex].text} 历史参数，可直接开始智能分析。`);
            pushTimeline('参数已回填', `已从工作台将历史记录回填到当前设计任务。`);
            addAgentMessage('系统内核', '已从历史记录回填参数到当前页面，你可以直接开始智能分析或继续调整。', 'info', { role: 'system' });
        }
    }

    function renderFigure(imgEl, src, fallbackText) {
        if (!imgEl) return;
        if (!src) {
            imgEl.removeAttribute('src');
            imgEl.closest('.image-frame')?.setAttribute('data-empty', fallbackText || '暂无图像');
            return;
        }
        imgEl.src = src;
        imgEl.onload = () => imgEl.closest('.image-frame')?.removeAttribute('data-empty');
        imgEl.onerror = () => {
            imgEl.removeAttribute('src');
            imgEl.closest('.image-frame')?.setAttribute('data-empty', fallbackText || '暂无图像');
        };
    }

    function renderFigurePlaceholders(topology) {
        let prefix = '';
        if (topology === 'boost') prefix = 'Boost_';
        else if (topology === 'flyback') prefix = 'flyback_'; // Just dummy prefixes in case logic follows that
        else if (topology === 'forward') prefix = 'forward_';

        // Let's rely on server API for the real figures, here we use generic fallback naming
        // So wait, actually loadFigureAssets will overwrite this anyway.
        renderFigure(paretoFigure, `/api/v2/figures/${topology}/pareto`, '暂无帕累托前沿图 (尝试重新加载)');
        renderFigure(sensitivityFigure, `/api/v2/figures/${topology}/sensitivity`, '暂无参数灵敏度分析图 (尝试重新加载)');
    }

    async function requestJson(url, payload, method = 'POST') {
        const response = await fetch(url, {
            method,
            headers: payload ? { 'Content-Type': 'application/json' } : undefined,
            body: payload ? JSON.stringify(payload) : null
        });
        const text = await response.text();
        const result = text ? JSON.parse(text) : {};
        if (!response.ok) throw new Error(result.message || '服务请求失败');
        return result;
    }

    async function loadFigureAssets() {
        const topology = topologySelect ? topologySelect.value : 'buck';
        try {
            const result = await requestJson(`/api/v2/figures/${topology}`, null, 'GET');
            const data = result.data || {};
            renderFigure(paretoFigure, data.pareto, '暂无帕累托前沿图');
            renderFigure(sensitivityFigure, data.sensitivity, '暂无参数灵敏度分析图');
            if (paretoBriefText) paretoBriefText.textContent = data.brief?.pareto || '帕累托前沿图用于展示效率与纹波等目标之间的折中边界。';
            if (sensitivityBriefText) sensitivityBriefText.textContent = data.brief?.sensitivity || '参数灵敏度分析图用于判断哪些设计变量更值得优先调整。';
        } catch (_) {
            renderFigurePlaceholders(topology);
        }
    }

    function applyTopologyTheme(pushLog = false) {
        const topology = topologySelect ? topologySelect.value : 'buck';
        const config = topologyConfig[topology];
        if (topologyBadge) topologyBadge.textContent = config.badge;
        if (topologyAlias) topologyAlias.textContent = config.alias;
        if (topologyImage) topologyImage.src = config.image;
        if (powerPathText) powerPathText.textContent = config.path;
        if (systemStatusText) systemStatusText.textContent = '等待分析';
        if (radarText) radarText.textContent = '待机';
        if (statusTopologyChip) statusTopologyChip.textContent = `当前拓扑：${config.alias}`;
        if (topologyStrategyText) topologyStrategyText.textContent = config.alias;
        if (topologyFocusText) topologyFocusText.textContent = config.focus;
        if (topologyInnovationNote) topologyInnovationNote.textContent = config.note;
        renderEngineeringCapsules(config.capsules);
        renderFigurePlaceholders(topology);
        loadFigureAssets();
        updateSummary('等待分析');
        setSnapshotHighlight(`当前为 ${config.alias} 拓扑，请调整参数后开始分析。`);
        if (pushLog) {
            pushTimeline('拓扑已切换', `系统已切换为 ${config.alias}，页面信息已同步刷新。`);
            addAgentMessage('系统内核', `当前拓扑已切换为 ${config.alias}，页面信息已同步刷新。`, 'info');
        }
    }

    function updateModelMode(status) {
        if (!status) return;
        appContext.modelStatus = status;
        syncModelOptionsByMode(status.selected_mode, status);
        if (aiModeSelect) aiModeSelect.value = status.selected_mode || 'offline';
        if (qwenModelSelect) {
            qwenModelSelect.value = status.model || 'offline-simulated-engine';
            qwenModelSelect.disabled = status.selected_mode === 'offline';
        }
        if (modelModeText) modelModeText.textContent = status.mode_label || '--';
        if (summaryMode) summaryMode.textContent = status.mode_label || '--';
        if (statusProviderChip) statusProviderChip.textContent = `${status.provider || '--'} · ${status.model || '--'}`;
        if (statusModeChip) statusModeChip.textContent = status.mode_label || '--';
        if (modeSelectorCard) {
            modeSelectorCard.classList.toggle('is-qwen', status.selected_mode === 'qwen');
            modeSelectorCard.classList.toggle('is-offline', status.selected_mode !== 'qwen');
        }
        if (qwenModelSelectorCard) qwenModelSelectorCard.classList.toggle('is-disabled', status.selected_mode === 'offline');
        if (modeSelectorSubtitle) {
            modeSelectorSubtitle.textContent = status.selected_mode === 'qwen'
                ? `在线模型已接入，当前模型 ${status.model || '--'}，请求超时 60 秒。`
                : status.selected_mode === 'deepseek'
                    ? `当前为 DeepSeek 智能模式，模型 ${status.model || '--'}，适合中文工程推理与结构化解释。`
                    : '离线模式稳定、快速，适合本地展示和无网络场景。';
        }
        if (qwenModelSubtitle) {
            qwenModelSubtitle.textContent = status.selected_mode === 'offline'
                ? '离线模式下使用本地伪装模型，适合稳定展示。'
                : `当前模型标签：${status.model_label || '默认模型'}；适用场景：${status.model_scene || '常规分析'}；统一超时 60 秒。`;
        }
        if (modelTagChip) modelTagChip.textContent = status.model_label || '默认模型';
        if (modelSceneChip) modelSceneChip.textContent = status.model_scene || '适合常规演示';
        if (agentModelHint) agentModelHint.textContent = `当前模型：${status.provider || '--'} · ${status.model || '--'} ｜ ${status.model_label || '默认模型'}`;
        if (modeHint) {
            if (status.selected_mode === 'qwen') {
                modeHint.textContent = status.online
                    ? `Qwen 智能模式已就绪，模型 ${status.model || '--'}${status.qwen_elapsed ? `，最近耗时 ${status.qwen_elapsed}s` : ''}。`
                    : `Qwen 智能模式待测试。当前模型：${status.model || '--'}。${status.qwen_error ? ` 原因：${status.qwen_error}` : ''}`;
            } else if (status.selected_mode === 'deepseek') {
                modeHint.textContent = `DeepSeek 智能模式已启用，当前模型 ${status.model || '--'}，适合 ${status.model_scene || '工程解释'}。`;
            } else {
                modeHint.textContent = '当前为离线模式。';
            }
        }
        updateSummary(summaryStatus ? summaryStatus.textContent : '系统状态已更新');
    }

    async function setModelMode(mode, model) {
        const result = await requestJson('/api/v2/model_mode', { mode, model });
        appContext.modelStatus = result.data || appContext.modelStatus || {};
        updateModelMode(result.data || {});
        pushTimeline('智能模式切换', `已切换到 ${(result.data || {}).mode_label || mode}（${(result.data || {}).model || model || 'offline-simulated-engine'}）。`);
        addAgentMessage('系统内核', `已切换智能分析模式：${(result.data || {}).mode_label || mode}，当前模型 ${(result.data || {}).model || model || '--'}。`, 'info');
        setSnapshotHighlight(`当前模式：${(result.data || {}).mode_label || '--'}；模型：${(result.data || {}).model || '--'}；适用场景：${(result.data || {}).model_scene || '--'}`);
        return result;
    }

    function displayResults(metrics) {
        if (!metricsContainer) return;
        metricsContainer.innerHTML = '';
        metricOrder.forEach((key, index) => {
            const div = document.createElement('div');
            div.className = `metric-card${index === 0 ? ' emphasis' : key === 'thermal_estimate' ? ' warning' : ''}`;
            div.innerHTML = `<div class="metric-value">${formatNumber(metrics[key])}</div><div class="metric-label">${displayMap[key] || key}</div>`;
            metricsContainer.appendChild(div);
        });
    }

    function renderLossChart(losses, efficiency) {
        const canvas = document.getElementById('lossChart');
        if (!canvas || typeof Chart === 'undefined') return;
        if (lossChartInstance && typeof lossChartInstance.destroy === 'function') {
            lossChartInstance.destroy();
            lossChartInstance = null;
        }
        lossChartInstance = new Chart(canvas.getContext('2d'), {
            type: 'doughnut',
            data: {
                labels: ['导通损耗', '开关损耗', '磁性器件损耗'],
                datasets: [{
                    data: [Number(losses.conduction || 0), Number(losses.switching || 0), Number(losses.magnetic || 0)],
                    backgroundColor: ['rgba(96, 231, 255, 0.85)', 'rgba(139, 124, 255, 0.82)', 'rgba(255, 184, 92, 0.82)']
                }]
            },
            options: { responsive: true, maintainAspectRatio: false, cutout: '66%' }
        });
    }

    function updateSystemStatus(metrics) {
        const efficiency = Number(metrics.efficiency || 0);
        const ripple = Number(metrics.ripple || 0);
        const thermal = Number(metrics.thermal_estimate || 0);
        if (efficiency >= 97 && ripple <= 0.5 && thermal <= 45) {
            systemStatusText.textContent = '高性能稳定运行';
            radarText.textContent = '优';
        } else if (efficiency >= 93 && ripple <= 1 && thermal <= 65) {
            systemStatusText.textContent = '性能良好，可继续优化';
            radarText.textContent = '良';
        } else {
            systemStatusText.textContent = '检测到潜在优化空间';
            radarText.textContent = '预警';
        }
        updateSummary(systemStatusText.textContent);
    }

    function renderOptimizationCards(solutions) {
        if (!optimizationResults) return;
        optimizationResults.innerHTML = '';
        if (!Array.isArray(solutions) || solutions.length === 0) {
            optimizationResults.innerHTML = '<div class="empty-block">当前没有可展示的 ML 优化结果，请先运行对应训练优化流程。</div>';
            return;
        }
        solutions.forEach((solution, index) => {
            const eff = solution.analytical_efficiency ?? solution.pred_efficiency;
            const ripple = solution.analytical_ripple_pct ?? solution.pred_ripple_pct;
            const solutionTitle = optimizationTagLabels[solution.tag] || solution.tag_label || solution.tag || '推荐方案';
            const card = document.createElement('div');
            card.className = `solution-card${index === 0 ? ' featured' : ''}`;
            card.innerHTML = `<div class="solution-head"><div class="solution-title">${solutionTitle}</div><div class="solution-tag">${index === 0 ? '优先推荐' : '备选方案'}</div></div><div class="solution-grid"><div class="solution-item"><span>效率</span><strong>${formatNumber(eff)}%</strong></div><div class="solution-item"><span>纹波</span><strong>${formatNumber(ripple, 3)}%</strong></div><div class="solution-item"><span>开关频率</span><strong>${formatNumber(solution.Fsw_kHz)} kHz</strong></div><div class="solution-item"><span>输入电压</span><strong>${formatNumber(solution.Vin)} V</strong></div></div>`;
            optimizationResults.appendChild(card);
        });
    }

    function applyImageTransform() {
        if (!imageViewerImg) return;
        imageViewerImg.style.transform = `translate(${imageTranslateX}px, ${imageTranslateY}px) scale(${imageScale})`;
    }

    function openImageViewer(src, title) {
        if (!imageViewer || !imageViewerImg || !src) return;
        currentImageSrc = src;
        imageViewerTitle.textContent = title || '图像预览';
        imageViewerImg.src = src;
        imageScale = 1;
        imageTranslateX = 0;
        imageTranslateY = 0;
        applyImageTransform();
        imageViewer.classList.add('active');
        document.body.style.overflow = 'hidden';
    }

    function closeImageViewer() {
        if (!imageViewer) return;
        imageViewer.classList.remove('active');
        document.body.style.overflow = '';
    }

    async function submitAgentMessage() {
        if (!agentUserInput || !agentUserInput.value.trim()) return;
        const message = agentUserInput.value.trim();
        addAgentMessage('你', message, 'info', { role: 'user' });
        agentUserInput.value = '';
        setAgentLoadingState(true);
        toggleDrawer(true);
        showAgentThinkingMessage();
        try {
            const result = await requestJson('/api/v2/chat', {
                message,
                messages: chatHistory,
                ai_mode: aiModeSelect ? aiModeSelect.value : (appContext.modelStatus?.selected_mode || 'offline'),
                ai_model: qwenModelSelect ? qwenModelSelect.value : (appContext.modelStatus?.model || 'offline-simulated-engine'),
                topology: topologySelect ? topologySelect.value : 'buck'
            });
            clearAgentThinkingMessage();
            const reply = result?.data?.reply || '系统暂未返回内容。';
            addAgentMessage('智能助手', reply, 'llm', { role: 'assistant' });
            if (result?.data?.model_status) updateModelMode(result.data.model_status);
            pushTimeline('智能助手已回复', '已基于当前设计任务与对话上下文返回新的工程解释。');
        } catch (error) {
            clearAgentThinkingMessage();
            addAgentMessage('系统内核', `通信失败：${error.message || '请稍后重试。'}`, 'error', { role: 'system' });
        } finally {
            setAgentLoadingState(false);
        }
    }

    if (btnAnalyze) {
        btnAnalyze.addEventListener('click', async function (event) {
            if (this.disabled) {
                addAgentMessage('系统内核', '请先登录后再使用智能分析功能。', 'error');
                return;
            }
            event.preventDefault();
            const payload = Object.fromEntries(new FormData(calcForm).entries());
            payload.ai_mode = aiModeSelect ? aiModeSelect.value : 'offline';
            payload.ai_model = qwenModelSelect ? qwenModelSelect.value : 'offline-simulated-engine';
            this.disabled = true;
            systemStatusText.textContent = '正在分析...';
            radarText.textContent = '分析中';
            updateSummary('正在分析...');
            addAgentMessage('系统内核', '正在启动工程分析流程，请稍候。', 'info');
            try {
                const result = await requestJson('/api/v2/analyze', payload);
                const analysis = result.data || {};
                updateModelMode(analysis.model_status || {});
                displayResults(analysis.design_metrics || {});
                renderLossChart((analysis.design_metrics || {}).loss_breakdown || {}, (analysis.design_metrics || {}).efficiency || 0);
                updateSystemStatus(analysis.design_metrics || {});
                toggleDrawer(true);
                addAgentMessage(analysis.reasoning_source === 'qwen' ? '千问智能助手' : analysis.reasoning_source === 'deepseek' ? 'DeepSeek 智能助手' : '本地智能助手', analysis.ai_reasoning || '本次任务未返回推理内容。', 'llm');
                addAgentMessage('优化建议引擎', analysis.optimization_hint || '暂无优化建议。', 'optimizer');
                pushTimeline('分析完成', `系统已完成对 ${payload.topology} 的分析，状态：${systemStatusText.textContent}。`);
                setSnapshotHighlight('当前分析已完成，建议优先查看效率、纹波和温升指标，并按需保存报告。');
            } catch (error) {
                systemStatusText.textContent = '分析失败';
                radarText.textContent = '异常';
                updateSummary('分析失败');
                toggleDrawer(true);
                addAgentMessage('系统内核', '通信失败: ' + error.message, 'error');
                pushTimeline('分析失败', error.message);
            } finally {
                this.disabled = false;
            }
        });
    }

    if (btnOptimize) {
        btnOptimize.addEventListener('click', async function (event) {
            if (this.disabled) {
                addAgentMessage('系统内核', '请先登录后再读取优化结果。', 'error');
                return;
            }
            event.preventDefault();
            const topology = topologySelect ? topologySelect.value : 'buck';
            let endpoint = '/optimize';
            if (topology === 'boost') endpoint = '/optimize_boost';
            else if (topology === 'flyback') endpoint = '/optimize_flyback';
            else if (topology === 'forward') endpoint = '/optimize_forward';
            this.disabled = true;
            optimizationResults.innerHTML = '<div class="empty-block">正在读取当前拓扑的 ML 优化结果，请稍候...</div>';
            try {
                const result = await requestJson(endpoint);
                renderOptimizationCards(result.solutions || []);
                await loadFigureAssets();
                addAgentMessage('ML 优化模块', `已载入 ${topology.toUpperCase()} 拓扑优化结果，并更新可视化分析图。`, 'optimizer');
                pushTimeline('优化结果已更新', `${topology.toUpperCase()} 拓扑优化图和推荐方案已刷新。`);
            } catch (error) {
                optimizationResults.innerHTML = `<div class="empty-block">${error.message}</div>`;
                addAgentMessage('ML 优化模块', '优化结果获取失败: ' + error.message, 'error');
            } finally {
                this.disabled = false;
            }
        });
    }

    if (btnSaveReport) {
        btnSaveReport.addEventListener('click', async function () {
            if (this.disabled) {
                addAgentMessage('系统内核', '请先登录后再保存报告。', 'error');
                return;
            }
            const payload = Object.fromEntries(new FormData(calcForm).entries());
            payload.ai_mode = aiModeSelect ? aiModeSelect.value : 'offline';
            payload.ai_model = qwenModelSelect ? qwenModelSelect.value : 'offline-simulated-engine';
            this.disabled = true;
            try {
                const result = await requestJson('/api/v2/report/save_current', payload);
                const report = result.data?.report || {};
                addAgentMessage('报告中心', `《${report.title || '设计报告'}》已保存成功，可前往用户工作台查看。`, 'optimizer');
                pushTimeline('报告已保存', `《${report.title || '设计报告'}》已进入报告中心。`);
            } catch (error) {
                addAgentMessage('报告中心', '保存报告失败：' + error.message, 'error');
            } finally {
                this.disabled = false;
            }
        });
    }

    function syncModeAndPreferredModel(mode, status) {
        const nextStatus = status || appContext.modelStatus || {};
        syncModelOptionsByMode(mode, nextStatus);
        if (!qwenModelSelect) return getPreferredModelForMode(mode, nextStatus);
        const preferred = getPreferredModelForMode(mode, nextStatus);
        qwenModelSelect.value = preferred;
        showModelSwitchToast(`已切换到 ${mode === 'qwen' ? 'Qwen' : mode === 'deepseek' ? 'DeepSeek' : '离线'} 默认模型：${preferred}`);
        return preferred;
    }

    if (aiModeSelect) {
        aiModeSelect.addEventListener('change', async function () {
            try {
                const currentStatus = appContext.modelStatus || {};
                const targetModel = this.value === 'offline' ? 'offline-simulated-engine' : syncModeAndPreferredModel(this.value, currentStatus);
                await setModelMode(this.value, targetModel);
            } catch (error) {
                addAgentMessage('系统内核', '模式切换失败: ' + error.message, 'error');
            }
        });
    }

    if (qwenModelSelect) {
        qwenModelSelect.addEventListener('change', async function () {
            const mode = aiModeSelect ? aiModeSelect.value : 'offline';
            if (mode === 'offline') return;
            try {
                await setModelMode(mode, this.value);
                showModelSwitchToast(`已切换到模型：${this.value}`);
            } catch (error) {
                addAgentMessage('系统内核', '模型切换失败: ' + error.message, 'error');
            }
        });
    }

    if (btnModelPing) {
        btnModelPing.addEventListener('click', async function () {
            if (this.disabled) {
                addAgentMessage('系统内核', '请先登录后再测试模型。', 'error');
                return;
            }
            const currentMode = aiModeSelect ? aiModeSelect.value : 'offline';
            const currentModel = qwenModelSelect ? qwenModelSelect.value : 'offline-simulated-engine';
            this.disabled = true;
            addAgentMessage('系统内核', `正在测试当前模型 ${currentModel} 的连通性，请稍候。`, 'info');
            try {
                const result = await requestJson('/api/v2/model_ping', { prompt: `请简洁回复：当前模型 ${currentModel} 联通正常`, ai_mode: currentMode, ai_model: currentModel });
                const data = result.data || {};
                updateModelMode({ ...(appContext.modelStatus || {}), selected_mode: currentMode, provider: currentMode === 'qwen' ? '阿里千问' : currentMode === 'deepseek' ? 'DeepSeek 智能体' : '本地离线模型', model: data.model || currentModel, online: currentMode !== 'offline', qwen_elapsed: data.elapsed_seconds, qwen_error: '' });
                toggleDrawer(true);
                addAgentMessage('模型联通性测试', `${data.content || '当前模型已成功响应'}${data.elapsed_seconds ? `\n耗时：${data.elapsed_seconds}s` : ''}`, 'llm');
                pushTimeline('联通性测试成功', `${currentModel} 已成功响应${data.elapsed_seconds ? `，耗时 ${data.elapsed_seconds}s` : ''}。`);
            } catch (error) {
                addAgentMessage('模型联通性测试', '测试失败：' + error.message, 'error');
                pushTimeline('联通性测试失败', error.message);
            } finally {
                this.disabled = false;
            }
        });
    }

    if (agentSendBtn) agentSendBtn.addEventListener('click', submitAgentMessage);
    if (agentUserInput) {
        agentUserInput.addEventListener('keydown', function (event) {
            if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                submitAgentMessage();
            }
        });
    }

    if (agentFab) agentFab.addEventListener('click', () => toggleDrawer(true));
    if (agentDrawerClose) agentDrawerClose.addEventListener('click', () => toggleDrawer(false));
    if (logoutBtn) {
        logoutBtn.addEventListener('click', async function () {
            try {
                await requestJson('/logout');
                window.location.href = '/';
            } catch (error) {
                addAgentMessage('系统内核', '退出登录失败：' + error.message, 'error');
            }
        });
    }

    if (topologySelect) topologySelect.addEventListener('change', () => applyTopologyTheme(true));

    document.querySelectorAll('[data-image-target]').forEach(button => button.addEventListener('click', function () {
        const target = document.getElementById(this.getAttribute('data-image-target'));
        if (target && target.getAttribute('src')) openImageViewer(target.getAttribute('src'), this.getAttribute('data-image-title') || target.alt || '图像预览');
    }));
    document.querySelectorAll('[data-image-open-window]').forEach(button => button.addEventListener('click', function () {
        const target = document.getElementById(this.getAttribute('data-image-open-window'));
        if (target && target.getAttribute('src')) window.open(target.getAttribute('src'), '_blank');
    }));
    document.querySelectorAll('.zoomable-image').forEach(img => img.addEventListener('click', function () {
        if (this.getAttribute('src')) openImageViewer(this.getAttribute('src'), this.alt || '图像预览');
    }));

    if (imageZoomIn) imageZoomIn.addEventListener('click', () => { imageScale = Math.min(imageScale + 0.2, 5); applyImageTransform(); });
    if (imageZoomOut) imageZoomOut.addEventListener('click', () => { imageScale = Math.max(imageScale - 0.2, 0.2); applyImageTransform(); });
    if (imageReset) imageReset.addEventListener('click', () => { imageScale = 1; imageTranslateX = 0; imageTranslateY = 0; applyImageTransform(); });
    if (imageFit) imageFit.addEventListener('click', () => { imageScale = 0.9; imageTranslateX = 0; imageTranslateY = 0; applyImageTransform(); });
    if (imageOpenNewWindow) imageOpenNewWindow.addEventListener('click', () => { if (currentImageSrc) window.open(currentImageSrc, '_blank'); });
    if (imageViewerClose) imageViewerClose.addEventListener('click', closeImageViewer);
    if (imageViewerBackdrop) imageViewerBackdrop.addEventListener('click', closeImageViewer);
    window.addEventListener('keydown', event => { if (event.key === 'Escape') { closeImageViewer(); toggleDrawer(false); } });

    if (qwenModelSelect && qwenModelSelect.dataset.selectedModel) qwenModelSelect.value = qwenModelSelect.dataset.selectedModel;
    applyTopologyTheme(false);
    updateModelMode(appContext.modelStatus || {});
    applyQueryFillback();
    updateSummary('等待分析');
    if (!isAuthenticated) {
        setSnapshotHighlight('登录后可启动分析并生成你的当前任务快照。');
        pushTimeline('功能锁定', '当前未登录，核心分析、优化、报告保存与在线模型测试已锁定。');
    } else {
        setSnapshotHighlight('当前已登录，可立即启动分析、保存报告，并通过智能助手获取中文工程解释。');
        pushTimeline('欢迎回来', `当前用户 ${appContext.currentUser.username || ''} 已登录，系统已解锁完整功能。`);
    }
});
