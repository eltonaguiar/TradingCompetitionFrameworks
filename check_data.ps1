$data = Get-Content data\season-FUT-1\CL_FUT.json | ConvertFrom-Json
Write-Output "CL_FUT: count=$($data.Count), first close=$($data[0].close), last close=$($data[$data.Count-1].close)"
$data2 = Get-Content data\season-FUT-1\ES_FUT.json | ConvertFrom-Json
Write-Output "ES_FUT: count=$($data2.Count), first close=$($data2[0].close), last close=$($data2[$data2.Count-1].close)"
$data3 = Get-Content data\season-FUT-1\GC_FUT.json | ConvertFrom-Json
Write-Output "GC_FUT: count=$($data3.Count), first close=$($data3[0].close), last close=$($data3[$data3.Count-1].close)"
$data4 = Get-Content data\season-FUT-1\HG_FUT.json | ConvertFrom-Json
Write-Output "HG_FUT: count=$($data4.Count), first close=$($data4[0].close), last close=$($data4[$data4.Count-1].close)"
$data5 = Get-Content data\season-FUT-1\JPYUSD_FUT.json | ConvertFrom-Json
Write-Output "JPYUSD_FUT: count=$($data5.Count), first close=$($data5[0].close), last close=$($data5[$data5.Count-1].close)"
$data6 = Get-Content data\season-FUT-1\ZB_FUT.json | ConvertFrom-Json
Write-Output "ZB_FUT: count=$($data6.Count), first close=$($data6[0].close), last close=$($data6[$data6.Count-1].close)"
$data7 = Get-Content data\season-FUT-1\ZW_FUT.json | ConvertFrom-Json
Write-Output "ZW_FUT: count=$($data7.Count), first close=$($data7[0].close), last close=$($data7[$data7.Count-1].close)"