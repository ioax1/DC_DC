from pathlib import Path

html = Path(r'E:\大创\buck&boost\templates\ai_dashboard.html').read_text(encoding='utf-8')
js = Path(r'E:\大创\buck&boost\static\js\ai_core.js').read_text(encoding='utf-8')
checks = {
    'model_hub_inside_drawer': 'drawer-model-hub' in html and html.find('drawer-model-hub') > html.find('id="agentDrawer"'),
    'no_main_model_hub_panel_section': '<section class="glass-panel model-hub-panel">' not in html,
    'topology_change_binding': "topologySelect.addEventListener('change'" in js,
    'mode_change_binding': "aiModeSelect.addEventListener('change'" in js,
    'model_change_binding': "qwenModelSelect.addEventListener('change'" in js,
    'logout_binding': "logoutBtn.addEventListener('click'" in js,
    'agent_open_binding': "agentFab.addEventListener('click'" in js,
    'agent_close_binding': "agentDrawerClose.addEventListener('click'" in js,
    'sync_model_options_defined': 'function syncModelOptionsByMode' in js,
    'single_domcontentloaded': js.count("document.addEventListener('DOMContentLoaded'") == 1,
}
with open(r'E:\大创\buck&boost\temp_frontend_regression_check.txt', 'w', encoding='utf-8') as f:
    for k, v in checks.items():
        f.write(f'{k}={v}\n')
print('DONE')

