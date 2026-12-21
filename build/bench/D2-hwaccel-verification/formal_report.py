"""Refresh only the formal design coverage section from completed results and phase receipts."""
from pathlib import Path
from cohort_coverage import reconnect_batches, injected_executions
import json
import statistics
import subprocess
import sys
work=Path(__file__).parent
base=Path("build/bench")
doc=next(Path("experiments/d2-history/实验记录").glob("D2_StarryOS*.md"))
tags=[("原生 Linux","L0-formal","L0-S3-pairs"),("Opt1，3 秒","D2-opt1-formal","D2-opt1-formal-pairs"),("Fair，3 秒","D2-fair-formal","D2-fair-formal-pairs")]
def read(p):return json.loads(p.read_text())
def link(p):return f"[记录](../../../{p})"
def number(v,digits=2):return "缺测" if v is None else f"{v:.{digits}f}"
def totals(values):return f"{sum(x['ok'] for x in values)}/{sum(x['n'] for x in values)}"
marker="## 按设计稿轮数复核"
following="## 六项实验的实测记录"
lines=[marker,"","原脚本六类功能试验与按设计稿重复采样分别计数。下表只汇总已写入结果文件并能核对测试条件的数据。空白指标不记作零。正式强干扰的被测程序使用原脚本的空载入口，外层在同一操作系统产生干扰并保存并发活动记录，防止从宿主和客户机重复施压。","",
       "进度分母按本次基线采集清单计数。Linux 与 Fair 各有 23 个工况单元，分别为能力与导航 4 项、搬运 4 项、视觉 6 项、并发 2 项、运动控制 3 项、异常与恢复 4 项。单元采满表示已取得计划试次数，动作是否成功另按原始结果判断。Opt1 增加空载与强干扰两项内核过期帧检查，分母为 25。独立单箱的自然语言重复试次另表统计。设计稿还规定了完整优化组、逐项关闭机制的对照、同规格系统对比和统计检验，23 项进度不承担这些验收结论。[采集清单](../../../build/bench/D2-hwaccel-verification/cohort_coverage.py)","",
       "搬运中的连续两箱通过 Studio 会话接口发出设计原句，DeepSeek Flash 返回方案后由脚本审批，平台随后执行空载导航、双臂抓箱、携箱导航和放置。端到端计时从创建会话前开始，到观测到工作流终态或本轮观测结束为止。成功箱还需核对物理轨迹。固定参数四步搬运走技能接口，单独计算。[自然语言测量实现](../../../scripts/bench/exp_a_latency.py)","",
       "| 平台 | 实验与工况 | 已取得的指标 | 原始记录 |","|---|---|---|---|"]
