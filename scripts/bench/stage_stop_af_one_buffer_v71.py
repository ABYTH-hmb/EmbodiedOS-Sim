"""One guest-local TCP change on the existing AF proxy hop. Original image and builds are immutable."""
import os,sys,tempfile,hashlib,subprocess,json,shutil
from pathlib import Path
import stage_stop_trace as old
import stage_stop_update_progress_v70 as previous
from stage_stop_trace import QIMG,DEBUGFS,SRC,read,sha,once
REV='stop-af-one-buffer-v71'
ORIG='10b56612dd6209388164e2056d746d979d4dda9dcfb498152af3bca29804d54a'
AF=Path(__file__).resolve().parents[2]/'build/ability-framework'
SOURCE='src/lifecyclemgr/lifecycle_mgr.cpp'

def patch(text):
    text='#include <unistd.h>\n#include <fcntl.h>\n#include <chrono>\n#include <netinet/tcp.h>\n'+text
    text=once(text,'    httplib::Client cli("localhost", hb->abilityPort);',r'''
    const auto stamp=[](){return std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();};
    const auto atProxy=stamp();
    std::string stopID;
    if (method=="post"sv && path=="api/task/start" && request.body.find("\"reason\"")!=std::string::npos) {
        try {
            auto msg=nlohmann::json::parse(request.body);
            const auto& input=msg.at("input");
            if (input.is_object() && input.size()==2 && input.at("reason").is_string()
                && input.at("invocation_id").is_string()){
                auto id=input.at("invocation_id").get<std::string>();
                if (id.starts_with("invocation-") && id.size()<128 &&
                    id.find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-_")==std::string::npos)
                    stopID=id;
            }
        } catch(const std::exception&) {} // Never modify original error handling.
    }
    std::int64_t socket_ns=0;
    int family=-1;
    int ndrc=-1;
    int sockets=0;
    int fast_read=-1;
    int fast_rc=-1;
    std::int64_t fast_at=0;
    httplib::Client cli("localhost", hb->abilityPort);
    if(!stopID.empty()){
        cli.set_tcp_nodelay(true);
        cli.set_hostname_addr_map({{"localhost","127.0.0.1"}});
        cli.set_socket_options([&](socket_t fd){
            ++sockets;
            socket_ns=stamp();
            sockaddr_storage addr{};socklen_t n=sizeof(addr);
            ndrc=::getsockname(fd,reinterpret_cast<sockaddr*>(&addr),&n);
            family=addr.ss_family;
            socklen_t length=sizeof(fast_read);
            fast_rc=::getsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&fast_read,&length);
            fast_at=stamp();
        });
    }
    // Keep the same HTTP request and response handling. Assemble just the
    // bounded local stop in the library's existing outgoing header buffer.
    int combined = 0;
    std::int64_t merged_ns=0;
    size_t copied=0;
    const bool combine=!stopID.empty() && !request.body.empty() && request.body.size()<=4096;
    if(combine){
        cli.set_header_writer([&](httplib::Stream& out,httplib::Headers& headers)->ssize_t{
            auto length=headers.find("Content-Length");
            if(combined!=0 || length==headers.end() || headers.count("Content-Length")!=1 ||
               length->second!="0" || headers.count("Transfer-Encoding")!=0)
                throw std::runtime_error("unexpected local framing");
            length->second=std::to_string(request.body.size());
            const auto prefix=httplib::detail::write_headers(out,headers);
            if(prefix<0)throw std::runtime_error("header buffer");
            const auto written=out.write(request.body.data(),request.body.size());
            if(written<0 || size_t(written)!=request.body.size())throw std::runtime_error("body buffer");
            ++combined;
            copied=size_t(written);
            merged_ns=stamp();
            return prefix+written;
        });
    }
    const auto atForward=stamp();''')
    text=once(text,'res = cli.Post(\'/\' + path, request.body, request.get_header_value("Content-Type"));','res = cli.Post(\'/\' + path, combine ? std::string{} : request.body, request.get_header_value("Content-Type"));')
    return once(text,'    if (!res) { throw std::runtime_error("connect to subability failed"',r'''    if (!stopID.empty()) {
        const auto atReply=stamp();
        try {
            const auto row=nlohmann::json{{"Part","afForward"},{"ID",stopID},{"value",family},{"numeric",1},{"rc",ndrc},
                {"bodySize",request.body.size()},{"copied",copied},{"combined",combined},{"attempts",sockets},{"noDelay",fast_read},{"noDelayRC",fast_rc},{"At",{{"buffered",merged_ns},{"optionRead",fast_at},{"enter",atProxy},{"forward",atForward},{"socketReady",socket_ns},{"reply",atReply}}}}.dump()+"\n";
            const int out=::open("/tmp/embodied-ability-stop-trace.jsonl",O_CLOEXEC|O_WRONLY|O_APPEND|O_CREAT|O_NOFOLLOW,0600);
            if(out>=0){auto written=::write(out,row.data(),row.size());(void)written;::close(out);}
        } catch(const std::exception&){}
    }
    if (!res) { throw std::runtime_error("connect to subability failed"''')

