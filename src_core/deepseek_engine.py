from src_core.remote_llm_engine import remote_llm_engine
from typing import Dict, Any

class DeepSeekEngine:
    """
    模拟 DeepSeek-R1 (推理模型) 引擎。
    提供面向电路设计的思维链 (CoT) 推理。
    """

    def __init__(self):
        self.knowledge_base = {
            "efficiency_low": {
                "reason": "主要损耗机制：导通损耗 (I²R) 过大。",
                "solution": "建议降低 MOSFET 的导通电阻 Rds(on) 或电感的直流电阻 DCR。考虑采用同步整流技术。",
                "trace": "正在排查拓扑参数... 占空比正常... 开关频率正常... 效率 < 90%... 检测到与高负载电流的相关性。"
            },
            "ripple_high": {
                "reason": "对于当前开关频率，输出电容 (C_out) 容量不足。",
                "solution": "增大输出电容 C_out 或改用低 ESR 的聚合物电容。或者，提高开关频率 Fsw。",
                "trace": "正在分析电压纹波... 检测到 > 1%... 估计 ESR 贡献占比 60%... 电容容量贡献占比 40%..."
            },
            "duty_limit": {
                "reason": "占空比接近理论极限 (D > 0.85 或 D < 0.1)。",
                "solution": "该 V_in/V_out 比率不适合当前拓扑。建议使用多级变换或更换拓扑 (如 Flyback/Sepic)。",
                "trace": "检查转换比率... Vout/Vin = {ratio:.2f}... 计算占空比为 {duty:.2f}... 违反安全裕度。"
            },
            "thermal_warning": {
                "reason": "预估温升超过 40°C，热设计风险较高。",
                "solution": "必须增加散热片面积或使用风冷。电路层面需提升效率以减少热耗散功率。",
                "trace": "热仿真启动... 计算总损耗功率... 结温估算 > 65°C... 这一数值在长期运行中不可接受。"
            },
            "dcm_risk": {
                "reason": "系统可能进入断续导通模式 (DCM)，轻载下动态响应变差。",
                "solution": "增大电感值 L 以减小纹波电流，或接受 DCM 模式并调整控制环路补偿。",
                "trace": "计算 ΔIL/2... 发现谷值电流接近零... 临界导通条件触发... 需要权衡瞬态响应与体积。"
            }
        }

    def generate_reasoning_trace(self, topology: str, inputs: Dict[str, Any], results: Dict[str, Any], model_name: str = "deepseek-v3.2") -> str:
        topology = str(topology).lower()
        
        topo_desc = '降压'
        if topology == 'boost':
            topo_desc = '升压'
        elif topology == 'flyback':
            topo_desc = '隔离反激'
        elif topology == 'forward':
            topo_desc = '隔离正激'

        trace_steps = []
        trace_steps.append(f"思维过程 ({model_name}):")
        trace_steps.append(f"1.  **接受任务**: 用户希望设计 {topology.upper()} 变换器。规约: {inputs['Vin']}V -> {inputs['Vout']}V @ {inputs['Iout']}A, Fs={inputs['Fs']}kHz.")
        trace_steps.append(f"    *思考*: 这是一个典型的 {topo_desc} 应用场景。{'输入输出压差较大' if abs(inputs['Vin']-inputs['Vout']) > 20 else '压差适中'}。")

        # 步骤 2: 物理有效性检查
        eff = results.get('efficiency', 0)
        ripple = results.get('ripple', 0)
        duty = results.get('duty_cycle', 0)
        temp = results.get('thermal_estimate', 25)

        trace_steps.append(f"2.  **构建物理模型**: 解析计算完成。")
        trace_steps.append(f"    - 效率: {eff:.2f}% (目标 > 90%)")
        trace_steps.append(f"    - 纹波: {ripple:.3f}% (通常需 < 1%)")
        trace_steps.append(f"    - 核心温升: +{temp-25:.1f}°C")

        # 步骤 3: 诊断推理
        issues = []
        if eff < 90:
            issues.append(self.knowledge_base['efficiency_low'])
        if ripple > 1.0: # 1%
            issues.append(self.knowledge_base['ripple_high'])
        if duty > 0.85 or duty < 0.1:
            issues.append(self.knowledge_base['duty_limit'])
        if temp > 65: # Ambient 25 + 40 rise = 65
            issues.append(self.knowledge_base['thermal_warning'])

        # 模拟 CCM/DCM 检查 (假设 ripple current ratio > 1.8 implies risky DCM boundary or deep DCM)
        # 简单判定: 纹波电流 >> 2*Iout (对于 Boost 略有不同，这里做简化模拟)
        # 只能基于已有数据推断

        if not issues:
            trace_steps.append(f"3.  **深度评估**: 参数组合位于 Pareto 前沿附近。")
            trace_steps.append(f"    *独白*: 看起来很不错，电感和电容的选择平衡了体积和性能。热裕度也足够。")
            trace_steps.append(f"4.  **最终结论**: 这是一个**推荐**的工程设计。")
        else:
            trace_steps.append(f"3.  **异常诊断**: 发现 {len(issues)} 个潜在风险点。")
            for i, issue in enumerate(issues, 1):
                trace_steps.append(f"    **风险点 {i}**: {issue['reason']}")
                if 'ratio' in issue['trace']:
                   trace_steps.append(f"    > *思维链*: {issue['trace'].format(ratio=inputs['Vout']/inputs['Vin'], duty=duty)}")
                else:
                   trace_steps.append(f"    > *思维链*: {issue['trace']}")
                trace_steps.append(f"    > *专家建议*: {issue['solution']}")

            trace_steps.append(f"4.  **修正方案**: 建议立即根据上述“专家建议”微调 L/C 或 Fs 参数。")

        return "\n".join(trace_steps)

    def suggest_improvements(self, current_eff):
        """
        模拟改进建议。
        """
        if current_eff > 98:
            return "效率已达到世界级水平。请关注热管理布局。"
        elif current_eff > 95:
            return "尝试优化死区时间控制 (Dead-time Control) 以再通过挤出 0.5% 的效率。"
        else:
            return "建议将 MOSFET 升级为 GaN 器件 (例如 GS66508) 以减少开关损耗。"

    def generate_remote_reply(self, prompt, config, model_name='deepseek-v3.2'):
        response = remote_llm_engine.chat(
            prompt=prompt,
            system_prompt='你是中文电力电子工程智能助手，请基于用户问题给出专业、清晰、工程化的回答。',
            provider='deepseek',
            config={**(config or {}), 'DEEPSEEK_MODEL': model_name, 'AI_MODEL': model_name}
        )
        return response

# 单例
deepseek_core = DeepSeekEngine()