ability_rows=[]
transfer_rows=[]
load_cost_rows=[]
speech_rows=[]
for name,tag,pairtag in tags:
    d=base/tag
    def row(k,desc,src):lines.append(f"| {name} | {k} | {desc} | {link(src)} |")
    if d.exists():
        subprocess.run([sys.executable,str(work/"formal_summary.py"),tag],check=True,capture_output=True)
        summary=d/"summary.json";st=read(summary)
        from paired_load_cost import collect as paired_cost
        cost=paired_cost(d)
        if cost:
            changes=cost["mean_delta"]
            cells=" | ".join(number(changes[k]) for k in cost["fields"])
            load_cost_rows.append(f"| {name} | {cost['n']}/10 | {cost['median_time_ratio']:.2f} | {cells} | {link(d/'paired-load-cost.json')} |")

        for load,k in (("idle","空载"),("s4","同系统强干扰")):
            if load in st.get("A",{}):
                a=st["A"][load];ex=st.get("A_extra",{}).get(load,{})
                nav=a["submit_to_terminal_s"];motion=a["first_motion_s"]
                row("A 原子能力与导航，"+k,f"四项能力成功 {totals(list(a['abilities'].values()))}，另三项成功 {totals(list(ex.values())) if ex else '待测'}，导航成功 {a['nav_ok']}/{a['nav_n']}。导航提交至终态 P50/P99 为 {number(nav.get('p50'))}/{number(nav.get('p99'))} 秒，首动为 {number(motion.get('p50'))}/{number(motion.get('p99'))} 秒",summary)
                for ability,metrics in list(a["abilities"].items())+list(ex.items()):
                    ability_rows.append(f"| {name} | {k} | {ability.rsplit('.',1)[-1]} | {metrics['ok']}/{metrics['n']} | {number(metrics.get('p50_s'))} | {number(metrics.get('p99_s'))} | {link(summary)} |")
            if load in st.get("B",{}):
                b=st["B"][load];row("B 四步固定搬运，"+k,f"严格成功 {b['strict_success']}/{b['n']}，计划 10 轮，阶段完成率 {b['gc']:.3f}，按已提交试次计时中位数 {number(b['median_wct_s'])} 秒。完成四步 {b['n_completed']} 轮，其时间中位数 {number(b['completed_median_wct_s'])} 秒，水平误差中位数/最大值 {number(b['median_xy_mm'])}/{number(b['max_completed_xy_mm'])} 毫米，样本标准差 {number(b['completed_xy_std_mm'])} 毫米。含失败试次的 SPL 均值 {b['mean_spl']:.3f}",summary)
                values=b["completed_step_times"]
                def stage_time(key):
                    if key not in values:return "缺测"
                    return f"{number(values[key]['p50_s'])}（{values[key]['n']}）"
                transfer_rows.append(f"| {name} | {k} | {stage_time('source-navigation')} | {stage_time('grasp')} | {stage_time('carry-navigation')} | {stage_time('place')} | {number(b['completed_median_wct_s'])} | {link(summary)} |")
            if load in st.get("D",{}):
                v=st["D"][load];row("D 能力框架并发，"+("脚本加压" if load=="s4" else k),f"成功 {v['ok']}/{v['n']}，在截止期前成功 {v['on_time']}/{v['n']}，第 99 百分位 {number(v['p99_ms'])} 毫秒",summary)
            if load in st.get("E",{}):
                e=st["E"][load];row("E 运动控制，"+k,f"导航与关节动作均成功 {e['ok']}/{e['n']}，导航误差中位数 {number(e['nav_xy_mm'],5)} 毫米，加加速度均方根中位数 {number(e['rms_jerk_mps3'])} 米/秒³",summary)
                mf=d/("exp_e" if load=="idle" else "exp_e_resident")/"physical-motion-window.json"
                if mf.is_file():
                    seg=read(mf)
                    if seg.get("measured"):
                        med=seg["medians"]
                        row("E 底盘实际移动区间，"+k,f"取 {seg['measured']}/{seg['submitted']} 条轨迹，起步前、行驶中、到达后时间中位数分别为 {number(med['before_motion_s'])}、{number(med['motion_window_s'])}、{number(med['after_arrival_s'])} 秒。行驶段加加速度均方根中位数 {number(med['moving_jerk'])} 米/秒³",mf)
            for phase,title in [("source-navigation","空载取货导航"),("carry-navigation","携箱导航")]:
                v=st.get("E_navigation",{}).get(load,{}).get(phase)
                if v:
                    row("E "+title+"，"+k,f"核对 {v['n']} 段完整轨迹，从提交至终态中位数 {number(v['wall_p50_s'])} 秒，底盘终点误差 {number(v['endpoint_p50_mm'],4)} 毫米，整段加加速度均方根 {number(v['jerk_p50'])} 米/秒³，双侧接触采样比例中位数 {v['contact_fraction_p50']:.3f}，最长相邻采样间隔 {number(v['max_gap_ms'])} 毫秒",summary)
        for direct in [d/"exp_d_resident_direct/result.json",d/"exp_d_resident_direct-r2/result.json"]:
            if direct.is_file():
                workloads=read(direct)["platform"]
                intervals=direct.with_name("round-bootstrap.json")
                if not intervals.exists() and all("samples" in x and x["samples"] for x in workloads.values()):
                    subprocess.run([sys.executable,str(work/"round_stats.py"),str(direct)],check=True,capture_output=True)
                boot=read(intervals) if intervals.is_file() else {}
                for cond,title in [("idle","空载"),("s4","同系统强干扰")]:
                    if direct.parent.name.endswith("-r2") and cond=="idle":continue
                    if direct.parent.name.endswith("-r2"):title+="，独立复测"
                    rec=workloads.get(cond,{})
                    samples=rec.get("samples",[])
                    valid=cond=="idle" or rec.get("interference_receipt",{}).get("verified")
                    if samples:
                        ok=sum(x["ok"] for x in samples)
                        on_time=sum(x["ok"] and not x["deadline_miss"] for x in samples)
                        counts=[]
                        for label in dict.fromkeys(x["label"] for x in samples):
                            part=[x for x in samples if x["label"]==label]
                            counts.append(f"{label.split('.')[-1]}（{part[0]['budget_ms']:.0f} 毫秒）{sum(x['ok'] and not x['deadline_miss'] for x in part)}/{len(part)}")
                        estimate=boot.get(cond,{}).get("p99_ci95_ms")
                        interval=f" 整轮重采样的 95% 区间为 {number(estimate[0])}–{number(estimate[1])} 毫秒。" if estimate else ""
                        row("D 同系统三类并发，"+title,f"成功 {ok}/{len(samples)}，按期 {on_time}/{len(samples)}，P99 为 {number(rec['t_ability_ms'].get('p99'))} 毫秒。"+interval+" 分项按期为 "+"、".join(counts)+"。"+("工况已核验。" if valid else "缺少完整的同期干扰证据。"),direct)
                    else:
                        row("D 同系统三类并发，"+title,"未取得可计算的调用样本，详见试次回执。",direct)
        for key in ["exp_c","exp_c_resident_load"]:
            if key in st:
                c=st[key]
                desc=f"取帧并定位 {c['vision_ok']}/{c['vision_n']}，采集至定位 P50/P99 为 {number(c['p2a'].get('p50'))}/{number(c['p2a'].get('p99'))} 秒。"
                pipeline=read(d/key/"result.json").get("vision_pipeline",{})
                good=[r for r in pipeline.get("samples",[]) if r.get("ok") and r.get("aoi_s") is not None]
                if good:
                    cap=sum(r.get("aoi_clock_source")=="capture_timestamp" for r in good)
                    aoi=pipeline.get("aoi_s",{})
                    desc+=f" 定位结束时图像年龄的 P50/P99 是 {number(aoi.get('p50'))}/{number(aoi.get('p99'))} 秒，超过 1.5 秒 {sum(r['aoi_s']>1.5 for r in good)}/{len(good)}。"
                    desc+=f" 有直接取帧时间戳证据 {cap}/{len(good)}，其余为脚本以快照时间及采集耗时或整段时间估计。"
                for g,v in c["gates"].items():desc+=f" {g} 门控条件下，过期动作并产生位移 {v['observed_stale_motion']}/{v['n']}。"
                row("C 视觉新鲜度"+(("，同系统强干扰" if c["load_verified"] else "，干扰证据不足") if "resident" in key else "，空载"),desc,d/key/"result.json")
        wrist=d/"exp_e_single_wrist_s4/result.json"
        if wrist.is_file():
            recorded=read(wrist)["rows"]
            applied=[v for v in recorded if v.get("submitted") and v.get("measured_samples")]
            good=[v for v in applied if v.get("physical_success")]
            witness=wrist.parent.with_name(wrist.parent.name+"-background")/"result.json"
            pressure=read(witness) if witness.is_file() else {}
            load="负载已核验" if pressure.get("parallel_activity_observed") and pressure.get("last_heartbeat_age_s",1e6)<30 else "同期负载待核验"
            def med(key):
                v=[r[key] for r in applied if r.get(key) is not None]
                return number(statistics.median(v) if v else None,5)
            row("E 强干扰单关节连续定位",f"已记录 {len(recorded)}/30 轮，实际提交且有同场景轨迹 {len(applied)} 轮，物理达标 {len(good)} 轮。能力耗时中位数 {med('elapsed_s')} 秒，终点角误差中位数 {med('endpoint_absolute_error_rad')} 弧度，过冲中位数 {med('overshoot_rad')} 弧度。{load}。",wrist)
        if "F" in st:
            f=st["F"];row("F 空载停止、幂等及契约",f"观察到运动 {f['motion_started']}/{f['n']}，请求后滑移低于 5 毫米 {f['slip_under_5']}/{f['n']}，重复请求多执行 {f['duplicate_violations']} 次，非法输入被拦截 {f['illegal_rejected']}/{f['n']}",summary)
        if "F_loaded" in st:
            v=st["F_loaded"];row("F 携物导航中停止",f"实际发起准备 {v['n']} 轮，确认在携物移动中注入停止 {v['injected']} 轮；取得物理停止保持回执 {v['halt_confirmed']} 轮，请求至静止滑移低于 5 毫米 {v['strict']} 轮，滑移中位数 {number(v['median_request_slip_mm'])} 毫米。物理轨迹首次确认保持后至静止低于 5 毫米 {v['posthold_under_5']}/{v['hold_drift_n']}，最大 {number(v['max_sampled_hold_slip_mm'],5)} 毫米",summary)
            if v.get("physical_drift_n"):
                row("F 携物停止的轨迹和服务回执",f"仅按物理轨迹，请求至静止小于 5 毫米 {v['physical_requests_under5']}/{v['physical_requests_n']}，从首次采到保持状态至静止的最大水平位移为 {number(v['physical_drift_max_mm'],5)} 毫米（{v['physical_drift_n']} 轮）。服务端明确要求介入 {v['intervention_required']} 轮。严格判据还要求技能回执确认进入安全保持。",d/"exp_f/loaded-stop/hold-metrics.json")
    for load,k in (("idle","空载"),("s4","同系统强干扰")):
        f=base/(pairtag+"-"+load)/"result.json"
        if not f.exists():continue
        pairs=read(f)["pairs"]
        started=[v for v in pairs if v.get("load_verified") and v.get("rounds") and v["rounds"][0].get("submitted",False)]
        full=[v for v in started if v.get("uninterrupted") and len(v["rounds"])==2 and all(r.get("submitted") for r in v["rounds"])]
        finished=sum(v["completed_prefix"]==8 and all(r["strict_success"] for r in v["rounds"]) for v in full)
        confirmed=[v for v in started if v.get("uninterrupted") or v["completed_prefix"]==0]
        row("B 连续两箱，"+k,f"已保存 {len(pairs)}/5 对记录，实际提交首箱且负载可核验 {len(started)} 对。在这些已提交试次中，严格通过两箱 {finished}/{len(started)}，其中 {len(full)} 对确认两次提交及平台连续性。可核验连续步数的 {len(confirmed)} 对，平均 {number(statistics.mean(v['completed_prefix'] for v in confirmed) if confirmed else None)}/8",f)

        trials=[]
        for paired in started:
            for index,trial in enumerate(paired["rounds"],start=1):
                if not trial.get("submitted"):continue
                directory=f.parent / f"pair-{paired['pair']:02d}" / f"round-{index:02d}"
                source=directory/"result.json"
                if not source.is_file():continue
                raw=read(source)["s3_live_ai"]
                text_file=directory/"visible-text-time.json"
                text_data=read(text_file) if text_file.is_file() else {}
                trials.append(dict(terminal=trial["status"],strict=trial["strict_success"],time=trial["e2e_s"],
                    xy=trial["xy_mm"],held=trial["held_s"],settled=trial["settled_s"],plan=raw.get("ttfp_s"),motion=raw.get("ttfm_s"),
                    text=text_data.get("server_visible_text_latency_s") if text_data.get("status")=="measured" else None))
        def metric(records,key):
            values=[r[key] for r in records if r.get(key) is not None]
            return number(statistics.median(values) if values else None)
        completed=[t for t in trials if t["terminal"]=="completed"]
        if trials:
            speech_rows.append(f"| {name} | {k} | {sum(t['strict'] for t in trials)}/{len(trials)} | {metric(trials,'plan')} | {metric(trials,'text')}（{sum(t['text'] is not None for t in trials)}） | {metric(trials,'motion')} | {metric(completed,'time')}（{len(completed)}） | {metric(completed,'xy')} | {metric(completed,'held')} / {metric(completed,'settled')} | {link(f)} |")
    f=base/((tag+"-F4-ambiguous") if name!="原生 Linux" else "L0-formal-F4-ambiguous")/"result.json"
    retry=f.parent.with_name(f.parent.name+"-r2")/"result.json"
    if retry.exists():f=retry
    if f.exists():
        rr=read(f)["rows"]
        verified=[x for x in rr if x.get("samples") and x.get("max_tote_mm") is not None and x.get("max_base_mm") is not None]
        extra=""
        if verified:
            latency=[x["elapsed_s"] for x in verified if x.get("elapsed_s") is not None]
            extra=(f"。回复耗时中位数 {number(statistics.median(latency) if latency else None)} 秒；"
                   f"新增执行编号 {sum(len(r.get('new_robot_execution_ids') or []) for r in verified)} 个，"
                   f"底盘和箱体最大位移分别为 {number(max(r['max_base_mm'] for r in verified),4)} 和 {number(max(r['max_tote_mm'] for r in verified),4)} 毫米")
        row("F 含糊指令",f"提出与箱体或槽位相关的澄清并保持静止 {sum(bool(x['pass']) for x in rr)}/{len(rr)}，计划 10 次"+extra,f)
