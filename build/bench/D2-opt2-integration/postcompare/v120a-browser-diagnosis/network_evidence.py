from pathlib import Path
import json
def read(p):return json.loads(p.read_text())
def network_evidence(trial):
 import json,subprocess,datetime
 a=read(trial/'priority-verdict.json')
 assert a['released'] and a['directory']==trial.name
 ps="""$ErrorActionPreference='Stop'
$from=[DateTimeOffset]::Parse('FROM_TIME').LocalDateTime
$until=[DateTimeOffset]::Parse('TO_TIME').LocalDateTime.AddSeconds(1)
$items=Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-WLAN-AutoConfig/Operational';StartTime=$from;EndTime=$until;Id=8001,8003} -ErrorAction SilentlyContinue -ErrorVariable queryErrors
if (@($queryErrors | Where-Object { $_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*' }).Count) { throw 'WLAN log read failed' }
[pscustomobject]@{events=@($items|Sort-Object TimeCreated|ForEach-Object{[pscustomobject]@{ts=$_.TimeCreated.ToString('yyyy-MM-ddTHH:mm:ss.ffffffK');id=$_.Id;record=$_.RecordId}})}|ConvertTo-Json -Depth 3 -Compress
""".replace('FROM_TIME',a['started']).replace('TO_TIME',a['ended'])
 events=json.loads(subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',ps],capture_output=True,check=True,timeout=45).stdout)['events']
 x=read(trial/'background-browser/end.json')['sample']['diag']
 net=[{k:e[k]for k in ('type','code','timeMs')} for e in x.get('network',[]) if e['code'].startswith('net::ERR_')]
 for e in net:
  e['relative_ms']=[round(e['timeMs']-datetime.datetime.fromisoformat(a['ts']).timestamp()*1000,3)for a in events]
 return dict(wlan=events,edge=net,failures=x.get('failures',[]))
