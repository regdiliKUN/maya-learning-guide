param([string]$MayaAppDir = '')
$ErrorActionPreference = 'Stop'
if (-not $MayaAppDir) {
    if ($env:MAYA_APP_DIR) { $MayaAppDir = $env:MAYA_APP_DIR }
    else { $MayaAppDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'maya' }
}
$MayaAppDir = [IO.Path]::GetFullPath($MayaAppDir)
$ModulesRoot = [IO.Path]::GetFullPath((Join-Path $MayaAppDir 'modules'))
$InstallRoot = [IO.Path]::GetFullPath((Join-Path $ModulesRoot 'MayaLearningGuide'))
$ModuleFile = Join-Path $ModulesRoot 'MayaLearningGuide.mod'
if ([IO.Path]::GetDirectoryName($InstallRoot) -ine $ModulesRoot.TrimEnd('\', '/')) { throw '目标路径检查失败。' }
if (Test-Path -LiteralPath $InstallRoot) {
    $Item = Get-Item -LiteralPath $InstallRoot -Force
    if ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '目标是链接，已保留。' }
    $Marker = Join-Path $InstallRoot '.maya-learning-guide-install.json'
    if (-not (Test-Path -LiteralPath $Marker)) { throw '找不到安装所有权记录，已保留现有目录。' }
    if ((Get-Content -LiteralPath $Marker -Raw | ConvertFrom-Json).project -ne 'regdilikun.maya-learning-guide') {
        throw '安装所有权检查失败，已保留现有目录。'
    }
}
if (Test-Path -LiteralPath $ModuleFile) {
    $ModuleItem = Get-Item -LiteralPath $ModuleFile -Force
    if ($ModuleItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '模块文件是链接，已保留。' }
    if (-not (Get-Content -LiteralPath $ModuleFile -Raw).Contains('# Managed by regdilikun.maya-learning-guide')) {
        throw '模块文件不是本安装器创建的，已保留。'
    }
}
# Move the owned package to a backup instead of deleting user-edited knowledge.
if (Test-Path -LiteralPath $InstallRoot) {
    $BackupBase = Join-Path $MayaAppDir 'MayaLearningGuide-backups'
    if (Test-Path -LiteralPath $BackupBase) {
        if ((Get-Item -LiteralPath $BackupBase -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '备份目录是链接，已停止。' }
    }
    $BackupRoot = Join-Path $BackupBase ('uninstalled-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 6))
    New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null
    $SavedRoot = Join-Path $BackupRoot 'MayaLearningGuide'
    $SavedModule = Join-Path $BackupRoot 'MayaLearningGuide.mod.bak'
    try {
        Move-Item -LiteralPath $InstallRoot -Destination $SavedRoot
        if (Test-Path -LiteralPath $ModuleFile) { Move-Item -LiteralPath $ModuleFile -Destination $SavedModule }
    }
    catch {
        if ((Test-Path -LiteralPath $SavedRoot) -and -not (Test-Path -LiteralPath $InstallRoot)) {
            Move-Item -LiteralPath $SavedRoot -Destination $InstallRoot
        }
        if ((Test-Path -LiteralPath $SavedModule) -and -not (Test-Path -LiteralPath $ModuleFile)) {
            Move-Item -LiteralPath $SavedModule -Destination $ModuleFile
        }
        throw
    }
    Write-Host "已卸载。个人修改和旧知识库保存在：$BackupRoot"
}
elseif (Test-Path -LiteralPath $ModuleFile) {
    Remove-Item -LiteralPath $ModuleFile -Force
    Write-Host '已移除残留的 MayaLearningGuide 模块文件。'
}
else { Write-Host '未发现本安装器创建的 MayaLearningGuide。' }
Write-Host '已打开的 Maya 请先执行 import maya_guide; maya_guide.stop()，再重启 Maya。'
