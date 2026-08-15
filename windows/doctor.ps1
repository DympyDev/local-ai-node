[CmdletBinding()]
param(
    [switch]$Json
)

$ErrorActionPreference = 'Stop'
$systemDisk = Get-Partition -DriveLetter ($env:SystemDrive).TrimEnd(':') | Get-Disk

try { $secureBoot = Confirm-SecureBootUEFI } catch { $secureBoot = $null }
try { $tpmPresent = (Get-Tpm).TpmPresent } catch { $tpmPresent = $null }
try {
    $bitLocker = (Get-BitLockerVolume -MountPoint $env:SystemDrive).ProtectionStatus.ToString()
} catch { $bitLocker = 'unknown' }

$powerKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
$fastStartupValue = (Get-ItemProperty -Path $powerKey -Name HiberbootEnabled -ErrorAction SilentlyContinue).HiberbootEnabled
$clockKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\TimeZoneInformation'
$utcValue = (Get-ItemProperty -Path $clockKey -Name RealTimeIsUniversal -ErrorAction SilentlyContinue).RealTimeIsUniversal

$result = [ordered]@{
    firmwareMode = if ($null -ne $secureBoot) { 'UEFI' } else { 'unknown' }
    secureBoot = $secureBoot
    tpmAvailable = $tpmPresent
    bitLocker = $bitLocker
    fastStartup = ($fastStartupValue -eq 1)
    utcHardwareClock = ($utcValue -eq 1)
    windowsDiskNumber = $systemDisk.Number
    windowsDiskName = $systemDisk.FriendlyName
    partitionStyle = $systemDisk.PartitionStyle.ToString()
}

if ($Json) {
    $result | ConvertTo-Json
} else {
    $result.GetEnumerator() | ForEach-Object {
        '{0,-22} {1}' -f $_.Key, $_.Value
    }
}
