import os
import re

root_dir = os.path.join("daemon", "qpp_daemon")
pattern = re.compile(r'(from|import)\s+daemon\.qpp_daemon\.')

for dirpath, dirnames, filenames in os.walk(root_dir):
    for fn in filenames:
        if fn.endswith('.py'):
            full = os.path.join(dirpath, fn)
            with open(full, 'r', encoding='utf-8') as f:
                content = f.read()
            if pattern.search(content):
                new_content = pattern.sub(r'\1 qpp_daemon.', content)
                with open(full, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                print(f"Fixed: {full}")

print("Done.")