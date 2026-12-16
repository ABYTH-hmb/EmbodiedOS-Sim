"""Native Studio client. Reuse only the socket that returned this execution's ID."""
import http.client
import json
import select
import time
import urllib.parse
import urllib.request
from common import SemanticClient, SemanticError, extract_execution_id


class ExecutionSessionClient(SemanticClient):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._last = None
        self._transfers = []
        self._serial = 0

    def close_execution_session(self):
        if self._last:
            self._last[1].close()
            self._last = None

    def req_json(self,base,method,path,data=None,*,auth=True,timeout=None,expected=(200,201,202)):
        start=method=="POST" and path.endswith("/skill-executions")
        stop=method=="POST" and path.startswith("/api/v1/robot-executions/") and path.endswith("/stop")
        if not (base==self.studio_url and auth and self.token and (start or stop)):
            return super().req_json(base,method,path,data,auth=auth,timeout=timeout,expected=expected)
        endpoint=urllib.parse.urlsplit(base)
        if endpoint.scheme!="http" or endpoint.hostname!="127.0.0.1" or endpoint.path:
            return super().req_json(base,method,path,data,auth=auth,timeout=timeout,expected=expected)
        ns=time.monotonic_ns
        record=dict(method="start" if start else "stop",enter=ns(),reused=False)
        self._transfers.append(record)
        limit=timeout or self.timeout
        conn=None
        eid=None if start else path.split("/")[-2]
        if stop and self._last and self._last[0]==eid:
            _,candidate,serial=self._last
            sock=candidate.sock
            # No request has been issued yet. A closed idle socket cannot be reused.
            if sock is not None and not select.select([sock],[],[],0)[0]:
                self._last=None
                conn=candidate
                record.update(reused=True,serial=serial)
        self.close_execution_session()
        if conn is None:
            self._serial+=1
            conn=http.client.HTTPConnection(endpoint.hostname,endpoint.port,timeout=limit)
            record["serial"]=self._serial
        try:
            body=json.dumps(data,ensure_ascii=False).encode("utf-8")
            headers={"Accept":"application/json","Content-Type":"application/json",
                     "Authorization":f"Bearer {self.token}","User-Agent":"Python-urllib/"+urllib.request.__version__}
            if not record["reused"]:
                record["connect"]=ns()
                conn.connect()
            record["ready"]=ns()
            conn.sock.settimeout(limit)
            record["port"]=conn.sock.getsockname()[1]
            # Once request() is entered there is no retry, including on a lost reply.
            conn.request(method,path,body,headers)
            record["sent"]=ns()
            with conn.getresponse() as res:
                record["headers"]=ns()
                raw=res.read().decode("utf-8")
                record.update(received=ns(),status=res.status,will_close=res.will_close)
                if res.status not in expected:
                    raise SemanticError(f"native Studio {method} returned HTTP {res.status}")
                parsed=json.loads(raw) if raw.strip() else {}
                if start and res.status in (200,201,202):
                    eid=extract_execution_id(parsed)
                    if eid and not res.will_close and conn.sock is not None:
                        self._last=(eid,conn,record["serial"])
                record["execution"]=eid
                return res.status,parsed
        except (OSError,http.client.HTTPException) as exc:
            record["error"]=type(exc).__name__
            raise SemanticError("uncertain Studio request, do not replay") from exc
        finally:
            if not self._last or self._last[1] is not conn:
                conn.close()
            record["finished"]=ns()

    def execution_receipt(self):
        self.close_execution_session()
        stops=[r for r in self._transfers if r["method"]=="stop"]
        starts=[r for r in self._transfers if r["method"]=="start"]
        used=False
        if len(stops)==1 and len(starts)==3:
            a,z=starts[-1],stops[0]
            used=bool(z["reused"] and z.get("execution") and not a.get("will_close")
                      and all(a.get(k)==z.get(k) for k in ("execution","serial","port"))
                      and a["finished"]<z["enter"]<=z["ready"]<=z["sent"]<=z["headers"]<=z["received"]<=z["finished"])
        return dict(verified=used,requests=self._transfers)
