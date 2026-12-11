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

# 校验工具链，缺失则直接报错，不让 dev.ps1 给出误导性提示
foreach ($dir in @($UvDir, $PnpmDir)) {
    if (-not (Test-Path $dir)) {
        Write-Host "[TSP] 工具目录缺失: $dir" -ForegroundColor Red
        exit 1
    }
}

# 仅在当前会话注入 PATH，不修改系统环境变量
$env:PATH = "$UvDir;$PnpmDir;$env:PATH"

# 显式用 pnpm.cmd：系统执行策略可能禁止 pnpm.ps1，而 .cmd 不受影响
Write-Host "[TSP] uv      = $((& uv --version) 2>&1)" -ForegroundColor DarkGray
Write-Host "[TSP] pnpm    = $((& pnpm.cmd --version) 2>&1)" -ForegroundColor DarkGray
Write-Host "[TSP] backend = http://localhost:3019" -ForegroundColor DarkGray
Write-Host "[TSP] frontend= http://localhost:3012" -ForegroundColor DarkGray

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
& (Join-Path $Root 'dev.ps1') -BackendPort 3019 -FrontendPort 3012
