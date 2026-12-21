"""Run against either the actual reference or a candidate with no network calls."""
from pathlib import Path
import os,sys,runpy,types,http.client,time
R=Path(__file__).resolve().parent.relative_to(Path.cwd());S=Path('scripts/bench')
def test(root):
 sys.path.insert(0,str(S.resolve()))
 tools=root/'platform/semantic/internal/tool/builtin'
 m=(tools/'map_query.go').read_text();p=(tools/'plan_suggest.go').read_text()
 flags={'map_filters':'每次查询至少提供一个有效过滤条件'in m,'schema':'只使用这些顶层字段'in p and 'goal、summary、tasks'in p,'scope':'只修正机型时'in p and '保留安全约束'in p}
 f=root/'scripts/bench/common.py';old=(S/'common.py').read_text();new=f.read_text()
 print('tools',flags)
 source=(R/'active_read165.py').read_text().splitlines()
 cases='def targets(f,old,new):\n'+'\n'.join(source[42:82])+'\n return tests\n'
 ns={'types':types,'http':http};exec(compile(cases,'active_read165.py[tests]','exec'),ns)
 results=ns['targets'](f,old,new)
 assert all(flags.values())and len(results)==12
 return results
if __name__=='__main__': print(len(test(Path(sys.argv[1]))))
