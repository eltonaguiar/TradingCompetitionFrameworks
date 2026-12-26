$token = gh auth token
$query = 'mutation { addDiscussionComment(input: { discussionId: "D_kwDOWaKCgc4Askga", body: "FUT-1 T2 results: all 8 daily signal families NOT PROVEN. T capped at 10 month clusters; pooling raises n but not T. No FUT-1 family registerable from 200 daily bars. Ledger rewritten with all verdicts." } ) { clientMutationId } }'
$body = @{ query = $query } | ConvertTo-Json -Depth 10
Invoke-RestMethod -Uri "https://api.github.com/graphql" -Method Post -Headers @{ Authorization = "Bearer $token"; "Content-Type" = "application/json" } -Body $body
