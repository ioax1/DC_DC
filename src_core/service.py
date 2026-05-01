import os
import json
from typing import Any, Dict, List
from src_core.circuit import PowerEngine
from src_core.deepseek_engine import deepseek_core
from src_core.qwen_engine import qwen_engine
from src_core.offline_chat_knowledge import build_offline_chat_reply

class PowerService:
    @staticmethod
    def get_optimization_results(top_path: str) -> List[Dict[str, Any]]:
        solutions = []
        if not os.path.exists(top_path):
            return solutions
        try:
            with open(top_path, 'r', encoding='utf-8') as f:
                top = json.load(f)
            for tag in ['best_efficiency', 'lowest_ripple', 'best_balanced']:
                if tag in top:
                    item = dict(top[tag])
                    item['tag'] = tag
                    solutions.append(item)
        except Exception:
            pass
        return solutions

    @staticmethod
    def get_figure_catalog(figures_folder: str) -> Dict[str, List[str]]:
        catalog = {'buck': [], 'boost': [], 'flyback': [], 'forward': []}
        if not os.path.isdir(figures_folder):
            return catalog
        for name in os.listdir(figures_folder):
            if name.startswith('Boost_'):
                catalog['boost'].append(name)
            elif 'flyback' in name.lower():
                catalog['flyback'].append(name)
            elif 'forward' in name.lower():
                catalog['forward'].append(name)
            else:
                catalog['buck'].append(name)
        catalog['buck'].sort()
        catalog['boost'].sort()
        catalog['flyback'].sort()
        catalog['forward'].sort()
        return catalog

    @staticmethod
    def get_topology_visual_assets(topology: str, figures_folder: str) -> Dict[str, Any]:
        topology = (topology or 'buck').lower()
        if topology == 'boost':
            assets = {
                'pareto': '/figures/Boost_Pareto前沿.png',
                'sensitivity': '/figures/Boost_参数灵敏度分析.png',
                'available': []
            }
            search_items = ['Boost_Pareto前沿.png', 'Boost_参数灵敏度分析.png']
        elif topology == 'flyback':
            assets = {
                'pareto': '/figures/Pareto前沿_flyback.png',
                'sensitivity': '/figures/参数灵敏度_flyback.png',
                'available': []
            }
            search_items = ['Pareto前沿_flyback.png', '参数灵敏度_flyback.png']
        elif topology == 'forward':
            assets = {
                'pareto': '/figures/Pareto前沿_forward.png',
                'sensitivity': '/figures/参数灵敏度_forward.png',
                'available': []
            }
            search_items = ['Pareto前沿_forward.png', '参数灵敏度_forward.png']
        else:
            assets = {
                'pareto': '/figures/Pareto前沿.png',
                'sensitivity': '/figures/参数灵敏度分析.png',
                'available': []
            }
            search_items = ['Pareto前沿.png', '参数灵敏度分析.png']

        for item in search_items:
            if os.path.exists(os.path.join(figures_folder, item)):
                assets['available'].append(item)
        return assets

    @staticmethod
    def get_available_ai_models() -> List[Dict[str, str]]:
        return [
            {'id': 'offline-simulated-engine', 'provider': 'offline', 'label': '离线', 'scene': '适合本地演示、无网络联调与稳定展示。'},
            {'id': 'qwen3.5-flash', 'provider': 'qwen', 'label': '快速响应', 'scene': '适合快速联调、低等待成本的在线中文分析。'},
            {'id': 'qwen3.5-plus', 'provider': 'qwen', 'label': '平衡增强', 'scene': '适合大多数工程分析场景，速度与质量较平衡。'},
            {'id': 'qwen3-max', 'provider': 'qwen', 'label': '高阶推理', 'scene': '适合复杂设计解释、深度分析与更强推理任务。'},
            {'id': 'deepseek-v3.2', 'provider': 'deepseek', 'label': '通用分析', 'scene': '适合中文工程总结、设计结论归纳与多角度说明。'},
            {'id': 'deepseek-r1', 'provider': 'deepseek', 'label': '推理强化', 'scene': '适合风险诊断、链式解释与结构化工程推理。'},
        ]

    @staticmethod
    def get_model_meta(model_id: str) -> Dict[str, str]:
        for item in PowerService.get_available_ai_models():
            if item['id'] == model_id:
                return item
        return {'id': model_id or 'offline-simulated-engine', 'provider': 'offline', 'label': '默认模型', 'scene': '适合常规本地演示。'}

    @staticmethod
    def get_available_qwen_models() -> List[str]:
        return ['qwen3.5-flash', 'qwen3.5-plus', 'qwen3-max']

    @staticmethod
    def get_available_deepseek_models() -> List[str]:
        return ['deepseek-v3.2', 'deepseek-r1']

    @staticmethod
    def get_model_status(config: Dict[str, Any] = None, requested_mode: str = None, last_source: str = None, qwen_elapsed: float = None, qwen_error: str = '') -> Dict[str, Any]:
        config = config or {}
        selected_mode = (requested_mode or config.get('AI_MODE') or 'offline').lower()
        model_id = config.get('AI_MODEL') or config.get('QWEN_MODEL') or 'offline-simulated-engine'
        model_meta = PowerService.get_model_meta(model_id if selected_mode != 'offline' else 'offline-simulated-engine')
        effective_key = config.get('QWEN_API_KEY') or os.environ.get('QWEN_API_KEY') or ''
        has_key = bool(effective_key)
        using_online = selected_mode == 'qwen' and has_key and last_source == 'qwen'
        return {
            'provider': '阿里千问' if selected_mode == 'qwen' else ('DeepSeek ' if selected_mode == 'deepseek' else '本地离线模型'),
            'model': model_meta['id'],
            'model_label': model_meta['label'],
            'model_scene': model_meta['scene'],
            'online': using_online,
            'mode_label': 'Qwen 智能模式' if selected_mode == 'qwen' else ('DeepSeek 智能模式' if selected_mode == 'deepseek' else '离线模式'),
            'selected_mode': selected_mode,
            'available_modes': ['offline', 'deepseek', 'qwen'],
            'available_qwen_models': PowerService.get_available_qwen_models(),
            'available_deepseek_models': PowerService.get_available_deepseek_models(),
            'available_ai_models': PowerService.get_available_ai_models(),
            'qwen_configured': has_key,
            'qwen_elapsed': qwen_elapsed,
            'qwen_error': qwen_error,
        }

    @staticmethod
    def analyze_circuit(params: Dict[str, Any], config: Dict[str, Any] = None) -> Dict[str, Any]:
        topology = params.get('topology', 'buck').lower()
        requested_mode = str(params.get('ai_mode', (config or {}).get('AI_MODE', 'offline'))).lower()
        requested_model = str(params.get('ai_model', (config or {}).get('AI_MODEL') or (config or {}).get('QWEN_MODEL', 'offline-simulated-engine')))
        try:
            results = PowerEngine.simulate(topology, params)
            reasoning_source = 'fallback'
            qwen_elapsed = None
            qwen_error = ''
            runtime_config = dict(config or {})
            runtime_config['AI_MODEL'] = requested_model
            runtime_config['QWEN_MODEL'] = requested_model if requested_mode == 'qwen' else runtime_config.get('QWEN_MODEL', requested_model)
            runtime_config['DEEPSEEK_MODEL'] = requested_model if requested_mode == 'deepseek' else runtime_config.get('DEEPSEEK_MODEL', requested_model)
            if requested_mode == 'qwen':
                try:
                    qwen_result = qwen_engine.generate_reasoning_trace(topology, params, results, runtime_config)
                    trace_log = qwen_result['content']
                    qwen_elapsed = qwen_result.get('elapsed_seconds')
                    reasoning_source = 'qwen'
                except Exception as exc:
                    qwen_error = str(exc)
                    trace_log = deepseek_core.generate_reasoning_trace(topology, params, results, model_name='deepseek-r1') + f'\n\n[系统提示] Qwen 调用失败，已自动切换为离线模式：{exc}'
            elif requested_mode == 'deepseek':
                try:
                    deepseek_result = deepseek_core.generate_remote_reply(
                        prompt=qwen_engine.build_reasoning_prompt(topology, params, results),
                        config=runtime_config,
                        model_name=requested_model,
                    )
                    trace_log = deepseek_result['content']
                    qwen_elapsed = deepseek_result.get('elapsed_seconds')
                    reasoning_source = 'deepseek'
                except Exception:
                    trace_log = deepseek_core.generate_reasoning_trace(topology, params, results, model_name=requested_model)
                    reasoning_source = 'deepseek'
            else:
                trace_log = deepseek_core.generate_reasoning_trace(topology, params, results, model_name='deepseek-v3.2')
            suggestion = deepseek_core.suggest_improvements(results['efficiency'])
            return {
                'design_metrics': results,
                'ai_reasoning': trace_log,
                'optimization_hint': suggestion,
                'reasoning_source': reasoning_source,
                'model_status': PowerService.get_model_status(runtime_config, requested_mode=requested_mode, last_source=reasoning_source, qwen_elapsed=qwen_elapsed, qwen_error=qwen_error),
            }
        except Exception as e:
            return {'error': str(e)}

    @staticmethod
    def build_report(payload: Dict[str, Any], analysis: Dict[str, Any], report_format: str = 'markdown') -> Dict[str, Any]:
        metrics = (analysis or {}).get('design_metrics', {})
        model_status = (analysis or {}).get('model_status', {})
        topology = str((payload or {}).get('topology', 'buck')).upper()
        markdown_lines = [
            f'# {topology} 变换器设计报告',
            f'- 输入条件：Vin={payload.get("Vin")} V, Vout={payload.get("Vout")} V, Iout={payload.get("Iout")} A, Fs={payload.get("Fs")} kHz',
            f'- 当前智能模式：{model_status.get("mode_label", "--")}',
            f'- 当前模型：{model_status.get("provider", "--")} · {model_status.get("model", "--")}（{model_status.get("model_label", "默认模型")}）',
            f'- 模型适用场景：{model_status.get("model_scene", "--")}',
            f'- 效率：{metrics.get("efficiency", 0):.2f} %',
            f'- 纹波：{metrics.get("ripple", 0):.4f} %',
            f'- 占空比：{metrics.get("duty_cycle", 0):.4f}',
            f'- 推荐电感：{metrics.get("inductor_val", 0):.2f} uH',
            f'- 推荐电容：{metrics.get("capacitor_val", 0):.2f} uF',
            '- 智能建议：' + str((analysis or {}).get('optimization_hint', '暂无建议')),
        ]
        markdown_body = '\n'.join(markdown_lines)
        html_body = (
            f'<h1>{topology} 变换器设计报告</h1>'
            f'<ul>'
            f'<li>输入条件：Vin={payload.get("Vin")} V, Vout={payload.get("Vout")} V, Iout={payload.get("Iout")} A, Fs={payload.get("Fs")} kHz</li>'
            f'<li>当前智能模式：{model_status.get("mode_label", "--")}</li>'
            f'<li>当前模型：{model_status.get("provider", "--")} · {model_status.get("model", "--")}（{model_status.get("model_label", "默认模型")}）</li>'
            f'<li>模型适用场景：{model_status.get("model_scene", "--")}</li>'
            f'<li>效率：{metrics.get("efficiency", 0):.2f} %</li>'
            f'<li>纹波：{metrics.get("ripple", 0):.4f} %</li>'
            f'<li>占空比：{metrics.get("duty_cycle", 0):.4f}</li>'
            f'<li>推荐电感：{metrics.get("inductor_val", 0):.2f} uH</li>'
            f'<li>推荐电容：{metrics.get("capacitor_val", 0):.2f} uF</li>'
            f'<li>智能建议：{str((analysis or {}).get("optimization_hint", "暂无建议"))}</li>'
            f'</ul>'
        )
        body = html_body if report_format == 'html' else markdown_body
        return {
            'title': f'{topology} 设计报告',
            'body': body,
            'format': report_format,
            'markdown_body': markdown_body,
            'html_body': html_body,
        }

    @staticmethod
    def generate_parameter_recommendations(payload: Dict[str, Any], analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        metrics = (analysis or {}).get('design_metrics', {})
        clean_payload = {
            'Vin': float((payload or {}).get('Vin', 0) or 0),
            'Vout': float((payload or {}).get('Vout', 0) or 0),
            'Iout': float((payload or {}).get('Iout', 0) or 0),
            'Fs': float((payload or {}).get('Fs', 0) or 0),
        }
        recs = []
        efficiency = float(metrics.get('efficiency', 0) or 0)
        ripple = float(metrics.get('ripple', 0) or 0)
        if clean_payload['Fs'] < 50:
            recs.append({'title': '频率建议', 'detail': '当前开关频率偏低，可适当提高 Fs 以减小纹波并优化动态表现。'})
        if efficiency < 95:
            recs.append({'title': '效率提升建议', 'detail': '建议优先检查 MOSFET 导通损耗与开关损耗，可尝试提升器件等级或重新优化开关频率。'})
        if ripple > 1:
            recs.append({'title': '纹波抑制建议', 'detail': '建议提高输出电容容量或选择更低 ESR 电容，并复核电感电流纹波。'})
        if clean_payload['Vout'] - clean_payload['Vin'] > 100:
            recs.append({'title': '变换比提醒', 'detail': '当前变换比跨度较大，建议关注占空比极限和器件应力。'})
        if not recs:
            recs.append({'title': '参数状态良好', 'detail': '当前参数组合已经较平衡，可继续结合 ML 最优解做微调。'})
        return recs

    @staticmethod
    def build_analysis_snapshot(payload: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
        metrics = (analysis or {}).get('design_metrics', {})
        return {
            'topology': str((payload or {}).get('topology', 'buck')).upper(),
            'efficiency': metrics.get('efficiency', 0),
            'ripple': metrics.get('ripple', 0),
            'status_text': '已完成分析',
            'highlight': '推荐关注效率、纹波与温升三项核心指标。'
        }

    @staticmethod
    def get_default_model_for_mode(mode: str) -> str:
        if mode == 'qwen':
            return 'qwen3.5-flash'
        if mode == 'deepseek':
            return 'deepseek-v3.2'
        return 'offline-simulated-engine'

    @staticmethod
    def get_topology_visual_brief(topology: str) -> Dict[str, str]:
        topology = (topology or 'buck').lower()
        if topology == 'boost':
            return {
                'pareto': '帕累托前沿图展示了升压场景下效率与纹波的折中边界，越靠近前沿边界通常代表综合性能越优。',
                'sensitivity': '参数灵敏度分析图揭示了升压设计中开关频率、电感和输出电容对效率与纹波的影响程度，可用于优先调参。'
            }
        elif topology == 'flyback':
            return {
                'pareto': '帕累托前沿图展示了反激变换器效率与纹波的折中，关注输出电容ESR与漏感影响。',
                'sensitivity': '参数灵敏度分析图揭示了反激设计中变压器参数和频率对性能的关键作用。'
            }
        elif topology == 'forward':
            return {
                'pareto': '帕累托前沿图展示了正激变换器效率与纹波的折中，强调磁复位与占空比限制的平衡。',
                'sensitivity': '参数灵敏度分析图揭示了正激设计中变压器匝比和滤波平滑参数对性能的影响。'
            }
        return {
            'pareto': '帕累托前沿图展示了降压场景下效率与纹波之间的折中关系，边界附近的点通常是更值得优先考察的方案。',
            'sensitivity': '参数灵敏度分析图用于判断降压设计中各参数对性能指标的影响强弱，便于快速锁定高价值调参方向。'
        }

    @staticmethod
    def _normalize_chat_messages(payload: Dict[str, Any]) -> List[Dict[str, str]]:
        raw_messages = (payload or {}).get('messages') or []
        normalized: List[Dict[str, str]] = []
        if isinstance(raw_messages, list):
            for item in raw_messages[-10:]:
                if not isinstance(item, dict):
                    continue
                role = str(item.get('role', 'user')).strip().lower()
                content = str(item.get('content', '')).strip()
                if not content:
                    continue
                if role not in {'user', 'assistant', 'system'}:
                    role = 'user'
                normalized.append({'role': role, 'content': content})
        if not normalized:
            fallback_text = str((payload or {}).get('message', '')).strip()
            if fallback_text:
                normalized.append({'role': 'user', 'content': fallback_text})
        return normalized

    @staticmethod
    def _build_conversation_prompt(messages: List[Dict[str, str]], topology: str) -> str:
        if not messages:
            return '请介绍当前变换器设计重点。'
        lines = [f'当前拓扑：{topology.upper()}', '以下是最近的多轮对话，请结合上下文连续回答，不要忽略前文条件：']
        for item in messages[-8:]:
            role = item.get('role', 'user')
            role_label = '用户' if role == 'user' else ('助手' if role == 'assistant' else '系统')
            lines.append(f'{role_label}：{item.get("content", "")}')
        lines.append('请基于以上上下文继续回答最后一个用户问题，保持中文、专业、连贯。')
        return '\n'.join(lines)

    @staticmethod
    def build_chat_reply(payload: Dict[str, Any], config: Dict[str, Any] = None) -> Dict[str, Any]:
        config = config or {}
        mode = str((payload or {}).get('ai_mode', config.get('AI_MODE', 'offline'))).lower()
        model = str((payload or {}).get('ai_model', config.get('AI_MODEL', PowerService.get_default_model_for_mode(mode))))
        topology = str((payload or {}).get('topology', 'buck')).lower()
        messages = PowerService._normalize_chat_messages(payload)
        latest_user_message = next((item.get('content', '') for item in reversed(messages) if item.get('role') == 'user'), '')
        prompt = PowerService._build_conversation_prompt(messages, topology)
        context = {
            'topology': topology,
            'conversation': messages[-8:],
            'latest_user_message': latest_user_message,
        }
        runtime_config = {**config, 'AI_MODEL': model, 'QWEN_MODEL': model if mode == 'qwen' else config.get('QWEN_MODEL'), 'DEEPSEEK_MODEL': model if mode == 'deepseek' else config.get('DEEPSEEK_MODEL')}
        if mode == 'qwen':
            qwen_result = qwen_engine.ping(prompt, runtime_config)
            return {'reply': qwen_result.get('content', ''), 'model_status': PowerService.get_model_status(runtime_config, requested_mode='qwen', last_source='qwen', qwen_elapsed=qwen_result.get('elapsed_seconds'))}
        if mode == 'deepseek':
            try:
                deepseek_result = deepseek_core.generate_remote_reply(prompt, runtime_config, model_name=model)
                return {'reply': deepseek_result.get('content', ''), 'model_status': PowerService.get_model_status(runtime_config, requested_mode='deepseek', last_source='deepseek', qwen_elapsed=deepseek_result.get('elapsed_seconds'))}
            except Exception:
                reply = deepseek_core.generate_reasoning_trace(topology, {'Vin': 48, 'Vout': 12, 'Iout': 5, 'Fs': 100}, {'efficiency': 95.2, 'ripple': 0.42, 'duty_cycle': 0.25, 'thermal_estimate': 38, 'inductor_val': 120, 'capacitor_val': 220}, model_name=model)
                return {'reply': f'你当前选择的是 {model}。\n\n最近问题：{latest_user_message or "请介绍当前设计重点"}\n\n{reply}', 'model_status': PowerService.get_model_status(runtime_config, requested_mode='deepseek', last_source='deepseek')}
        return {'reply': build_offline_chat_reply(latest_user_message or prompt, context), 'model_status': PowerService.get_model_status(runtime_config, requested_mode='offline', last_source='fallback')}