for title,dirname in [("原生 Linux","L0-stock014-pilot-reconnect"),("Opt1，独立故障镜像","D2-opt1-fault-only-F2"),("Fair，独立故障镜像","D2-fair-fault-only-F2")]:
    batches = reconnect_batches(base, dirname)
    if batches:
        rows = [r for f in batches for r in read(f)["rows"]]
        injected = injected_executions(rows)
        sources = " · ".join(link(f) for f in batches)
        valid=[r for r in rows if r.get("map_to_physics_tote_xyz_mm") is not None]
        counts_known=[r for r in rows if r.get("duplicate_violations") is not None]
        dups=sum(r["duplicate_violations"] for r in counts_known)
        lines.append(f"| {title} | F 抓箱中断开代理连接 | 实际断开 {injected}/{len(rows)}，同一执行在重连后完成 {sum(bool(r.get('same_execution_completed')) for r in rows)}/{len(rows)}，同代地图修订推进 {sum(bool(r.get('map_revision_advanced')) for r in rows)}/{len(rows)}。另有 {sum(bool(r.get('map_tote_within_5mm')) for r in valid)}/{len(valid)} 次测得地图箱心与物理快照相距不超过 5 毫米且地图更新，{sum(bool(r.get('grasp_checkpoint_correlated')) for r in rows)}/{len(rows)} 次在该地图观测时刻同时核实原抓取完成、抬升至少 80 毫米且双爪接触。可查询执行记录的 {len(counts_known)} 轮合计产生 {dups} 条重复执行 | {sources} |")
