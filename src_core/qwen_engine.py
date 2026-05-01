import json
import os
from src_core.remote_llm_engine import remote_llm_engine


class QwenEngine:
    """阿里千问兼容接口客户端，失败时由上层回退本地引擎。"""

    def build_reasoning_prompt(self, topology, inputs, results):
        compact_inputs = {
            'Vin': inputs.get('Vin'),
            'Vout': inputs.get('Vout'),
            'Iout': inputs.get('Iout'),
            'Fs': inputs.get('Fs'),
        }
        compact_results = {
            'efficiency': results.get('efficiency'),
            'ripple': results.get('ripple'),
            'duty_cycle': results.get('duty_cycle'),
            'inductor_val': results.get('inductor_val'),
            'capacitor_val': results.get('capacitor_val'),
            'thermal_estimate': results.get('thermal_estimate'),
        }
        return (
            '请作为中文电力电子工程助手，基于以下数据给出简洁专业分析。\n'
            f'拓扑: {topology}\n'
            f'输入: {json.dumps(compact_inputs, ensure_ascii=False)}\n'
            f'结果: {json.dumps(compact_results, ensure_ascii=False)}\n'
            '请严格按以下 4 点输出，每点 1~2 句话：1.设计结论 2.关键指标解读 3.风险点 4.优化建议。'
        )

    def generate_reasoning_trace(self, topology, inputs, results, config):
        response = remote_llm_engine.chat(
            prompt=self.build_reasoning_prompt(topology, inputs, results),
            system_prompt='你是电力电子设计平台中的中文工程分析智能体，请保持专业、简洁、稳定。',
            provider='qwen',
            config={**(config or {}), 'QWEN_MODEL': (config or {}).get('QWEN_MODEL') or (config or {}).get('AI_MODEL') or os.environ.get('QWEN_MODEL') or 'qwen3.5-flash'}
        )
        return {
            'content': response['content'],
            'elapsed_seconds': response['elapsed_seconds'],
            'model': response['model'],
            'provider': 'qwen'
        }

    def ping(self, prompt, config):
        response = remote_llm_engine.chat(
            prompt=prompt,
            system_prompt='你是一个简洁、可靠的中文 AI 助手。',
            provider='qwen',
            config={**(config or {}), 'QWEN_MODEL': (config or {}).get('QWEN_MODEL') or (config or {}).get('AI_MODEL') or os.environ.get('QWEN_MODEL') or 'qwen3.5-flash'}
        )
        return {
            'content': response['content'],
            'elapsed_seconds': response['elapsed_seconds'],
            'model': response['model'],
            'provider': 'qwen'
        }


qwen_engine = QwenEngine()
