import json, subprocess

def gh_json(args):
    return json.loads(subprocess.check_output(['gh', 'api'] + args))

# 1. Get all repos accessible to the user (owned or collaboratated)
repos = []
for p in range(1, 5):
    try:
        batch = gh_json(['user/repos', f'--per_page=100', f'--page={p}', '--include-repo-owner'])
        repos.extend(batch)
    except Exception as e:
        print(f'page {p} error: {e}')
        break

# 2. Identify repos where owner != eltonaguiar
external_repos = [r for r in repos if r.get('owner', {}).get('login', '') != 'eltonaguiar']
print(f'Total repos accessible: {len(repos)}')
print(f'External (non-eltonaguiar owner) repos: {len(external_repos)}')

# Print external repo full names
for r in external_repos:
    print(r.get('full_name'), '| owner:', r['owner']['login'])

json.dump([r['full_name'] for r in external_repos], open('external_repos.json', 'w'))