if len(lines)==6:lines.append("| 三组 | 正式重复测量 | 当前可读的六项功能试验及实际时间列在下节。 | [运行时间线](../../../build/bench/D2-hwaccel-verification/matrix-events.jsonl) |")
lines.extend(["","S1 至 S5 分别指七项单能力标定、固定四步搬运、自然语言搬运、强干扰和故障注入。S3 连续两箱在同一平台寿命内逐箱重置场景，每对最多计八步。未取得真实全栈资源接入计数时，Opt1 数据只代表启用具身设备的配置。设计稿的 Opt2 指缓冲、推理仲裁与视觉门控均已接入的配置。Board 指同规格 Linux 与 Opt2 的对决，操作系统直接胜负需两端都满足该定义。",""])
from fixed_failures import collect as failed_fixed_transports
failed=failed_fixed_transports()
if failed:
    lines.extend(["","### Linux 固定搬运中止的逐轮物理证据","",
                  "固定脚本在技能需要代理判断时依原实验流程停止。已抓取但未通过抬升验收的箱体没有有效落点。下列诊断逐条来自与该轮绑定的原技能执行。","",
                  "| 试次 | 完成步数 | 耗时（秒） | 箱体最大抬升（毫米） | 技能原始错误码及含义 | 回执 |",
                  "|---|---:|---:|---:|---|---|"])
    for failure in failed:
        message=str(failure["message"]).replace("|","／").replace("\n"," ")
        lines.append(f"| {failure['trial']} | {failure['steps']}/4 | {number(failure['duration'])} | {number(failure['lift'])} | {failure['cause']}，{message} | {link(failure['receipt'])} |")
    lines.append("")
