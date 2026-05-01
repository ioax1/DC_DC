from pathlib import Path

ai = Path(r'E:\大创\buck&boost\templates\ai_dashboard.html').read_text(encoding='utf-8')
ws = Path(r'E:\大创\buck&boost\templates\workspace.html').read_text(encoding='utf-8')
aijs = Path(r'E:\大创\buck&boost\static\js\ai_core.js').read_text(encoding='utf-8')
wsjs = Path(r'E:\大创\buck&boost\static\js\workspace.js').read_text(encoding='utf-8')
checks = {
    'ai_context_json_script': 'id="app-context" type="application/json"' in ai,
    'workspace_context_json_script': 'id="workspace-context" type="application/json"' in ws,
    'ai_json_parse': "document.getElementById('app-context')" in aijs,
    'workspace_json_parse': "document.getElementById('workspace-context')" in wsjs,
    'ai_mode_dataset': 'data-selected-mode=' in ai,
    'topology_change_binding': "topologySelect.addEventListener('change'" in aijs,
}
with open(r'E:\大创\buck&boost\temp_template_binding_verify.txt', 'w', encoding='utf-8') as f:
    for k, v in checks.items():
        f.write(f'{k}={v}\n')
print('DONE')

