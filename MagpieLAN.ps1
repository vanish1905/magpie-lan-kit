param([switch]$Lan)
$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:3425/v1'
$prefix = 'lan-kit/'
$headers = @{Authorization='Bearer magpie'}
if ($Lan) {
    $address = (Read-Host 'Magpie 根地址（含 http 或 https，不带 /v1）').Trim().TrimEnd('/')
    $uri = $address -as [Uri]
    if (!$uri -or !$uri.IsAbsoluteUri -or $uri.Scheme -notin 'http','https' -or !$uri.Host -or $uri.UserInfo -or $uri.PathAndQuery -ne '/' -or $uri.Fragment) {throw '网关地址格式错误'}
    $base = $uri.GetLeftPart([UriPartial]::Authority) + '/v1'
    $hash = [Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($base))
    $tag = [BitConverter]::ToString($hash).Replace('-','')
    $prefix = ''
    $cache = Join-Path $env:LOCALAPPDATA 'MagpieLAN-A100'
    $keyFile = Join-Path $cache "$tag.dpapi"
    while ($true) {
        $secret = $null
        if (Test-Path -LiteralPath $keyFile) {
            try { $secret = ConvertTo-SecureString (Get-Content -LiteralPath $keyFile -Raw).Trim() } catch {}
        }
        if (!$secret) { $secret = Read-Host '首次连接，请粘贴设备密钥并按回车' -AsSecureString }
        $headers.Authorization = 'Bearer ' + ([System.Net.NetworkCredential]::new('', $secret)).Password.Trim()
        try {
            $null = Invoke-RestMethod -MaximumRedirection 0 -Uri "$base/models" -Headers $headers -TimeoutSec 15
        } catch {
            if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 401) {
                Remove-Item -LiteralPath $keyFile -ErrorAction SilentlyContinue
                Write-Host '密钥无效，请重新输入。'
                continue
            }
            throw '无法连接服务器，请检查局域网连接和访问权限。'
        }
        New-Item -Path $cache -ItemType Directory -Force | Out-Null
        ConvertFrom-SecureString $secret | Set-Content -LiteralPath $keyFile -Encoding ASCII
        break
    }
}
function Send-NodeRequest($path, $data) {
    $payload = [Text.Encoding]::UTF8.GetBytes(($data | ConvertTo-Json -Depth 8 -Compress))
    Invoke-RestMethod -Uri "$base/$path" -Method Post -Headers $headers -Body $payload -ContentType 'application/json; charset=utf-8' -TimeoutSec 600
}
function Receive-NodeVideo([string]$jobId) {
    if ($jobId -notmatch '^[a-zA-Z0-9_.-]+$' -or $jobId.Contains('..')) {throw '任务 ID 格式不正确'}
    $url = "$base/videos/$jobId"
    Write-Host "任务 ID  $jobId"
    $start = Get-Date
    do {
        $state = Invoke-RestMethod -Uri $url -Headers $headers -TimeoutSec 30
        if ($state.status -eq 'completed') {break}
        if ($state.status -in 'failed','cancelled','expired') {throw "任务结束 $($state.error.message)"}
        if (((Get-Date) - $start).TotalHours -gt 2) {throw '等待超时，请凭任务 ID 继续查询'}
        Write-Host "$($state.status)  等待 $([int]((Get-Date)-$start).TotalSeconds) 秒"
        Start-Sleep -Seconds 10
    } while ($true)
    $folder = Join-Path ([Environment]::GetFolderPath('MyVideos')) 'MagpieLAN'
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    $file = Join-Path $folder ("H3-{0:yyyyMMdd-HHmmss}.mp4" -f (Get-Date))
    Invoke-WebRequest -UseBasicParsing -Uri "$url/content" -Headers $headers -TimeoutSec 300 -OutFile $file
    Write-Host "已保存 $file" -ForegroundColor Green
    Invoke-Item -LiteralPath $file
}
$history = @()
while ($true) {
    Write-Host "MagpieLAN   1 对话   2 文生视频   3 凭 ID 下载   4 清空对话   0 退出" -ForegroundColor Cyan
    $choice = Read-Host '选择'
    if ($choice -eq '0') {break}
    try {
        switch ($choice) {
            '1' {
                while ($true) {
                    $promptText = Read-Host '你（空行返回）'
                    if (!$promptText.Trim()) {break}
                    $messages = $history + @(@{role='user';content=$promptText})
                    $reply = Send-NodeRequest 'chat/completions' @{model=$prefix+'ollama/qwen4:35b-a3b'; messages=$messages;stream=$false}
                    $answer = $reply.choices[0].message.content
                    Write-Host $answer -ForegroundColor Green
                    $history = @(@($messages + @(@{role='assistant';content=$answer})) | Select-Object -Last 12)
                }
            }
            '2' {
                $description = Read-Host '描述画面和声音'
                if (!$description.Trim()) {break}
                $steps = Read-Host '448×256 短片，输入步数 2 到 50（回车用 2 步预览，画质有限）'
                if (!$steps) {$steps=2}
                if ([int]$steps -lt 2 -or [int]$steps -gt 50) {throw '步数超出范围'}
                $job = Send-NodeRequest 'videos' @{model=$prefix+'h3/minimax-h3';prompt=$description;size='448x256';fps=24;num_frames=29;num_inference_steps=[int]$steps;extra_params=@{task='t2va';duration=1.2;audio_flow_shift=3.0}}
                Receive-NodeVideo $job.id
            }
            '3' {Receive-NodeVideo (Read-Host '输入同一网关返回的任务 ID')}
            '4' {$history=@()}
        }
    } catch { Write-Host $_.Exception.Message -ForegroundColor Yellow }
}
