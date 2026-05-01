OFFLINE_CHAT_KNOWLEDGE = {
    '网站介绍': '本平台面向 DC-DC DC/DC/Flyback/Forward 变换器设计，支持参数计算、效率与纹波分析、ML 多目标优化结果读取、图像查看和中文智能解释。',
    'buck': 'Buck 适合输入高于输出的降压场景，通常重点关注稳压、纹波控制与效率。',
    'boost': 'Boost 适合输入低于输出的升压场景，通常重点关注占空比极限、器件应力和效率。',
    'flyback': 'Flyback 适合隔离型升降压应用和中小功率场景，重点关注漏感和电压尖峰。',
    'forward': 'Forward 适合中小功率隔离输出场景，重点关注变压器磁复位技术。',
    '效率': '效率越高，意味着导通损耗、开关损耗和磁性器件损耗越低，热设计压力也更小。',
    '纹波': '输出纹波越小，代表滤波参数和开关频率匹配越合理，输出稳定性通常更好。',
    '帕累托前沿': '帕累托前沿图用于展示效率和纹波等多目标之间的折中关系，曲线边界上的点通常代表更优解集。',
    '参数灵敏度': '参数灵敏度分析图反映各设计变量对性能指标的影响强弱，可用于确定优先调参方向。',
    '电感': '电感主要影响电流纹波与动态响应，数值偏小可能增大纹波，偏大则会增加体积和成本。',
    '电容': '输出电容主要影响电压纹波与瞬态支撑能力，低 ESR 电容通常更利于抑制输出纹波。',
    '开关频率': '开关频率升高有助于减小电感和电容需求，但也可能提高开关损耗。',
    '报告': '报告会记录当前输入工况、模型模式、模型名称、适用场景和关键指标，便于工作台回看。',
}


def build_offline_chat_reply(user_text: str, context: dict | None = None) -> str:
    text = (user_text or '').strip()
    context = context or {}
    if not text:
        return '你可以询问拓扑选择、效率含义、纹波控制、帕累托前沿图、参数灵敏度分析图或当前设计建议。'

    matched = []
    lower_text = text.lower()
    for key, value in OFFLINE_CHAT_KNOWLEDGE.items():
        if key.lower() in lower_text or lower_text in key.lower():
            matched.append(f'【{key}】{value}')

    if not matched:
        topology = str(context.get('topology', 'buck')).upper()
        return f'当前为本地离线知识库回复。你可以继续围绕 {topology} 拓扑的效率、纹波、电感、电容、帕累托前沿图或参数灵敏度分析图提问。'

    prefix = '以下是本地离线知识库整理的回答：'
    if context.get('topology'):
        prefix += f' 当前任务拓扑为 {str(context.get("topology")).upper()}。'
    return prefix + '\n' + '\n'.join(matched)
