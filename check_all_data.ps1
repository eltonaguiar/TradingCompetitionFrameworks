# Check XM-1 datasets
Write-Output "=== XM-1 datasets ==="
foreach ($file in Get-ChildItem data\season-XM-1 -Recurse -File) {
    $data = Get-Content $file.FullName | ConvertFrom-Json
    if ($data -is [array] -and $data.Count -gt 0) {
        $first_ts = $data[0].ts
        $last_ts = $data[$data.Count-1].ts
        Write-Output "$($file.Name): count=$($data.Count), first_ts=$first_ts, last_ts=$last_ts"
    }
}

# Check OMS-1 datasets
Write-Output "`n=== OMS-1 datasets ==="
foreach ($file in Get-ChildItem data\season-OMS-1 -Recurse -File) {
    $data = Get-Content $file.FullName | ConvertFrom-Json
    if ($data -is [array] -and $data.Count -gt 0) {
        $first_ts = $data[0].ts
        $last_ts = $data[$data.Count-1].ts
        Write-Output "$($file.Name): count=$($data.Count), first_ts=$first_ts, last_ts=$last_ts"
    }
}

# Check forward data
Write-Output "`n=== FUT-1 forward datasets ==="
foreach ($file in Get-ChildItem data\season-FUT-1-forward -Recurse -File) {
    if ($file.Extension -eq '.json') {
        $data = Get-Content $file.FullName | ConvertFrom-Json
        if ($data -is [array] -and $data.Count -gt 0) {
            $first_ts = $data[0].ts
            $last_ts = $data[$data.Count-1].ts
            Write-Output "$($file.Name): count=$($data.Count), first_ts=$first_ts, last_ts=$last_ts"
        }
    }
}