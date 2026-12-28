import json, subprocess

# Get open issues the authenticated user can access
data = json.loads(subprocess.check_output([
    'gh', 'search', 'issues',
    '--state', 'open',
    '--json', 'repository,number,title,createdAt,updatedAt,commentsCount,url',
    '--limit', '100'
]))

external = []
for i in data:
    repo_owner = i.get('repository', {}).get('owner', {}).get('login', '')
    repo_name = i.get('repository', {}).get('nameWithOwner', i.get('repository', {}).get('name', ''))
    if repo_owner != 'eltonaguiar':
        external.append({
            'repo': repo_name,
            'issue_number': i.get('number'),
            'title': i.get('title'),
            'created_at': i.get('createdAt'),
            'updated_at': i.get('updatedAt'),
            'comments_count': i.get('commentsCount', 0),
            'url': i.get('url'),
        })

# Sort by updated_at desc, then comments_count desc
external.sort(key=lambda x: (x['updated_at'] or '', x['comments_count']), reverse=True)

print(json.dumps(external[:20], indent=2))
