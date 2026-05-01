from pathlib import Path

js = Path(r'E:\大创\buck&boost\static\js\ai_core.js').read_text(encoding='utf-8')
html = Path(r'E:\大创\buck&boost\templates\ai_dashboard.html').read_text(encoding='utf-8')
checks = {
    'topology_change_binding': "topologySelect.addEventListener('change'" in js,
    'topology_push_timeline': '拓扑已切换' in js,
    'topology_snapshot_refresh': '当前为 Boost 升压拓扑' in js and '当前为 Buck 降压拓扑' in js,
    'innovation_dom_strategy': 'id="topologyStrategyText"' in html,
    'innovation_dom_focus': 'id="topologyFocusText"' in html,
    'innovation_dom_capsules': 'id="engineeringCapsules"' in html,
}
with open(r'E:\大创\buck&boost\temp_topology_innovation_check.txt', 'w', encoding='utf-8') as f:
    for key, value in checks.items():
        f.write(f'{key}={value}\n')
print('DONE')

