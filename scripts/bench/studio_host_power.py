"""Read Windows sleep/resume events for the interval of a native Studio experiment."""
import json
from pathlib import Path
import subprocess


def collect(begin_ns, end_ns):
    if not 0 < begin_ns <= end_ns:
        raise ValueError("Invalid observation interval")
    command = """
$ErrorActionPreference='Stop'
[void](Get-WinEvent -ListLog System)
$lo=[DateTimeOffset]::FromUnixTimeMilliseconds(BEGIN_MS).LocalDateTime
$hi=[DateTimeOffset]::FromUnixTimeMilliseconds(END_MS).LocalDateTime
$output=@()
foreach($f in @(@{ProviderName='Microsoft-Windows-Kernel-Power'; Id=42},
                 @{ProviderName='Microsoft-Windows-Power-Troubleshooter'; Id=1})) {
  $f.LogName='System'
  $f.StartTime=$lo
  $f.EndTime=$hi
  try {$events=@(Get-WinEvent -FilterHashtable $f -ErrorAction Stop)}
  catch {if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*') {throw}; $events=@()}
  foreach($event in $events) {
    $record=@{id=$event.Id;record=$event.RecordId;utc=$event.TimeCreated.ToUniversalTime().ToString('o')}
    foreach($data in ([xml]$event.ToXml()).Event.EventData.Data) {
      if($data.Name -in @('SleepTime','WakeTime','Reason')) {$record[$data.Name]=$data.'#text'}
    }
    $output+=$record
  }
}
ConvertTo-Json -InputObject $output -Compress
""".replace("BEGIN_MS", str(begin_ns//1_000_000)).replace("END_MS", str((end_ns+999_999)//1_000_000))
    ps = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([ps,"-NoProfile","-NonInteractive","-Command",command],
                            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20)
    if result.returncode:
        raise RuntimeError("Windows power event query failed")
    events = json.loads(result.stdout.decode("utf-8-sig"))
    if not isinstance(events,list):
        raise ValueError("Expected a Windows event list")
    return dict(verified=True,uninterrupted=not events,begin_unix_ns=begin_ns,end_unix_ns=end_ns,events=events)
