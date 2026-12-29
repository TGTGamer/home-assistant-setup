# ------------------------------------------------------------------------------
# File: ha-config/desktop/windows/Monitor.ps1
# Project: home-assistant-setup
# Last modified: 2026-12-29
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

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
Add-Type -AssemblyName System.Net.Http
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class DesktopPrompt {
    [DllImport("wtsapi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    public static extern bool WTSSendMessage(IntPtr server, int session, string title,
      int titleLength, string message, int length, int style, int timeout, out int reply, bool wait);
}
'@
$protected = [IO.File]::ReadAllBytes("$PSScriptRoot\settings.bin")
$settings = [Text.Encoding]::UTF8.GetString([Security.Cryptography.ProtectedData]::Unprotect($protected,$null,'LocalMachine')) | ConvertFrom-Json
$hmac = [Security.Cryptography.HMACSHA256]::new()
$hmac.Key = [byte[]]@(for ($i=0; $i -lt 64; $i+=2) { [Convert]::ToByte($settings.key.Substring($i,2),16) })
function Get-DesktopProof([string]$Text) {
    return [BitConverter]::ToString($hmac.ComputeHash([Text.Encoding]::ASCII.GetBytes($Text))).Replace('-','').ToLowerInvariant()
}
function Confirm-DesktopPower([string]$Operation) {
    $sessions = @(Get-Process -Name explorer -ErrorAction SilentlyContinue | Select-Object -ExpandProperty SessionId -Unique)
    if (!$sessions.Count) {
        if ((Get-CimInstance Win32_ComputerSystem).UserName) { return $false }
        return -not (Get-CimInstance Win32_LogonSession -Filter 'LogonType=2 OR LogonType=10' | Where-Object { Get-CimAssociatedInstance -InputObject $_ -ResultClassName Win32_UserAccount })
    }
    foreach ($session in $sessions) {
        $response = 0
        $title = 'Home Assistant'
        $text = "Allow remote $Operation now? Save your work before choosing Yes."
        $ok = [DesktopPrompt]::WTSSendMessage([IntPtr]::Zero,$session,$title,$title.Length*2,$text,$text.Length*2,0x134,40,[ref]$response,$true)
        if (!$ok -or $response -ne 6) { return $false }
    }
    return $true
}
$handler = [Net.Http.HttpClientHandler]::new()
$handler.UseProxy = $false
$handler.AllowAutoRedirect = $false
$http = [Net.Http.HttpClient]::new($handler)
$http.Timeout = [TimeSpan]::FromSeconds(5)
$bootTime = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime()
$boot = (Get-DesktopProof $bootTime.Ticks.ToString()).Substring(0,32)
$result = ''
while ($true) {
    try {
        $os = Get-CimInstance Win32_OperatingSystem
        $disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$env:SystemDrive'"
        $stats = @{
            uptime=[long]([DateTime]::UtcNow-$bootTime).TotalSeconds
            cpu=[int](Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'").PercentProcessorTime
            ram=[Math]::Round(100*(1-$os.FreePhysicalMemory/$os.TotalVisibleMemorySize),1)
            disk=[Math]::Round(100*(1-$disk.FreeSpace/$disk.Size),1)
            free=[Math]::Round($disk.FreeSpace/1e9,1)
        }
        $net = Get-CimInstance Win32_PerfFormattedData_Tcpip_NetworkInterface -ErrorAction SilentlyContinue
        if ($net) {
            $stats.rx=[int](($net|Measure-Object BytesReceivedPersec -Sum).Sum/1000)
            $stats.tx=[int](($net|Measure-Object BytesSentPersec -Sum).Sum/1000)
        }
        $gpu="$env:SystemRoot\System32\nvidia-smi.exe"
        if (Test-Path $gpu) {
            $data = & $gpu --query-gpu=utilization.gpu,temperature.gpu,power.draw --format=csv,noheader,nounits | Select-Object -First 1
            if ($data) {
                $fields=$data.Split(',')
                for ($i=0;$i -lt 3;$i++) {
                    if ($fields[$i] -match '^\s*[0-9.]+\s*$') { $stats[@('gpu','gpu_temp','gpu_power')[$i]]=[double]$fields[$i] }
                }
            }
        }
        $nonce=[guid]::NewGuid().ToString('N')
        $body=@{boot=$boot;time=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds();nonce=$nonce;metrics=$stats;active=[bool](Get-Process -Name explorer -ErrorAction SilentlyContinue);result=$result}|ConvertTo-Json -Compress
        $request=[Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::Post,$settings.endpoint)
        $request.Content=[Net.Http.StringContent]::new($body)
        $request.Headers.Add('X-PC',[string]$settings.client)
        $request.Headers.Add('X-Proof',(Get-DesktopProof "poll:$body"))
        $reply=$http.SendAsync($request).GetAwaiter().GetResult()
        try {
            $answer=$reply.Content.ReadAsStringAsync().GetAwaiter().GetResult()
            $action,$proof=$answer.Split(':',2)
            if (!$reply.IsSuccessStatusCode -or $proof -cne (Get-DesktopProof "reply:${nonce}:$action")) { throw 'Check-in failed' }
        } finally { $reply.Dispose(); $request.Dispose() }
        $result=''
        if ($action -in 'shutdown','restart','cachyos') {
            $result='failed'
            if (!(Confirm-DesktopPower $action)) { $result='cancelled' }
            else {
                $flag = if ($action -eq 'shutdown') { '/s' } else { '/r' }
                & "$env:SystemRoot\System32\shutdown.exe" $flag /t 0
                if (!$LASTEXITCODE) { $result='accepted' }
            }
        }
    } catch { Write-Warning $_.Exception.Message }
    Start-Sleep -Seconds 15
}