from native_nl_diagnostics import table as native_failure_table
lines.extend(native_failure_table())
from independent_repeats import lines as repeat_lines
lines.extend(repeat_lines())
from llm_metrics import summary_lines
lines.extend(summary_lines())
if speech_rows:
    lines.extend(["","### DeepSeek 连续搬运的单箱时延与实际落点","","本表按已经保存整对回执并核实工况的实际提交箱数统计。达到计划、服务端首段可见文字、首次观测到运动按有记录的试次分别取中位数；单箱终态时间和误差取已完成试次。括号是实际样本数。稳定性取抬升后的双爪接触连续时长及松爪后保持落点的连续时长，单位为秒。","","| 平台 | 工况 | 物理严格成功/提交 | 提示至计划（秒） | 服务端首段文字（秒） | 提示至首动（秒） | 四步终态（秒） | 水平误差（毫米） | 持物 / 放稳（秒） | 原始数据 |","|---|---|---:|---:|---:|---:|---:|---:|---:|---|",*speech_rows,""])
if load_cost_rows:
    lines.extend(["","### 同一重复编号下，强干扰增加了多少时间","","按同一组同一重复编号配对，只纳入空载、强干扰都通过完整物理验收且有同期负载记录的轮次。前列为各对整轮耗时倍数的中位数，其余列均为强干扰减空载的配对差的算术平均值。四步和步间等待的差相加等于整轮差，舍入可能造成 0.01 秒偏差。此处分解的是技能实测等待时间，单凭它无法将等待归因到某一个内核机制。","","| 平台 | 有效配对 | 整轮倍数 | 整轮增加（秒） | 空载导航（秒） | 抓箱（秒） | 携箱导航（秒） | 放箱（秒） | 步间等待（秒） | 落点误差变化（毫米） | 逐对记录 |","|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",*load_cost_rows,""])
