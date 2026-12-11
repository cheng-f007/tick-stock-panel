# ============================================================
# TSP 本地启动脚本（源码 dev 模式）
# 作用：
#   1. 把 D:\Program Files\TSP-Tools 下的 uv / pnpm 注入当前会话 PATH
#      （两工具按用户要求安装在非标准目录，dev.ps1 用 Get-Command 查找）
#   2. 固定后端端口 3019 / 前端端口 3012，与 gp_tdx(3018) 隔离
#   3. 其余依赖安装、进程管理、日志轮转全部交给上游 dev.ps1
# 用法：
#   右键"使用 PowerShell 运行"，或在 PowerShell 中执行：
#       & "G:\tick-stock-panel\启动TSP.ps1"
#   若提示脚本被禁止运行，先执行一次：
#       Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
# 停止：在运行窗口按 Ctrl-C（会结束前后端整棵进程树）
# ============================================================

$ErrorActionPreference = 'Stop'

$ToolsRoot = 'D:\Program Files\TSP-Tools'
$UvDir     = Join-Path $ToolsRoot 'uv'
$PnpmDir   = Join-Path $ToolsRoot 'pnpm'

# node.exe 目录：pnpm.cmd 内部依赖 node，缺失时报"'node'不是内部或外部命令"。
# 本机的 node 随 WorkBuddy 内置(未进系统 PATH)，此处显式定位其所在目录。
$NodeDir = ''
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if ($nodeCmd) {
    $NodeDir = Split-Path -Parent $nodeCmd.Source
} else {
    $nodeExe = Get-ChildItem -Path 'C:\Users\Administrator\.workbuddy\binaries\node\versions' `
        -Filter 'node.exe' -File -Recurse -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1
    if ($nodeExe) { $NodeDir = $nodeExe.DirectoryName }
}
if (-not $NodeDir) {
    Write-Host "[TSP] 未找到 node.exe，pnpm 无法运行。请安装 Node.js 或检查 WorkBuddy 内置 node。" -ForegroundColor Red
    exit 1
}

# 校验工具链，缺失则直接报错，不让 dev.ps1 给出误导性提示
foreach ($dir in @($UvDir, $PnpmDir)) {
    if (-not (Test-Path $dir)) {
        Write-Host "[TSP] 工具目录缺失: $dir" -ForegroundColor Red
        exit 1
    }
}

# 仅在当前会话注入 PATH，不修改系统环境变量（node 必须在 pnpm 之前）
$env:PATH = "$NodeDir;$UvDir;$PnpmDir;$env:PATH"

# 显式用 pnpm.cmd：系统执行策略可能禁止 pnpm.ps1，而 .cmd 不受影响。
# 版本探测临时把 ErrorActionPreference 降为 Continue：外部命令写 stderr 时
# Stop 会抛 NativeCommandError 直接中断脚本(本机曾在此处崩溃)。
$prevEAP = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
try {
    $uvVer   = ((& uv --version) 2>&1 | Out-String).Trim()
    $pnpmVer = ((& pnpm.cmd --version) 2>&1 | Out-String).Trim()
} finally {
    $ErrorActionPreference = $prevEAP
}
Write-Host "[TSP] node    = $((& node --version) 2>&1)" -ForegroundColor DarkGray
Write-Host "[TSP] uv      = $uvVer" -ForegroundColor DarkGray
Write-Host "[TSP] pnpm    = $pnpmVer" -ForegroundColor DarkGray
Write-Host "[TSP] backend = http://localhost:3019" -ForegroundColor DarkGray
Write-Host "[TSP] frontend= http://localhost:3012" -ForegroundColor DarkGray

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
& (Join-Path $Root 'dev.ps1') -BackendPort 3019 -FrontendPort 3012
