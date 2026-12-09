param([string]$MayaAppDir = '')
$ErrorActionPreference = 'Stop'
$ProjectId = 'regdilikun.maya-learning-guide'
$PackageName = 'MayaLearningGuide'
$SourceRoot = [IO.Path]::GetFullPath($PSScriptRoot)
if (-not $MayaAppDir) {
    if ($env:MAYA_APP_DIR) { $MayaAppDir = $env:MAYA_APP_DIR }
    else { $MayaAppDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'maya' }
}
$MayaAppDir = [IO.Path]::GetFullPath($MayaAppDir)
$ModulesRoot = [IO.Path]::GetFullPath((Join-Path $MayaAppDir 'modules'))
$InstallRoot = [IO.Path]::GetFullPath((Join-Path $ModulesRoot $PackageName))
$ModuleFile = Join-Path $ModulesRoot 'MayaLearningGuide.mod'
$MarkerName = '.maya-learning-guide-install.json'
$ManagedHeader = '# Managed by regdilikun.maya-learning-guide'
if (-not (Test-Path -LiteralPath (Join-Path $SourceRoot 'scripts\maya_guide\__init__.py'))) {
    throw '安装包不完整：找不到 scripts/maya_guide/__init__.py。请先完整解压 ZIP。'
}
$KnowledgePath = Join-Path $SourceRoot 'scripts\maya_guide\data\knowledge.json'
try {
    $Knowledge = Get-Content -LiteralPath $KnowledgePath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($Knowledge.schema_version -ne 1 -or $Knowledge.entries -isnot [Array] -or $Knowledge.entries.Count -eq 0) {
        throw '需要非空 entries 数组和 schema_version: 1。'
    }
}
catch { throw "安装包内置知识库缺失或损坏：$($_.Exception.Message)" }
if ($SourceRoot.TrimEnd('\', '/') -ieq $InstallRoot.TrimEnd('\', '/')) {
    throw '请从解压后的安装包运行更新，不要从已安装目录覆盖自己。'
}
if ($SourceRoot.StartsWith($InstallRoot.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw '不能从已安装目录的子目录执行更新。'
}
if ([IO.Path]::GetDirectoryName($InstallRoot) -ine $ModulesRoot.TrimEnd('\', '/')) {
    throw '目标路径检查失败。'
}
if (Test-Path -LiteralPath $InstallRoot) {
    $Item = Get-Item -LiteralPath $InstallRoot -Force
    if ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '安装目标是链接，已停止。' }
    $Marker = Join-Path $InstallRoot $MarkerName
    if (-not (Test-Path -LiteralPath $Marker)) { throw "目标目录不是本安装器创建的，已保留：$InstallRoot" }
    if ((Get-Content -LiteralPath $Marker -Raw | ConvertFrom-Json).project -ne $ProjectId) {
        throw '安装所有权检查失败，已保留现有目录。'
    }
}
if (Test-Path -LiteralPath $ModuleFile) {
    $ModuleItem = Get-Item -LiteralPath $ModuleFile -Force
    if ($ModuleItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '模块文件是链接，已停止。' }
    if (-not (Get-Content -LiteralPath $ModuleFile -Raw).Contains($ManagedHeader)) {
        throw "已存在其他来源的模块文件，已保留：$ModuleFile"
    }
}
New-Item -ItemType Directory -Path $ModulesRoot -Force | Out-Null
# Keep backups and staging outside modules: Maya scans module directories recursively.
$StageRoot = Join-Path $MayaAppDir ('.mlg-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $StageRoot | Out-Null
$PackageItems = @('scripts', 'docs', 'README.md', 'LICENSE', 'install.ps1', 'install.bat', 'uninstall.ps1', 'uninstall.bat', 'drag_install.py')
$BackedUpRoot = $null
$BackedUpModule = $null
$InstalledNew = $false
$TemporaryModule = Join-Path $ModulesRoot ('.MayaLearningGuide-' + [Guid]::NewGuid().ToString('N') + '.tmp')
try {
    foreach ($Name in $PackageItems) {
        $SourceItem = Join-Path $SourceRoot $Name
        if (Test-Path -LiteralPath $SourceItem) { Copy-Item -LiteralPath $SourceItem -Destination $StageRoot -Recurse }
    }
    # Personal entries survive upgrades; the full previous package is backed up below.
    $PersonalEntries = Join-Path $InstallRoot 'scripts\maya_guide\data\user_knowledge.json'
    if (Test-Path -LiteralPath $PersonalEntries) {
        $PersonalTarget = Join-Path $StageRoot 'scripts\maya_guide\data\user_knowledge.json'
        New-Item -ItemType Directory -Path ([IO.Path]::GetDirectoryName($PersonalTarget)) -Force | Out-Null
        Copy-Item -LiteralPath $PersonalEntries -Destination $PersonalTarget -Force
        try { Get-Content -LiteralPath $PersonalEntries -Raw -Encoding UTF8 | ConvertFrom-Json | Out-Null }
        catch { Write-Warning '个人知识库已原样保留，但 JSON 需要修复。' }
    }
    $InstallRecord = @{ project = $ProjectId; version = '0.2.3'; installedAt = [DateTime]::UtcNow.ToString('o'); source = $SourceRoot } | ConvertTo-Json
    [IO.File]::WriteAllText((Join-Path $StageRoot $MarkerName), $InstallRecord, [Text.UTF8Encoding]::new($false))
    $PortablePath = $InstallRoot.Replace('\', '/')
    $ModuleText = "$ManagedHeader`n+ MayaLearningGuide 0.2.3 $PortablePath`nscripts: scripts`n"
    [IO.File]::WriteAllText($TemporaryModule, $ModuleText, [Text.UTF8Encoding]::new($false))
    if ((Test-Path -LiteralPath $InstallRoot) -or (Test-Path -LiteralPath $ModuleFile)) {
        $BackupBase = Join-Path $MayaAppDir 'MayaLearningGuide-backups'
        if (Test-Path -LiteralPath $BackupBase) {
            if ((Get-Item -LiteralPath $BackupBase -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '备份目录是链接，已停止。' }
        }
        $BackupRoot = Join-Path $BackupBase ((Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 6))
        New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null
        if (Test-Path -LiteralPath $InstallRoot) {
            $SavedRoot = Join-Path $BackupRoot $PackageName
            Move-Item -LiteralPath $InstallRoot -Destination $SavedRoot
            $BackedUpRoot = $SavedRoot
        }
        if (Test-Path -LiteralPath $ModuleFile) {
            $SavedModule = Join-Path $BackupRoot 'MayaLearningGuide.mod.bak'
            Move-Item -LiteralPath $ModuleFile -Destination $SavedModule
            $BackedUpModule = $SavedModule
        }
        Write-Host "旧版及知识库已完整备份：$BackupRoot"
    }
    Move-Item -LiteralPath $StageRoot -Destination $InstallRoot
    $InstalledNew = $true
    Move-Item -LiteralPath $TemporaryModule -Destination $ModuleFile
    Write-Host "已安装到：$InstallRoot"
    Write-Host '重启 Maya 后悬浮说明自动开启（首次可能询问是否允许运行插件的 userSetup.py，选允许）。'
    Write-Host '打开学习面板：在脚本编辑器的 Python 页执行 import maya_guide; maya_guide.start()'
    Write-Host '不会修改你自己的 userSetup.py；面板里可关闭“启动 Maya 时自动开启”。'
}
catch {
    if ($InstalledNew -and (Test-Path -LiteralPath $InstallRoot) -and -not (Test-Path -LiteralPath $StageRoot)) {
        Move-Item -LiteralPath $InstallRoot -Destination $StageRoot
    }
    if ($BackedUpRoot -and -not (Test-Path -LiteralPath $InstallRoot)) {
        Move-Item -LiteralPath $BackedUpRoot -Destination $InstallRoot
    }
    if ($BackedUpModule -and -not (Test-Path -LiteralPath $ModuleFile)) {
        Move-Item -LiteralPath $BackedUpModule -Destination $ModuleFile
    }
    throw
}
finally {
    # Only this invocation's checked, freshly created staging directory is removed.
    if (([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($StageRoot)).TrimEnd('\', '/') -ieq $MayaAppDir.TrimEnd('\', '/')) -and (Test-Path -LiteralPath $StageRoot)) {
        Remove-Item -LiteralPath $StageRoot -Recurse -Force
    }
    if (Test-Path -LiteralPath $TemporaryModule) { Remove-Item -LiteralPath $TemporaryModule -Force }
}
