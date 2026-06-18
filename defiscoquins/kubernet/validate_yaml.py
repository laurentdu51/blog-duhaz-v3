import yaml
from pathlib import Path
p=Path('c:/Users/windob/Qsync/project/k8s-manifests/defiscoquins/kubernet')
errors=[]
for f in sorted(p.glob('*.yaml')):
    try:
        with open(f,'r',encoding='utf-8') as fh:
            list(yaml.safe_load_all(fh))
    except Exception as e:
        errors.append(f"{f}: {e}")

if errors:
    print('\n'.join(errors))
else:
    print('OK')