def build(work,folder):
    folder.mkdir(parents=True,exist_ok=False)
    archive=work.parent/'D2-AF-transport-evidence-r1'
    orig=AF/SOURCE
    m=read(archive/'stage-output/manifest.json')
    assert m['source'][SOURCE]==sha(orig)
    edited=folder/'patched'/SOURCE
    edited.parent.mkdir(parents=True)
    edited.write_text(patch(orig.read_text()))
    m['patched'][SOURCE]=sha(edited)
    (folder/'manifest.json').write_text(json.dumps(m))
    recipe=(archive/'stage-src/af_only_build.py').read_text()
    recipe=once(recipe,'return p.resolve().is_relative_to(b.resolve())','return b.resolve() in p.resolve().parents')
    recipe=once(recipe,"(D/'stage-output/af-input-packages.sha256')","(S/'af-input-packages.sha256')")
    with tempfile.TemporaryDirectory(prefix='native-af-')as tmp:
        r=dict(__name__='native_af',__file__=str(archive/'stage-src/af_only_build.py'))
        exec(compile(recipe,'private_recipe','exec'),r)
        r.update(S=folder,W=Path(tmp)/'checked')
        assert r['A']==AF
        r['startup']()
        r['build']()
    meta=read(folder/'af-build.json')
    assert meta['control_sha']==ORIG and meta['control_tu_matches'] and meta['traced_sha']==sha(folder/'AbilityFramework-trace-only.elf')
    assert (folder/'af-input-packages.sha256').read_bytes()==(archive/'stage-output/af-input-packages.sha256').read_bytes()
    print('Original binary exactly reproduced. New ELF',meta['traced_sha'],flush=True)

def verify(work,group,parent):
    assert group=='joint'
    dest=work.resolve()/'ce-validation'/REV/group
    seal=read(dest/'seal.json')
    image=dest/'seed.img'
    atomic=parent
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    name='AbilityFramework'
    assert atomic==read(dest.parents[1]/old.ATOMIC_REV/group/'seal.json')
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['af_buffer_parent'] and atomic['top_sha256']==seal['pair_parent']
    assert seal['pair_builder']==sha(Path(__file__)) and seal['pair_revision']==REV
    assert sha(image)==seal['top_sha256'] and image.stat().st_ino==seal['image_inode'] and str(image)==seal['image']
    assert seal['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert len(seal['chain'])==len(parent['chain'])==2 and seal['chain'][-1]['format']=='raw' and Path(seal['chain'][-1]['filename']).resolve()==Path(parent['chain'][-1]['filename']).resolve()
    change=dict(before=parent['modules'][name]['after'],after=sha(dest.parent/'af/AbilityFramework-trace-only.elf'))
    assert change['before']!=change['after']
    for k in ('modules','stop_modules','measurement_modules'):
        assert seal[k]==dict(parent[k],**{name:change})
    for k in parent.keys()-{'pair_revision','pair_builder','image','image_inode','bytes_allocated','chain','top_sha256','modules','stop_modules','measurement_modules'}:
        assert parent[k]==seal[k]
    return seal


def stage(work,group):
    sys.path.insert(0,str(SRC))
    from prepare import BUNDLE
    from measurement_kernel import inode_reader_kernel
    q=work.resolve()/'ce-validation'
    atomic=read(q/old.ATOMIC_REV/group/'seal.json')
    inode_reader_kernel(work.resolve(),group,atomic,atomic['control_kernel'])
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    assert sha(base)==parent['top_sha256']
    dest=q/REV/group
    dest.mkdir(exist_ok=False)
    image=dest/'seed.img'
    root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    name='AbilityFramework'
    new=dest.parent/'af/AbilityFramework-trace-only.elf'
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(cmd,write=False):
            args=[DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw]
            return subprocess.run(args,capture_output=True,check=True).stdout
        for path in [root.split('/python/venv/')[0]+'/bin/AbilityFramework']:
            before=hashlib.sha256(debug("cat "+path)).hexdigest()
            assert before==parent['modules'][name]['after']==sha(q/'stop-af-eager-v64/af/AbilityFramework-trace-only.elf')
            debug("rm "+path,True)
            debug("write "+str(new)+" "+path,True)
            debug("set_inode_field "+path+" mode 0100755",True)
            assert b"0755" in debug("stat "+path) and debug("cat "+path)==new.read_bytes()
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","raw","-b",Path(parent["chain"][-1]["filename"]).resolve(),image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,af_buffer_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


