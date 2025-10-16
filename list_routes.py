import sys
sys.path.insert(0, '.')

from run_home import app

print("Available routes:")
for rule in app.url_map.iter_rules():
    print(rule)