"""Hold real one-MiB best-effort buffer leases until a foreground observation ends."""
import errno
import fcntl
import json
import os
import subprocess
import sys
import time
from contextlib import ExitStack
from urllib.parse import urlencode

from r1pro_abilities.managed_sensor import (ABI_VERSION, ADD_SEALS, ATTACH, BUF_ATTACH, BUF_DESTROY,
                                           BUF_DETACH, BUF_IMPORT, BUF_QUERY, FRAME_SEALS, IMPORT, STATUS, release)

MIB=1024*1024
BE_CLASS=3


def run(endpoint,reuse_pending=False):
    image=b"\xa5"*MIB
    opened=[]
    closed=[]
    attempts=rejects=staged=0
    first_reject_ns=None
    owner=os.getpid()
    def progress(phase,**extra):
        payload=dict(phase=phase,owner_pid=owner,unit_bytes=MIB,task_class=BE_CLASS,attempts=attempts,
                     edquot=rejects,acquired=len(opened),released=len(closed),held_bytes=(len(opened)-len(closed))*MIB,
                     handles=[r["handle"] for r in opened],first_reject_ns=first_reject_ns,guest_ns=time.monotonic_ns(),
                     staged_frames=staged,reuse_pending=reuse_pending,**extra)
        response=subprocess.run(["wget","-q","-O","-",endpoint+"?"+urlencode({"sample":json.dumps(payload,separators=(",",":"))})],
                                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10,check=True)
        return response.stdout.strip()
    try:
        with ExitStack() as held:
            dev=os.open("/dev/embodied",os.O_RDWR | os.O_CLOEXEC)
            held.callback(os.close,dev)
            def destroy(handle):
                release(dev,BUF_DESTROY,handle)
                closed.append(handle)
            next_poll=time.monotonic()
            with ExitStack() as pending:
                frame=None
                while True:
                    attempts+=1
                    if frame is None:
                        fd=os.memfd_create("s4-be-burst",os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
                        frame=pending.enter_context(os.fdopen(fd,"wb"))
                        frame.write(image)
                        frame.flush()
                        fcntl.fcntl(fd,ADD_SEALS,FRAME_SEALS)
                        staged+=1
                    buf=bytearray(IMPORT.pack(ABI_VERSION,IMPORT.size,BE_CLASS,0,frame.fileno(),0,MIB,0))
                    try:
                        fcntl.ioctl(dev,BUF_IMPORT,buf)
                    except OSError as exc:
                        if exc.errno!=errno.EDQUOT:raise
                        rejects+=1
                        if first_reject_ns is None:first_reject_ns=time.monotonic_ns()
                        if not reuse_pending:
                            pending.close()
                            frame=None
                    else:
                        handle=IMPORT.unpack(buf)[-1]
                        held.callback(destroy,handle)
                        ref=bytearray(ATTACH.pack(handle,0))
                        fcntl.ioctl(dev,BUF_ATTACH,ref)
                        lease=ATTACH.unpack(ref)[-1]
                        held.callback(release,dev,BUF_DETACH,lease)
                        query=bytearray(STATUS.pack(ABI_VERSION,STATUS.size,0,0,handle,0,0,0))
                        fcntl.ioctl(dev,BUF_QUERY,query)
                        _,_,cls,_,seen,capacity,used,limit=STATUS.unpack(query)
                        if (cls,seen,capacity)!=(BE_CLASS,handle,MIB) or used>limit or limit>16*MIB:
                            raise RuntimeError("Buffer admission inconsistent with the advertised kernel quota")
                        opened.append(dict(handle=handle,lease=lease,capacity=capacity,class_used=used,
                                           class_limit=limit,acquired_ns=time.monotonic_ns(),source_number=staged))
                        pending.close()
                        frame=None
                    if time.monotonic()>=next_poll:
                        reply=progress("holding")
                        if reply==b"stop":break
                        if reply!=b"go":raise RuntimeError("Unrecognized controller acknowledgement")
                        next_poll=time.monotonic()+1
                    time.sleep(.02)
        if sorted(closed)!=sorted(r["handle"] for r in opened):
            raise RuntimeError("Unbalanced retained handles")
        progress("released",objects=opened,closed=closed)
    except Exception as exc:
        try:progress("error",error_type=type(exc).__name__,error_errno=getattr(exc,"errno",None))
        finally:raise

if __name__=="__main__":
    run(sys.argv[1],reuse_pending="--retry-pending" in sys.argv[2:])
