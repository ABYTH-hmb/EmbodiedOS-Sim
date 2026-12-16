"""Join grasp candidates to their real source localization and native planning worker."""
from verify_grasp_reobservation import checked_pose


def candidate_input(located):
    observation, = [o for o in located["observations"] if o["kind"]=="target_pose"]
    value=observation["value"]
    return dict(object_ref=value["object_ref"],target_pose=value["pose"],object_extent_m=value["extent_m"],
                target_revision=observation["revision"],preferred_strategy="auto",maximum_candidates=4)


def candidate_metrics(index, begin, end, reply, payload):
    debug=reply.get("debug") or {}
    result=debug.get("result") or {}
    candidates=result.get("candidates") or []
    ids=[row.get("candidate_id") for row in candidates]
    matches=bool(debug.get("invocation_id") and debug["invocation_id"]==reply.get("native_invocation" if reply.get("mode")=="guest_verify" else "debug_id") and
                 1<=len(ids)<=payload["maximum_candidates"] and all(ids) and len(set(ids))==len(ids) and
                 all(c.get("object_ref")==payload["object_ref"] and c.get("observation_revision")==payload["target_revision"]
                     for c in candidates))
    return dict(index=index, begin_ns=begin,end_ns=end,latency_s=(end-begin)/1e9,status=reply.get("status"),
                invocation=debug.get("invocation_id"),framework_task=debug.get("framework_task_id"),
                target_matches=matches,candidate_ids=ids,revision=payload["target_revision"])


def candidate_proof(row, located, workers, issued, gate, location, scene, generation):
    inv=row["invocation"]
    jobs=[j for j in workers if j.get("invocation")==inv]
    valid_job=bool(len(jobs)==1 and jobs[0]["task"]=="GenerateCandidates" and jobs[0]["task_class"]==2 and
                   jobs[0]["terminal"]==3 and jobs[0]["reaped"] and jobs[0]["callback_cpu_ns"]>0 and
                   0<jobs[0]["submitted_ns"]<=jobs[0]["callback_start_ns"]<=jobs[0]["callback_end_ns"]<=jobs[0]["finished_ns"])
    sources=[i for i in issued if i.get("source",{}).get("invocation")==inv]
    loc=located["invocation_id"]
    evidence=bool(len(gate)==1 and len(sources)==len(row["candidate_ids"]) and sources and
                  {s["candidate"] for s in sources}==set(row["candidate_ids"]))
    if evidence:
        evidence=all(checked_pose(r["source"])["verified"] and r["source"]["scene"]==scene and
                     r["source"]["generation"]==generation and r["source"]["source_invocation"]==loc and
                     r["source"]["target_revision"]==row["revision"] and r["source"]["sha256"]==gate[0]["sha256"]
                     and r["source"]["sequence"]==gate[0]["sequence"] for r in sources)
    return dict(source_verified=bool(evidence and all(location.get(k) for k in ("gate_verified","physics_verified","reservation_verified"))),
                worker_verified=valid_job,worker_job=jobs[0]["job"] if len(jobs)==1 else None,locate_invocation=loc,location=location)


def candidate_accounting(before, after, retained, workers, gates, schedules, rows, group):
    calls={r["invocation"] for r in rows}
    prepared={r["candidate"]["locate_invocation"] for r in rows}
    valid=bool(len(calls)==len(prepared)==len(rows) and len(workers)==len(rows) and
               {j["invocation"] for j in workers}==calls and len({j["job"] for j in workers})==len(rows) and
               len(gates)==len(prepared) and {g["invocation"] for g in gates}==prepared and
               all(g.get("allowed") and g.get("buffer_released") for g in gates) and
               retained["acquired"]==retained["released"] and after["buffer_imported_objects"]-before["buffer_imported_objects"]==len(gates)+retained["acquired"] and
               all(after[k]==before[k] for k in ("buffer_used_sensor","buffer_objects","buffer_job_leases","buffer_closing_bytes","registration_rejects","registered")))
    if group=="Opt1+Opt2":
        return valid and len(schedules)==len(prepared) and {s["invocation"] for s in schedules}==prepared
    return valid and not schedules
