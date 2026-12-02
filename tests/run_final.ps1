# Lượt kiểm thử chính thức cho khóa luận: L0 (tĩnh, bảo mật) + L1 (lặp 3 lần) + L2 (hạ tầng thật dùng một lần).
# Chạy từ thư mục gốc dự án:  powershell -ExecutionPolicy Bypass -File tests\run_final.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

Write-Host "== Kiểm tra điều kiện trước khi chạy ==" -ForegroundColor Cyan
$dirty = git status --porcelain | Where-Object { $_ -notmatch '^\?\? tests/reports/' }
if ($dirty) {
    Write-Host "Cây mã còn thay đổi chưa commit; báo cáo sẽ ghi dirty=True:" -ForegroundColor Yellow
    $dirty | Select-Object -First 15 | ForEach-Object { Write-Host "  $_" }
    if ((Read-Host "Vẫn chạy? (y/N)") -ne "y") { exit 1 }
}
docker version --format "{{.Server.Version}}" *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "Docker Desktop chưa chạy. Mở Docker rồi chạy lại." -ForegroundColor Red; exit 1 }

$commit = (git rev-parse --short=7 HEAD).Trim()
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$output = "tests/reports/final_${stamp}_$commit"
Write-Host "== Bắt đầu: $output (khoảng 60-90 phút; không dùng máy nặng trong lúc đo hiệu năng) ==" -ForegroundColor Cyan
$started = Get-Date
uv run python tests/run_all.py --lanes L0,L1,L2 --repeat 3 --output $output
$code = $LASTEXITCODE
$minutes = [math]::Round(((Get-Date) - $started).TotalMinutes, 1)

Write-Host ""
Write-Host "== Xong sau $minutes phút, mã thoát $code (0 = sạch, 1 = có FAIL, 2 = còn điều kiện chờ dữ liệu/BLOCKED) ==" -ForegroundColor Cyan
Write-Host "Báo cáo:        $output\TEST_REPORT.html"
Write-Host "Phán quyết:     $output\metrics\condition_verdicts.csv"
Write-Host "Bảng LaTeX:     $output\latex\"
Write-Host "Hình (PDF):     $output\figures\"
Write-Host "Lỗi cần xem:    $output\defects.csv"
if (Test-Path "$output\TEST_REPORT.html") { Start-Process (Resolve-Path "$output\TEST_REPORT.html") }
exit $code
