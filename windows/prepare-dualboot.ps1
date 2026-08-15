[CmdletBinding()]
param(
    [switch]$SetUtcClock
)

$ErrorActionPreference = 'Stop'

Write-Host 'Local AI Node - Windows dual-boot preparation'
Write-Host 'This script never modifies partitions, BitLocker, Secure Boot, or TPM.'

$systemDisk = Get-Partition -DriveLetter ($env:SystemDrive).TrimEnd(':') | Get-Disk
Write-Host "Windows disk: $($systemDisk.FriendlyName) (#$($systemDisk.Number))"
Write-Host "Partition style: $($systemDisk.PartitionStyle)"

try {
    $secureBoot = Confirm-SecureBootUEFI
    Write-Host "Secure Boot: $(if ($secureBoot) { 'enabled' } else { 'disabled' })"
} catch {
    Write-Host 'Secure Boot: unavailable or system is not booted in UEFI mode'
}

try {
    $tpm = Get-Tpm
    Write-Host "TPM: $(if ($tpm.TpmPresent) { 'available' } else { 'not detected' })"
} catch {
    Write-Host 'TPM: unable to query'
}

try {
    $bitLocker = Get-BitLockerVolume -MountPoint $env:SystemDrive
    Write-Host "BitLocker: $($bitLocker.ProtectionStatus)"
    Write-Host 'Ensure the BitLocker recovery key is backed up outside this machine.'
} catch {
    Write-Host 'BitLocker: unable to query (the cmdlet may not be available)'
}

$powerKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
$fastStartup = (Get-ItemProperty -Path $powerKey -Name HiberbootEnabled -ErrorAction SilentlyContinue).HiberbootEnabled
Write-Host "Fast Startup: $(if ($fastStartup -eq 1) { 'enabled' } else { 'disabled or unavailable' })"

if ($SetUtcClock) {
    $clockKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\TimeZoneInformation'
    New-ItemProperty -Path $clockKey -Name RealTimeIsUniversal -PropertyType DWord -Value 1 -Force | Out-Null
    Write-Host 'Hardware clock policy: UTC enabled (RealTimeIsUniversal=1)'
} else {
    Write-Host 'Hardware clock policy: unchanged (use -SetUtcClock to opt in)'
}

Write-Host 'Preparation checks complete. Install Ubuntu only on the second physical drive.'