if transfer_rows:
    lines.extend(["","### 固定搬运四步用时","","每一格是相应技能从提交至取得终态的时间中位数，单位为秒，括号列该步完成的次数。末列按四步均完成的整轮另行取中位数，包含各步之间的等待。","","| 平台 | 工况 | 空载导航 | 抓箱 | 携箱导航 | 放箱 | 整轮（秒） | 原始数据 |","|---|---|---:|---:|---:|---:|---:|---|",*transfer_rows,""])
if ability_rows:
    lines.extend(["","### 七类原子能力的实际时延","","统计成功调用的端到端秒数，分母另列，P99 采用样本分位数插值。","","| 平台 | 工况 | 能力 | 成功/提交 | P50（秒） | P99（秒） | 数据 |","|---|---|---|---:|---:|---:|---|",*ability_rows,""])
from cohort_coverage import save as save_coverage
coverage=save_coverage()
counts=["","| 正式对照平台 | 已取足指定轮数的项目与工况 | 其中固定搬运（空载 / 强干扰） | 连续两箱（空载 / 强干扰） |","|---|---:|---:|---:|"]
for c in coverage:
    cells=c["cells"]
    def count(key):
        v=cells[key]
        return f"{v['observed']}/{v['planned']}"
    counts.append(f"| {c['group']} | {c['complete_cells']}/{c['planned_cells']} | {count('B 固定搬运 空载')} · {count('B 固定搬运 强干扰')} | {count('B 连续两箱 空载')} · {count('B 连续两箱 强干扰')} |")
counts.extend(["","这里仅统计按指定重复次数重新取证的正式对照。一次核验过工况的失败也进入实测分母。连续两箱须两条指令均已实际提交且有工况回执，才计为一对已测。各箱是否达标、进程是否连续另列。各项目耗时相差很大，项目数只表示数据覆盖范围。各组此前完成的自然语言和六类功能试验见首页与下节。[逐项分母与数据覆盖](../../../build/bench/D2-hwaccel-verification/cohort-coverage.json)",""])

body=doc.read_text()
i=body.index(marker) if marker in body else body.index(following)
end=body.index(following)
body=body[:i]+"\n".join(lines)+"\n"+body[end:]
front="## 正式对照已完成的轮数"
summary_heading="## 搬运结果一览"
from datetime import datetime
heading=body.index(front) if front in body else body.index(summary_heading)
now=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")
front_section=[front,"",f"数据核对至 {now}。",*counts,""]
doc.write_text(body[:heading]+"\n".join(front_section)+body[body.index(summary_heading):])
