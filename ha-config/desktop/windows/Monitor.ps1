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
    [StructLayout(LayoutKind.Sequential)]
    struct Session {
        public int Id;
        public IntPtr Station;
        public int State;
    }
    // WTSINFOEXW contains a DWORD and an 8-byte aligned union on Windows x64.
    [StructLayout(LayoutKind.Explicit)]
    struct InfoHeader {
        [FieldOffset(0)] public int Level;
        [FieldOffset(8)] public int Id;
        [FieldOffset(12)] public int State;
        [FieldOffset(16)] public int Flags;
        // WTSINFOEX_LEVEL1_W on x64, including the 8-byte union offset.
        [FieldOffset(168)] public long Logon;
        [FieldOffset(192)] public long LastInput;
    }
    [DllImport("wtsapi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool WTSEnumerateSessions(IntPtr server, int reserved, int version,
        out IntPtr sessions, out int count);
    [DllImport("wtsapi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool WTSQuerySessionInformation(IntPtr server, int id, int field,
        out IntPtr info, out int size);
    [DllImport("wtsapi32.dll")]
    static extern void WTSFreeMemory(IntPtr memory);

    public static string ReadSession(out int id, out long logon, out long input) {
        logon = input = 0;
        id = -1;
        if (IntPtr.Size != 8) return "Unknown";
        IntPtr list;
        int count;
        if (!WTSEnumerateSessions(IntPtr.Zero, 0, 1, out list, out count)) return "Unknown";
        string result = "Signed out";
        try {
            if (count < 1) return "Unknown";
            for (int n = 0; n < count; n++) {
                IntPtr ptr = IntPtr.Add(list, n * Marshal.SizeOf(typeof(Session)));
                Session item = (Session)Marshal.PtrToStructure(ptr, typeof(Session));
                if (item.Id == 0 || item.State == 6) continue; // Services or listener
                IntPtr data;
                int size;
                if (!WTSQuerySessionInformation(IntPtr.Zero, item.Id, 5, out data, out size))
                    return "Unknown"; // WTSUserName
                try {
                    if (size < 2 || data == IntPtr.Zero) return "Unknown";
                    if (Marshal.ReadInt16(data) == 0) continue;
                } finally { WTSFreeMemory(data); }
                if (item.State == 4) return "Disconnected";
                if (item.State != 0 || id != -1) return "Unknown";
                id = item.Id;
                if (!WTSQuerySessionInformation(IntPtr.Zero, id, 25, out data, out size))
                    return "Unknown"; // WTSSessionInfoEx
                try {
                    if (size < Marshal.SizeOf(typeof(InfoHeader))) return "Unknown";
                    InfoHeader h = (InfoHeader)Marshal.PtrToStructure(data, typeof(InfoHeader));
                    if (h.Level != 1 || h.Id != id || h.State != 0) return "Unknown";
                    logon = h.Logon;
                    input = h.LastInput;
                    result = h.Flags == 0 ? "Locked" : h.Flags == 1 ? "Unlocked" : "Unknown";
                } finally { WTSFreeMemory(data); }
            }
            return result;
        } finally { WTSFreeMemory(list); }
    }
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
function Get-DesktopSession {
    $id = -1
    [long]$logon = 0
    [long]$lastInput = 0
    try { $state = [DesktopPrompt]::ReadSession([ref]$id,[ref]$logon,[ref]$lastInput) }
    catch { $state = 'Unknown' }
    return @{State=$state; Id=$id; Logon=$logon; LastInput=$lastInput}
}
function Get-PromptDecision($Ok, $Response, $Elapsed) {
    if (!$Ok) { return 'blocked' }
    if ($Response -ne 32000) { return 'cancelled' }
    if ($Elapsed -lt 59 -or $Elapsed -gt 70) { return 'blocked' }
    return 'approved'
}
function Request-DesktopApproval([int]$Id, [string]$Operation) {
    $response = 0
    $label = @{shutdown='shut down';restart='restart';cachyos='restart into CachyOS'}[$Operation]
    $title = "Home Assistant - $env:COMPUTERNAME"
    $text = "This PC will $label in 60 seconds. To cancel, click OK or use the keyboard or mouse. No response is needed to proceed."
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $ok = [DesktopPrompt]::WTSSendMessage([IntPtr]::Zero,$Id,$title,$title.Length*2,$text,$text.Length*2,0x30,60,[ref]$response,$true)
    return Get-PromptDecision $ok $response $timer.Elapsed.TotalSeconds
}
function Confirm-DesktopPower([string]$Operation) {
    if ($Operation -notin 'shutdown','restart','cachyos') { return 'blocked' }
    $before = Get-DesktopSession
    switch ($before.State) {
        'Signed out' { break }
        'Locked' { break }
        'Unlocked' {
            if ($before.LastInput -le 0 -or $before.Logon -le 0) { return 'blocked' }
            $answer = Request-DesktopApproval $before.Id $Operation
            if ($answer -ne 'approved') { return $answer }
            break
        }
        default { return 'blocked' }
    }
    $after = Get-DesktopSession
    if ($before.State -ne $after.State -or $before.Id -ne $after.Id -or $before.Logon -ne $after.Logon) { return 'blocked' }
    if ($before.LastInput -ne $after.LastInput) { return 'cancelled' }
    return 'approved'
}
$handler = [Net.Http.HttpClientHandler]::new()
$handler.UseProxy = $false
$handler.AllowAutoRedirect = $false
$http = [Net.Http.HttpClient]::new($handler)
$http.Timeout = [TimeSpan]::FromSeconds(5)
function Test-Sunshine {
    try {
        $info = $http.GetStringAsync('http://127.0.0.1:47989/serverinfo').GetAwaiter().GetResult()
        return $info.Contains('SUNSHINE_SERVER_')
    } catch { return $false }
}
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
        $session = Get-DesktopSession
        $body=@{sunshine=(Test-Sunshine);boot=$boot;time=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds();nonce=$nonce;metrics=$stats;active=($session.State -eq 'Unlocked');session=$session.State;result=$result}|ConvertTo-Json -Compress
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
        if ($action -in 'shutdown','restart' -or ($action -eq 'cachyos' -and $settings.client -eq 'windows')) {
            $result='failed'
            $decision = Confirm-DesktopPower $action
            if ($decision -ne 'approved') { $result=$decision }
            else {
                $flag = if ($action -eq 'shutdown') { '/s' } else { '/r' }
                & "$env:SystemRoot\System32\shutdown.exe" $flag /t 0
                if (!$LASTEXITCODE) { $result='accepted' }
            }
        }
    } catch { Write-Warning $_.Exception.Message }
    Start-Sleep -Seconds 15
}
