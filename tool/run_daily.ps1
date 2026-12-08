# Chay boi Task Scheduler: dang 1 bai DA DUYET trong Threads Studio, ghi ket qua vao run_log.txt
# Dat bien moi truong THREADS_STUDIO_PYTHON neu muon tro toi python/venv cu the.
$python = $env:THREADS_STUDIO_PYTHON
if (-not $python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $python = $cmd.Source }
}
if (-not $python) {
    Write-Error "Khong tim thay python. Cai Python hoac dat THREADS_STUDIO_PYTHON."
    exit 1
}
& $python (Join-Path $PSScriptRoot "post_scheduled.py")
