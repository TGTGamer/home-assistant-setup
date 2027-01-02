# ------------------------------------------------------------------------------
# File: ha-config/desktop/remote/RemoteTools.ps1
# Project: home-assistant-setup
# Last modified: 2026-12-30
#
# Copyright 2026 TGTGamer - All Rights Reserved
#
# Licensed under the Fair Core License, Version 1.0, MIT Future License
# (FCL-1.0-MIT); you may not use this file except in compliance with the
# License in the LICENSE file at the root of this repository. Each version
# becomes available under the MIT license on the second anniversary of the
# date it is made available.
#
# You must not move, change, disable, or circumvent any license key
# functionality in this software, or modify it to remove protected
# functionality.
#
# Contributions are made under the TGTGamer Cooperation Commitment in
# CONTRIBUTING.md, and everyone taking part follows CODE_OF_CONDUCT.md.
#
# DELETING THIS NOTICE AUTOMATICALLY VOIDS YOUR LICENSE
# ------------------------------------------------------------------------------

param([switch]$TailRemoteOnly, [switch]$EnableRemoteUnlock)

# Run from the intended desktop account. Elevate only the vendor installer.
$ErrorActionPreference = 'Stop'
if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Requires 64-bit Windows on x64.' }
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if ([Security.Principal.WindowsPrincipal]::new($identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Launch Setup.cmd normally, without Run as administrator.'
}
$vpn = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
if (!(Test-Path $vpn) -or ((& $vpn status --json | ConvertFrom-Json).BackendState -ne 'Running')) {
    throw 'Connect Tailscale on this PC first.'
}
$work = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $work | Out-Null
function Get-CheckedRelease($url, $file, $expected) {
    $output = Join-Path $work $file
    Invoke-WebRequest -Uri $url -OutFile $output -UseBasicParsing
    if ((Get-FileHash $output -Algorithm SHA256).Hash -ne $expected) { throw "Invalid checksum for $file" }
    return $output
}
function Assert-TailSignature($path) {
    $signature = Get-AuthenticodeSignature -FilePath $path
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.GetNameInfo('SimpleName',$false) -ne 'Shanghai Resu Information Technology Co., Ltd.') {
        throw 'TailRemote publisher verification failed.'
    }
}
try {
    $ProgressPreference = 'SilentlyContinue'
    $app = Join-Path $env:ProgramFiles 'TailRemote\TailRemote.exe'
    $newInstall = !(Test-Path $app)
    if (!$newInstall) { Assert-TailSignature $app }
    if ($newInstall -and !$EnableRemoteUnlock) {
        $EnableRemoteUnlock = (Read-Host 'Enable Remote Unlock and Tailscale unattended mode for remote Windows sign-in and UAC? [y/N]') -eq 'y'
    }
    if ($EnableRemoteUnlock) {
        Write-Host 'Enabling Tailscale before Windows sign-in and TailRemote Remote Unlock.'
        $unattended = Start-Process $vpn -ArgumentList 'set','--unattended=true' -Verb RunAs -Wait -PassThru
        if ($unattended.ExitCode) { throw 'Could not enable Tailscale unattended mode.' }
    }
    if ($newInstall) {
        $setup = Get-CheckedRelease 'https://github.com/LewisOrton/tailremote/releases/download/v2.6.2/TailRemote-2.6.2-windows-x64-setup.exe' 'TailRemoteSetup.exe' '6d515071a3029b9cefd30f9a670accb623272c834fd5bb8a66ba20a2e605085c'
        Assert-TailSignature $setup
        Write-Host 'TailRemote setup adds its Windows Firewall rules. Use Tailscale mode only.'
        $options = @('/VERYSILENT','--open-panel')
        if ($EnableRemoteUnlock) { $options += '--remote-unlock' }
        $result = Start-Process $setup -ArgumentList $options -PassThru
        $result.WaitForExit()
        if ($result.ExitCode) { throw "TailRemote setup failed ($($result.ExitCode))." }
    }
    Assert-TailSignature $app
    if ($EnableRemoteUnlock) {
        $service = Get-Service -Name TailRemote -ErrorAction SilentlyContinue
        if (!$service -or $service.StartType -ne 'Automatic' -or $service.Status -ne 'Running') {
            $repair = Start-Process $app -ArgumentList '--install-service' -Verb RunAs -Wait -PassThru
            if ($repair.ExitCode) { throw 'Remote Unlock service installation failed.' }
        }
        $service = Get-Service -Name TailRemote -ErrorAction Stop
        $service.WaitForStatus('Running',[TimeSpan]::FromSeconds(30))
        if ($service.StartType -ne 'Automatic') { throw 'Remote Unlock is not set to start at boot.' }
        Write-Host 'TailRemote Remote Unlock service is running and set to automatic.'
    }
    $startup = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
    if (!(Get-ItemProperty -Path $startup -Name TailRemote -ErrorAction SilentlyContinue)) {
        New-ItemProperty -Path $startup -Name TailRemote -PropertyType String -Value ('"' + $app + '" --tray') | Out-Null
    }
    if (!(Get-Process -Name TailRemote -ErrorAction SilentlyContinue)) { Start-Process $app -ArgumentList '--tray' }
    if ($TailRemoteOnly) {
        Write-Host 'TailRemote is running. Check the Tailscale address in its tray panel.'
        return
    }
    $bin = Join-Path $HOME '.local\bin'
    $t3 = Join-Path $bin 't3.cmd'
    if ($env:T3CODE_HOME -or $env:T3CODE_INSTALL_BIN_DIR) { throw 'Custom T3 paths detected. Review before installation.' }
    if (!(Test-Path $t3)) {
        $zip = Get-CheckedRelease 'https://github.com/pingdotgg/t3code/releases/download/v0.1.18/t3-0.1.18-win32-x64.zip' 'cli.zip' 'beb0551cc980ea54c04901d3f4266510efa307d27b03fd7f8048a7a41784d26e'
        & "$env:SystemRoot\System32\tar.exe" -xf $zip -C $work
        if ($LASTEXITCODE) { throw 'Cannot extract T3.' }
        $versions = Join-Path $HOME '.t3\runtime\versions'
        $runtime = Join-Path $versions '0.1.18'
        if (Test-Path $runtime) { throw 'Existing T3 runtime found without a launcher. Review before continuing.' }
        [void][IO.Directory]::CreateDirectory($versions)
        Move-Item -LiteralPath "$work\t3-0.1.18-win32-x64" -Destination $runtime
        & "$runtime\t3.exe" install
        if ($LASTEXITCODE) { throw 'Cannot install T3.' }
    }
    $userPath = [Environment]::GetEnvironmentVariable('Path','User')
    if (($userPath -split ';') -notcontains $bin) {
        [Environment]::SetEnvironmentVariable('Path',((@($userPath,$bin) -ne '') -join ';'),'User')
    }
    $taskName = "t3code-$env:USERDOMAIN-$env:USERNAME"
    if (!(Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue)) {
        & $t3 service install
        if ($LASTEXITCODE) { throw 'Cannot install T3 startup task.' }
    }
    Get-ScheduledTask -TaskName $taskName | Select-Object TaskName,State
    & $t3 service status
    if ($LASTEXITCODE) { throw 'Check T3 service status.' }
    Write-Host 'Approve the Windows prompt to add the limited T3 boot task. No password is stored.'
    $argsForBoot = '-NoProfile -ExecutionPolicy RemoteSigned -File "' + $PSScriptRoot + '\BootTask.ps1" -UserSid ' + $identity.User.Value
    $boot = Start-Process "$PSHOME\powershell.exe" -ArgumentList $argsForBoot -Verb RunAs -PassThru -Wait
    if ($boot.ExitCode) { throw 'Pre-login task failed. The T3 sign-in task is still installed.' }
    Write-Host 'Pre-login task registered. Verify remote access on the next boot before signing in.'
    Write-Host 'Open TailRemote from the tray and check its Tailscale address. Run t3 connect to link your account.'
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
