#!/usr/bin/env python3
"""Aggregate single-stage bench outputs and perform A/B statistical comparisons."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from exp_d_metrics import mixed_summary


def _load_exp(stage_dir: Path, exp: str) -> Optional[Dict[str, Any]]:
    fp = stage_dir / exp / "result.json"
    if not fp.is_file():
        return None
    return json.loads(fp.read_text(encoding="utf-8"))


def _gate_metrics(result: Dict[str, Any]) -> Dict[str, Any]:
    metrics = {key: value for key, value in result.items() if key != "samples"}
    if "metric_schema" not in result:
        # The historical writer exported aborted_count/trials under the name "sar".
        trials, blocked = result.get("trials"), result.get("aborted_count")
        metrics["gate_block_rate"] = blocked / trials if trials and blocked is not None else None
        metrics["sar"] = None
    return metrics


def _extract_metrics(stage_dir: Path) -> Dict[str, Any]:
    out: Dict[str, Any] = {"stage_dir": str(stage_dir), "experiments": {}}

    exp_a = _load_exp(stage_dir, "exp_a")
    if exp_a:
        s1_idle_raw = [
            float(row["elapsed_s"])
            for c in ((exp_a.get("s1_abilities") or {}).get("idle") or {}).get("cases", {}).values()
            for row in c.get("samples") or []
            if row.get("ok")
        ]
        s1_s4_raw = [
            float(row["elapsed_s"])
            for c in ((exp_a.get("s1_abilities") or {}).get("s4") or {}).get("cases", {}).values()
            for row in c.get("samples") or []
            if row.get("ok")
        ]
        s2_idle_local = [
            float(r["t_local_s"])
            for r in ((exp_a.get("s2_skill_nav") or {}).get("idle") or {}).get("samples") or []
            if r.get("ok")
        ]
        s2_idle_ttfm = [
            float(r["ttfm_s"])
            for r in ((exp_a.get("s2_skill_nav") or {}).get("idle") or {}).get("samples") or []
            if r.get("ok") and r.get("ttfm_s") is not None
        ]
        out["experiments"]["exp_a"] = {
            "s1_idle_t_ability_s": ((exp_a.get("s1_abilities") or {}).get("idle") or {}).get("t_ability_all_s"),
            "s1_s4_t_ability_s": ((exp_a.get("s1_abilities") or {}).get("s4") or {}).get("t_ability_all_s"),
            "s2_idle_t_local_s": ((exp_a.get("s2_skill_nav") or {}).get("idle") or {}).get("t_local_s"),
            "s2_s4_t_local_s": ((exp_a.get("s2_skill_nav") or {}).get("s4") or {}).get("t_local_s"),
            "s2_idle_ttfm_s": ((exp_a.get("s2_skill_nav") or {}).get("idle") or {}).get("ttfm_s"),
            "s2_s4_ttfm_s": ((exp_a.get("s2_skill_nav") or {}).get("s4") or {}).get("ttfm_s"),
            "comparisons": exp_a.get("comparisons"),
            "_raw": {
                "s1_idle_t_ability_s": s1_idle_raw,
                "s1_s4_t_ability_s": s1_s4_raw,
                "s2_idle_t_local_s": s2_idle_local,
                "s2_idle_ttfm_s": s2_idle_ttfm,
            },
        }

    exp_b = _load_exp(stage_dir, "exp_b")
    if exp_b:
        idle_rounds = ((exp_b.get("loads") or {}).get("idle") or {}).get("rounds") or []
        s4_rounds = ((exp_b.get("loads") or {}).get("s4") or {}).get("rounds") or []
        all_rounds = idle_rounds + s4_rounds
        out["experiments"]["exp_b"] = {
            "idle_summary": ((exp_b.get("loads") or {}).get("idle") or {}).get("summary"),
            "s4_summary": ((exp_b.get("loads") or {}).get("s4") or {}).get("summary"),
            "comparisons": exp_b.get("comparisons"),
            "_raw": {
                "wct_s": [float(r["wct_s"]) for r in all_rounds],
                "place_error_mm": [float(r["place_error_mm"]) for r in all_rounds],
                "rms_jerk_mps3": [float(r["rms_jerk_mps3"]) for r in all_rounds if r.get("rms_jerk_mps3") is not None],
                "succ_fail": (sum(1 for r in all_rounds if r.get("success")), sum(1 for r in all_rounds if not r.get("success"))),
            },
        }

    exp_c = _load_exp(stage_dir, "exp_c")
    if exp_c:
        vp = exp_c.get("vision_pipeline") or {}
        fg = exp_c.get("freshness_gate") or {}
        vp_samples = [r for r in (vp.get("samples") or []) if r.get("ok")]
        out["experiments"]["exp_c"] = {
            "p2a_s": vp.get("p2a_s"),
            "aoi_s": vp.get("aoi_s"),
            "aoi_over_threshold_rate": vp.get("aoi_over_threshold_rate"),
            "freshness_gate": {
                k: _gate_metrics(v)
                for k, v in fg.items()
            },
            "_raw": {
                "p2a_s": [float(r["p2a_s"]) for r in vp_samples],
                "aoi_s": [float(r["aoi_s"]) for r in vp_samples],
            },
        }

    exp_d = _load_exp(stage_dir, "exp_d")
    if exp_d:
        plat = exp_d.get("platform") or {}
        s4_rows = ((plat.get("s4") or {}).get("samples") or [])
        idle_rows = ((plat.get("idle") or {}).get("samples") or [])
        out["experiments"]["exp_d"] = {
            "idle": mixed_summary(plat.get("idle")),
            "s4": mixed_summary(plat.get("s4")),
            "comparisons": {k: v for k, v in (exp_d.get("comparisons") or {}).items()
                            if k not in ("ai_dhr_idle", "ai_dhr_s4")},
            "kernel": exp_d.get("kernel"),
            "_raw": {
                "idle_t_ability_ms": [float(r["elapsed_ms"]) for r in idle_rows if r.get("ok")],
                "s4_t_ability_ms": [float(r["elapsed_ms"]) for r in s4_rows if r.get("ok")],
            },
        }

    exp_e = _load_exp(stage_dir, "exp_e")
    if exp_e:
        loads = exp_e.get("loads") or {}
        idle_r = (loads.get("idle") or {}).get("rounds") or []
        s4_r = (loads.get("s4") or {}).get("rounds") or []
        out["experiments"]["exp_e"] = {
            "idle": {k: v for k, v in (loads.get("idle") or {}).items() if k != "rounds"},
            "s4": {k: v for k, v in (loads.get("s4") or {}).items() if k != "rounds"},
            "comparisons": exp_e.get("comparisons"),
            "_raw": {
                "idle_jerk": [float(r["rms_jerk_mps3"]) for r in idle_r if r.get("rms_jerk_mps3") is not None],
                "s4_jerk": [float(r["rms_jerk_mps3"]) for r in s4_r if r.get("rms_jerk_mps3") is not None],
                "s4_nav_err_mm": [float(r["nav_error_mm"]) for r in s4_r],
            },
        }

    exp_f = _load_exp(stage_dir, "exp_f")
    if exp_f:
        out["experiments"]["exp_f"] = {
            "summary": exp_f.get("summary"),
            "f1_stop_ack_ms": (exp_f.get("f1_safe_stop") or {}).get("stop_ack_ms"),
            "f1_stopping_distance_mm": (exp_f.get("f1_safe_stop") or {}).get("stopping_distance_mm"),
            "f2_duplicate_violations": (exp_f.get("f2_idempotency") or {}).get("duplicate_violations"),
            "f3_rejected": (exp_f.get("f3_invalid_contract") or {}).get("rejected"),
        }

    return out


def _fmt(val: Any, digits: int = 3) -> str:
    if val is None:
        return "-"
    if isinstance(val, bool):
        return "YES" if val else "NO"
    if isinstance(val, (int, float)):
        return f"{val:.{digits}f}" if isinstance(val, float) else str(val)
    return str(val)


def build_single_markdown(stage_name: str, data: Dict[str, Any]) -> str:
    lines: List[str] = [f"# D2 Benchmark Summary: {stage_name}", ""]
    exps = data.get("experiments") or {}

    if "exp_a" in exps:
        ea = exps["exp_a"]
        lines.extend([
            "## Exp-A: Scheduling Latency & TTFM",
            "",
            "| Load | S1 `T_Ability` P50 (s) | S1 `T_Ability` P99 (s) | S2 `T_Local` P50 (s) | S2 `TTFM` P50 (s) |",
            "|---|---:|---:|---:|---:|",
            f"| idle | {_fmt((ea.get('s1_idle_t_ability_s') or {}).get('p50'))} | {_fmt((ea.get('s1_idle_t_ability_s') or {}).get('p99'))} | {_fmt((ea.get('s2_idle_t_local_s') or {}).get('p50'))} | {_fmt((ea.get('s2_idle_ttfm_s') or {}).get('p50'))} |",
            f"| s4   | {_fmt((ea.get('s1_s4_t_ability_s') or {}).get('p50'))} | {_fmt((ea.get('s1_s4_t_ability_s') or {}).get('p99'))} | {_fmt((ea.get('s2_s4_t_local_s') or {}).get('p50'))} | {_fmt((ea.get('s2_s4_ttfm_s') or {}).get('p50'))} |",
            "",
        ])

    if "exp_b" in exps:
        eb = exps["exp_b"]
        lines.extend([
            "## Exp-B: Fixed Pick-and-Place Closed Loop",
            "",
            "| Load | SR | GC Mean | SPL Mean | WCT P50 (s) | Place Err P50 (mm) | Lift P50 (mm) | RMS Jerk (m/s^3) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ])
        for lt in ("idle_summary", "s4_summary"):
            s = eb.get(lt) or {}
            if not s:
                continue
            lines.append(
                f"| {lt.replace('_summary', '')} | {_fmt(s.get('sr'), 2)} | {_fmt(s.get('gc_mean'), 2)} | {_fmt(s.get('spl_mean'), 3)} | "
                f"{_fmt((s.get('wct_s') or {}).get('p50'), 2)} | {_fmt((s.get('place_error_mm') or {}).get('p50'), 1)} | "
                f"{_fmt((s.get('lift_height_mm') or {}).get('p50'), 1)} | {_fmt((s.get('rms_jerk_mps3') or {}).get('p50'), 3)} |"
            )
        lines.append("")

    if "exp_c" in exps:
        ec = exps["exp_c"]
        lines.extend([
            "## Exp-C: Vision AoI & Freshness Gate",
            "",
            f"- Pipeline `P2A` P50: `{_fmt((ec.get('p2a_s') or {}).get('p50'))}s`, `AoI` P50/P99: `{_fmt((ec.get('aoi_s') or {}).get('p50'))}s / {_fmt((ec.get('aoi_s') or {}).get('p99'))}s`",
            "",
            "| Gate Mode | Status | Gate block rate | Stale-action rate | Stale Drift P50 (mm) |",
            "|---|---|---:|---:|---:|",
        ])
        for gm, gv in (ec.get("freshness_gate") or {}).items():
            lines.append(f"| {gm} | {gv.get('status')} | {_fmt(gv.get('gate_block_rate'), 2)} | {_fmt(gv.get('sar'), 2)} | {_fmt((gv.get('stale_drift_mm') or {}).get('p50'), 2)} |")
        lines.append("")

    if "exp_d" in exps:
        ed = exps["exp_d"]
        lines.extend(["## Exp-D: Mixed-Criticality Concurrency & Kernel", ""])
        for lt in ("idle", "s4"):
            d = ed.get(lt) or {}
            if d:
                ta = d.get("t_ability_ms") or {}
                lines.append(f"- `{lt}`: ok={d.get('ok_calls')}/{d.get('total_calls')}, `mixed_call_hit_rate`={_fmt(d.get('mixed_call_hit_rate'), 3)}, `T_Ability` P50/P99={_fmt(ta.get('p50'), 1)} / {_fmt(ta.get('p99'), 1)} ms")
        k = ed.get("kernel") or {}
        if k:
            lines.append(f"- Kernel (`{k.get('source')}`): {len(k.get('bench_records') or [])} `_BENCH` records")
        lines.append("")

    if "exp_e" in exps:
        ee = exps["exp_e"]
        lines.extend([
            "## Exp-E: Control Smoothness & Precision",
            "",
            "| Load | Nav Err P50 (mm) | RMS Jerk P50 (m/s^3) | Sample dt P99 (ms) |",
            "|---|---:|---:|---:|",
        ])
        for lt in ("idle", "s4"):
            d = ee.get(lt) or {}
            if d:
                lines.append(f"| {lt} | {_fmt((d.get('nav_error_mm') or {}).get('p50'), 2)} | {_fmt((d.get('rms_jerk_mps3') or {}).get('p50'), 3)} | {_fmt((d.get('sample_dt_p99_ms') or {}).get('p50'), 2)} |")
        lines.append("")

    if "exp_f" in exps:
        ef = exps["exp_f"]
        sm = ef.get("summary") or {}
        lines.extend([
            "## Exp-F: Safety Interception & Fault Tolerance",
            "",
            f"- `Safe-Stop Rate`: `{_fmt(sm.get('safe_stop_rate'), 2)}`, `stop_ack`: `{_fmt(ef.get('f1_stop_ack_ms'), 1)} ms`, `stopping_dist`: `{_fmt(ef.get('f1_stopping_distance_mm'), 2)} mm`",
            f"- `Duplicate Violations`: `{ef.get('f2_duplicate_violations')}`, `Invalid Contract Rejected`: `{ef.get('f3_rejected')}`",
            "",
        ])

    return "\n".join(lines) + "\n"


def compare_stages(base_dir: Path, cand_dir: Path) -> Tuple[Dict[str, Any], str]:
    base = _extract_metrics(base_dir)
    cand = _extract_metrics(cand_dir)

    checks: List[Tuple[str, List[float], List[float]]] = []
    be, ce = base.get("experiments") or {}, cand.get("experiments") or {}

    def _add_raw(label: str, exp: str, key: str) -> None:
        bvals = ((be.get(exp) or {}).get("_raw") or {}).get(key) or []
        cvals = ((ce.get(exp) or {}).get("_raw") or {}).get(key) or []
        if bvals and cvals:
            checks.append((label, bvals, cvals))

    _add_raw("Exp-A S1 idle T_Ability (s)", "exp_a", "s1_idle_t_ability_s")
    _add_raw("Exp-A S1 S4 T_Ability (s)", "exp_a", "s1_s4_t_ability_s")
    _add_raw("Exp-A S2 idle T_Local (s)", "exp_a", "s2_idle_t_local_s")
    _add_raw("Exp-B Pick-Place WCT (s)", "exp_b", "wct_s")
    _add_raw("Exp-B Place Error (mm)", "exp_b", "place_error_mm")
    _add_raw("Exp-C P2A (s)", "exp_c", "p2a_s")
    _add_raw("Exp-C AoI (s)", "exp_c", "aoi_s")
    _add_raw("Exp-D S4 T_Ability (ms)", "exp_d", "s4_t_ability_ms")
    _add_raw("Exp-E S4 RMS Jerk (m/s^3)", "exp_e", "s4_jerk")

    comp_rows: List[Dict[str, Any]] = []
    md = [f"# A/B Statistical Comparison: `{base_dir.name}` vs `{cand_dir.name}`", "",
          "| Metric | Baseline P50 | Candidate P50 | Gain (%) | DR (Cand/Base) | MWU p-value | Cliff's delta |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for label, bvals, cvals in checks:
        sb = common.summarize_series(bvals)
        sc = common.summarize_series(cvals)
        mwu = common.mann_whitney_u(bvals, cvals) or {}
        bp50, cp50 = sb.get("p50"), sc.get("p50")
        g = common.gain_pct(bp50, cp50)
        dr = common.degradation_ratio(cp50, bp50)
        comp_rows.append({
            "metric": label,
            "baseline": sb,
            "candidate": sc,
            "gain_pct": g,
            "ratio_cand_over_base": dr,
            "mann_whitney_u": mwu,
        })
        md.append(
            f"| {label} | {_fmt(bp50)} | {_fmt(cp50)} | {_fmt(g, 1)} | {_fmt(dr)} | {_fmt(mwu.get('p_two_sided'), 4)} | {_fmt(mwu.get('cliffs_delta'), 3)} |"
        )

    # Fisher exact on Exp-B SR if both present
    bsr = ((be.get("exp_b") or {}).get("_raw") or {}).get("succ_fail")
    csr = ((ce.get("exp_b") or {}).get("_raw") or {}).get("succ_fail")
    fisher_sr = None
    if bsr and csr:
        fisher_sr = common.fisher_exact_2x2(bsr[0], bsr[1], csr[0], csr[1])
        md.extend(["", f"- Exp-B `SR` Fisher exact p-value: `{fisher_sr:.4f}` (baseline {bsr[0]}/{bsr[0]+bsr[1]} vs candidate {csr[0]}/{csr[0]+csr[1]})"])

    report = {
        "baseline": base,
        "candidate": cand,
        "metric_comparisons": comp_rows,
        "exp_b_sr_fisher_p": fisher_sr,
    }
    return report, "\n".join(md) + "\n"


def _strip_raw(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_raw(v) for k, v in obj.items() if k != "_raw"}
    if isinstance(obj, list):
        return [_strip_raw(x) for x in obj]
    return obj


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze & Compare D2 Benchmark Results")
    parser.add_argument("--dir", type=Path, default=None, help="Single stage directory (e.g. build/bench/L0)")
    parser.add_argument("--baseline", type=Path, default=None, help="Baseline stage directory for A/B comparison")
    parser.add_argument("--candidate", type=Path, default=None, help="Candidate stage directory for A/B comparison")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output report directory")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    if args.baseline and args.candidate:
        rep, md = compare_stages(args.baseline, args.candidate)
        common.write_json(args.out_dir / "summary.json", _strip_raw(rep))
        (args.out_dir / "summary.md").write_text(md, encoding="utf-8")
        print(f"[analyze_results] Wrote A/B comparison to {args.out_dir}")
        return 0
    if args.dir:
        data = _extract_metrics(args.dir)
        md = build_single_markdown(args.dir.name, data)
        common.write_json(args.out_dir / "summary.json", _strip_raw(data))
        (args.out_dir / "summary.md").write_text(md, encoding="utf-8")
        print(f"[analyze_results] Wrote stage summary to {args.out_dir}")
        return 0
    parser.error("Provide either --dir OR both --baseline and --candidate")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
