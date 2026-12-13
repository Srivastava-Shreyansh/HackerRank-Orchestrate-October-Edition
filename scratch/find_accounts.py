import os

targets = ['account_7566', 'account_004', 'account_3960', 'account_4248', 'account_9797', 'account_9335']

for root, dirs, files in os.walk('dataset'):
    for f in files:
        if f.endswith(('.csv', '.json', '.sql', '.log', '.txt')):
            p = os.path.join(root, f)
            try:
                with open(p, 'r', encoding='utf-8', errors='ignore') as fp:
                    for i, line in enumerate(fp):
                        for t in targets:
                            if t in line:
                                print(f"{t} in {p}:{i+1} -> {line.strip()[:110]}")
            except Exception:
                pass
