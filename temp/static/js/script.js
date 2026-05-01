document.addEventListener('DOMContentLoaded', function() {
    // --- 拓扑选择逻辑 ---
    const topologySelect = document.getElementById('topology');
    const topologyField = document.getElementById('topology-field');
    const schematicImg = document.getElementById('schematic-img');
    const schematicNote = document.getElementById('schematic-note');

    topologySelect.addEventListener('change', function() {
        const selectedTopology = this.value;
        topologyField.value = selectedTopology;

        // 更新电路原理图
        if (selectedTopology === 'boost') {
            schematicImg.src = '/static/images/boost.jpg';
            schematicImg.alt = 'Boost Converter Schematic';
            schematicNote.textContent = '这是您的 Boost 电路 LTspice 仿真图。';
        } else {
            schematicImg.src = '/static/images/buck_schematic.png';
            schematicImg.alt = 'Buck Converter Schematic';
            schematicNote.textContent = '这是您的 Buck 电路 LTspice 仿真图。';
        }

        // 拓扑切换时重置图表和智能分析
        resetChartsAndAnalysis();
    });

    // --- 理想参数计算逻辑 ---
    const paramForm = document.getElementById('param-form');
    const idealResultDiv = document.getElementById('ideal-result');

    paramForm.addEventListener('submit', function(e) {
        e.preventDefault();
        // 提交前规范化输入值，防止小数位过多或越界导致计算异常
        const vin = parseFloat(document.getElementById('Vin').value) || 12;
        const vout = parseFloat(document.getElementById('Vout').value) || 5;
        const iout = parseFloat(document.getElementById('Iout').value) || 1;
        const fs = parseFloat(document.getElementById('Fs').value) || 100;
        document.getElementById('Vin').value = formatForFormInput(Math.max(0.1, Math.min(600, vin)), 'Vin');
        document.getElementById('Vout').value = formatForFormInput(Math.max(0.1, Math.min(600, vout)), 'Vout');
        document.getElementById('Iout').value = formatForFormInput(Math.max(0.01, Math.min(1000, iout)), 'Iout');
        document.getElementById('Fs').value = formatForFormInput(Math.max(1, Math.min(2000, fs)), 'Fs');

        const formData = new FormData(this);
        fetch('/calculate', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                idealResultDiv.innerHTML = generateResultTable(data.results, '理想参数计算结果');
            } else {
                idealResultDiv.innerHTML = `<p class="error">计算失败: ${data.message}</p>`;
            }
        })
        .catch(() => {
            idealResultDiv.innerHTML = '<p class="error">网络错误，请重试。</p>';
        });
    });

    // --- ML 智能优化逻辑（Boost 接口适配：Buck 调用 /optimize，Boost 调用 /optimize_boost）【关键修改】---
    const optimizeBtn = document.getElementById('optimize-btn');
    const optimizeResultDiv = document.getElementById('optimize-result');

    optimizeBtn.addEventListener('click', function() {
        const topology = topologySelect.value;
        const apiUrl = topology === 'boost' ? '/optimize_boost' : '/optimize';

        optimizeResultDiv.innerHTML = '<p>正在优化，请稍候...</p>';
        optimizeBtn.disabled = true;

        fetch(apiUrl, { method: 'POST' })
            .then(response => response.json())
            .then(data => {
                optimizeBtn.disabled = false;
                if (data.status === 'success' && data.solutions && data.solutions.length > 0) {
                    optimizeResultDiv.innerHTML = generateOptimizationTable(data.solutions, topology);
                    // 优化成功后加载图表
                    loadOptimizationCharts(topology);
                    // 生成智能解读
                    renderIntelligentAnalysis(data.solutions);
                } else {
                    optimizeResultDiv.innerHTML = `<p class="error">${data.message || '优化失败，请重试。'}</p>`;
                }
            })
            .catch(err => {
                optimizeBtn.disabled = false;
                console.error(err);
                optimizeResultDiv.innerHTML = '<p class="error">网络错误，请重试。</p>';
            });
    });

    // --- 新增图表加载逻辑：根据拓扑加载 Pareto 前沿图和参数灵敏度分析图【关键修改】---
    function loadOptimizationCharts(topology) {
        const prefix = topology === 'boost' ? 'Boost_' : '';
        const paretoPath = `/figures/${prefix}Pareto前沿.png`;
        const sensitivityPath = `/figures/${prefix}参数灵敏度分析.png`;

        loadChartImage('pareto-chart', paretoPath, '帕累托前沿图');
        loadChartImage('sensitivity-chart', sensitivityPath, '参数灵敏度分析图');
    }

    function loadChartImage(containerId, imgPath, chartName) {
        const container = document.getElementById(containerId);
        if (!container) return;

        const img = new Image();
        img.onload = function() {
            container.innerHTML = '';
            container.classList.add('chart-clickable');
            const imgEl = document.createElement('img');
            imgEl.src = imgPath;
            imgEl.alt = chartName;
            const hint = document.createElement('p');
            hint.className = 'chart-hint';
            hint.textContent = '点击放大观察';
            container.appendChild(imgEl);
            container.appendChild(hint);
            container.onclick = function() {
                openChartViewer(imgPath, chartName);
            };
        };
        img.onerror = function() {
            container.classList.remove('chart-clickable');
            container.onclick = null;
            const topo = topologySelect.value === 'boost' ? 'boost' : 'buck';
            container.innerHTML = `<p class="chart-placeholder-text">暂未生成该拓扑的分析图表<br>请运行 main_${topo}.py 生成</p>`;
        };
        img.src = imgPath;
    }

    // --- 图表放大查看器（点击打开新窗口，支持缩放、滚轮缩放、拖动平移）---
    let chartViewerScale = 1;
    let chartViewerWheelHandler = null;

    function openChartViewer(imgPath, title) {
        const overlay = document.getElementById('chart-viewer');
        const img = document.getElementById('chart-viewer-img');
        const content = img.parentElement;
        const titleEl = document.getElementById('chart-viewer-title');
        const zoomLevelEl = document.getElementById('chart-zoom-level');

        titleEl.textContent = title;
        img.src = imgPath;
        img.style.transform = 'scale(1)';
        img.style.transformOrigin = 'center center';
        zoomLevelEl.textContent = '100%';
        overlay.classList.add('active');
        document.body.style.overflow = 'hidden';
        chartViewerScale = 1;
        content.scrollLeft = content.scrollTop = 0;

        function setScale(s) {
            chartViewerScale = Math.max(0.2, Math.min(5, s));
            img.style.transform = 'scale(' + chartViewerScale + ')';
            zoomLevelEl.textContent = Math.round(chartViewerScale * 100) + '%';
        }

        document.getElementById('chart-zoom-in').onclick = function() { setScale(chartViewerScale + 0.25); };
        document.getElementById('chart-zoom-out').onclick = function() { setScale(chartViewerScale - 0.25); };
        document.getElementById('chart-viewer-close').onclick = closeChartViewer;
        overlay.onclick = function(e) { if (e.target === overlay) closeChartViewer(); };

        if (chartViewerWheelHandler) img.removeEventListener('wheel', chartViewerWheelHandler);
        chartViewerWheelHandler = function(e) {
            e.preventDefault();
            setScale(chartViewerScale + (e.deltaY > 0 ? -0.1 : 0.1));
        };
        img.addEventListener('wheel', chartViewerWheelHandler, { passive: false });

        img.onmousedown = function(e) {
            if (chartViewerScale <= 1) return;
            e.preventDefault();
            const startX = e.pageX - content.scrollLeft;
            const startY = e.pageY - content.scrollTop;
            function onMove(ev) {
                content.scrollLeft = ev.pageX - startX;
                content.scrollTop = ev.pageY - startY;
            }
            function onUp() {
                document.removeEventListener('mousemove', onMove);
                document.removeEventListener('mouseup', onUp);
            }
            document.addEventListener('mousemove', onMove);
            document.addEventListener('mouseup', onUp);
        };
        img.ondragstart = function() { return false; };
    }

    function closeChartViewer() {
        document.getElementById('chart-viewer').classList.remove('active');
        document.body.style.overflow = '';
    }

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') closeChartViewer();
    });

    function resetChartsAndAnalysis() {
        const paretoContainer = document.getElementById('pareto-chart');
        const sensitivityContainer = document.getElementById('sensitivity-chart');
        const analysisDiv = document.getElementById('intelligent-analysis');

        if (paretoContainer) {
            paretoContainer.classList.remove('chart-clickable');
            paretoContainer.onclick = null;
            paretoContainer.innerHTML = '<p class="chart-placeholder-text">优化完成后自动加载对应分析图表</p>';
        }
        if (sensitivityContainer) {
            sensitivityContainer.classList.remove('chart-clickable');
            sensitivityContainer.onclick = null;
            sensitivityContainer.innerHTML = '<p class="chart-placeholder-text">优化完成后自动加载对应分析图表</p>';
        }
        if (analysisDiv) {
            analysisDiv.innerHTML = '<p class="info-text">优化完成后自动生成智能解读内容。</p>';
        }
    }

    // --- 生成 ML 优化结果表格（复用同一套逻辑，支持 DC/DC）---
    function generateOptimizationTable(solutions, topology) {
        const tagLabels = {
            best_efficiency: '效率最优',
            lowest_ripple: '纹波最小',
            best_balanced: '平衡方案'
        };

        // 隐藏 L、C 列（与理想计算结果设计目标不同，避免用户混淆）
        let html = '<h3>ML 优化结果</h3>';
        html += '<table><tr><th>方案</th><th>Fs (kHz)</th><th>R_load (Ω)</th><th>Vin (V)</th><th>效率 (%)</th><th>纹波 (%)</th><th>操作</th></tr>';

        solutions.forEach((sol, idx) => {
            const eff = sol.analytical_efficiency ?? sol.pred_efficiency ?? 0;
            const rip = sol.analytical_ripple_pct ?? sol.pred_ripple_pct ?? 0;
            const tag = sol.tag || '';
            const label = tagLabels[tag] || tag;
            html += `<tr data-idx="${idx}"><td>${label}</td><td>${formatValue(sol.Fsw_kHz)}</td><td>${formatValue(sol.R_load)}</td><td>${formatValue(sol.Vin)}</td><td>${formatValue(eff)}</td><td>${formatValue(rip)}</td><td><button type="button" class="calc-btn fillback-btn" data-idx="${idx}">回填参数</button></td></tr>`;
        });
        html += '</table>';

        // 绑定回填按钮
        setTimeout(() => {
            document.querySelectorAll('.fillback-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    const idx = parseInt(this.getAttribute('data-idx'), 10);
                    const sol = solutions[idx];
                    if (sol) {
                        fillBackParams(sol, topology);
                        document.querySelectorAll('#optimize-result tr').forEach(r => r.classList.remove('selected'));
                        const row = document.querySelector(`#optimize-result tr[data-idx="${idx}"]`);
                        if (row) row.classList.add('selected');
                    }
                });
            });
        }, 0);

        return html;
    }

    // --- 回填参数：将选中的最优参数填入理想参数计算表单（按表单 step 合理舍入，确保可有效计算）---
    function formatForFormInput(value, type) {
        const v = parseFloat(value);
        if (isNaN(v)) return '';
        switch (type) {
            case 'Vin': case 'Vout': return Math.max(0.1, Math.round(v * 10) / 10).toFixed(1);
            case 'Iout': return Math.max(0.01, Math.round(v * 100) / 100).toFixed(2);
            case 'Fs': return Math.max(1, Math.round(v * 10) / 10).toFixed(1);
            default: return String(v);
        }
    }

    function fillBackParams(sol, topology) {
        const Vout = topology === 'boost' ? 48 : 24;
        const R_load = Math.max(0.1, parseFloat(sol.R_load) || 10);
        const Iout = Vout / R_load;

        document.getElementById('Vin').value = formatForFormInput(sol.Vin, 'Vin');
        document.getElementById('Vout').value = formatForFormInput(Vout, 'Vout');
        document.getElementById('Iout').value = formatForFormInput(Iout, 'Iout');
        document.getElementById('Fs').value = formatForFormInput(sol.Fsw_kHz, 'Fs');

        const tip = document.createElement('p');
        tip.className = 'success-tip';
        tip.textContent = '已回填参数到理想参数计算表单，可点击“计算理想参数”验证。';
        const existingTip = optimizeResultDiv.querySelector('.success-tip');
        if (existingTip) existingTip.remove();
        optimizeResultDiv.appendChild(tip);
    }

    // --- 智能分析模块：基于 solutions 自动生成解读【关键修改】---
    function renderIntelligentAnalysis(solutions) {
        const div = document.getElementById('intelligent-analysis');
        if (!solutions || solutions.length === 0) {
            div.innerHTML = '<p class="info-text">暂无优化数据，无法生成智能解读。</p>';
            return;
        }

        const effKey = 'analytical_efficiency';
        const ripKey = 'analytical_ripple_pct';
        const predEff = 'pred_efficiency';
        const predRip = 'pred_ripple_pct';

        let bestEffSol = null, minEff = -1;
        let minRipSol = null, minRipVal = Infinity;
        let bestCombined = [];

        solutions.forEach(s => {
            const eff = s[effKey] ?? s[predEff] ?? 0;
            const rip = s[ripKey] ?? s[predRip] ?? 100;
            if (eff > minEff) { minEff = eff; bestEffSol = s; }
            if (rip < minRipVal) { minRipVal = rip; minRipSol = s; }
            if (eff >= 95 && rip <= 0.5) bestCombined.push(s);
        });

        let html = '';

        if (bestEffSol) {
            const eff = bestEffSol[effKey] ?? bestEffSol[predEff];
            html += `<div class="analysis-item"><strong>效率最优：</strong>Fs=${formatValue(bestEffSol.Fsw_kHz)}kHz，Vin=${formatValue(bestEffSol.Vin)}V。效率 ${formatValue(eff)}%，能效最优，推荐优先选择。</div>`;
        }
        if (minRipSol) {
            const rip = minRipSol[ripKey] ?? minRipSol[predRip];
            html += `<div class="analysis-item"><strong>纹波最小：</strong>Fs=${formatValue(minRipSol.Fsw_kHz)}kHz，Vin=${formatValue(minRipSol.Vin)}V。纹波 ${formatValue(rip)}%，电压稳定性最优，适合低纹波场景。</div>`;
        }
        if (bestCombined.length > 0) {
            const s = bestCombined[0];
            const eff = s[effKey] ?? s[predEff];
            const rip = s[ripKey] ?? s[predRip];
            html += `<div class="analysis-item highlight"><strong>工程应用首选：</strong>Fs=${formatValue(s.Fsw_kHz)}kHz，Vin=${formatValue(s.Vin)}V。效率≥95%且纹波≤0.5%，综合最优。</div>`;
        } else {
            html += `<div class="analysis-item"><strong>综合最优：</strong>当前优化结果中暂无满足“效率≥95%且纹波≤0.5%”的综合最优组合，建议在效率最优与纹波最小方案间根据应用场景选择。</div>`;
        }

        div.innerHTML = html;
    }

    // --- 辅助函数：生成通用结果表格 ---
    function generateResultTable(results, title) {
        let html = `<h3>${title}</h3><table><tr><th>参数</th><th>数值</th><th>单位</th></tr>`;
        for (const [key, value] of Object.entries(results)) {
            if (key === 'debug_info') continue;
            let unit = '-';
            if (key.includes('电感值')) unit = 'μH';
            else if (key.includes('电容值')) unit = 'μF';
            else if (key.includes('电流')) unit = 'A';
            else if (key.includes('效率')) unit = '%';
            else if (key.includes('电压纹波')) unit = '%';
            else if (key.includes('纹波')) unit = 'A';
            html += `<tr><td>${key}</td><td>${formatValue(value)}</td><td>${unit}</td></tr>`;
        }
        html += '</table>';
        return html;
    }

    // --- 辅助函数：格式化数值 ---
    function formatValue(value) {
        if (typeof value !== 'number') return String(value ?? '');
        if (value === 0) return '0';
        if (Math.abs(value) >= 1e-6) return value.toFixed(6);
        if (Math.abs(value) >= 1e-9) return value.toExponential(3);
        return value.toExponential(2);
    }

    // --- 新增双方案对比逻辑 ---
    const compareBtn = document.getElementById('compare-btn');
    const compareResultDiv = document.getElementById('compare-result');

    function applyQueryFillback() {
        const params = new URLSearchParams(window.location.search);
        const topology = params.get('topology');
        if (topology && topologySelect) {
            topologySelect.value = topology;
            topologyField.value = topology;
            topologySelect.dispatchEvent(new Event('change'));
        }
        ['Vin', 'Vout', 'Iout', 'Fs'].forEach(key => {
            const value = params.get(key);
            const input = document.getElementById(key);
            if (value && input) input.value = value;
        });
    }

    function buildCompareTable(buckData, boostData) {
        return `
            <h3>双方案关键指标对比</h3>
            <table>
                <tr><th>指标</th><th>Buck</th><th>Boost</th></tr>
                <tr><td>占空比</td><td>${buckData['占空比'] ?? '--'}</td><td>${boostData['占空比'] ?? '--'}</td></tr>
                <tr><td>电感值 (L)</td><td>${buckData['电感值(L)'] ?? '--'}</td><td>${boostData['电感值(L)'] ?? '--'}</td></tr>
                <tr><td>电容值 (C)</td><td>${buckData['电容值(C)'] ?? '--'}</td><td>${boostData['电容值(C)'] ?? '--'}</td></tr>
                <tr><td>效率 (η)</td><td>${buckData['效率(η)'] ?? '--'}</td><td>${boostData['效率(η)'] ?? '--'}</td></tr>
                <tr><td>电压纹波 (%)</td><td>${buckData['电压纹波(%)'] ?? '--'}</td><td>${boostData['电压纹波(%)'] ?? '--'}</td></tr>
            </table>
        `;
    }

    compareBtn?.addEventListener('click', function() {
        const payload = new FormData(paramForm);
        compareResultDiv.innerHTML = '<p>正在计算双方案对比，请稍候...</p>';
        Promise.all([
            fetch('/calculate', { method: 'POST', body: payload }).then(r => r.json()),
            fetch('/calculate_boost', { method: 'POST', body: payload }).then(r => r.json())
        ]).then(([buckData, boostData]) => {
            compareResultDiv.innerHTML = buildCompareTable(buckData, boostData);
        }).catch(() => {
            compareResultDiv.innerHTML = '<p class="error">双方案对比失败，请检查参数后重试。</p>';
        });
    });

    applyQueryFillback();
    // ...existing code...
});
