db=read(p/'guest-stop-db.json')
m=read(p/'measurement.json')
assert m['journal_verified'] and db and {i['part']for i in db}=={'pilot','execution'}
assert all(i['journal']=='wal'and i['synchronous']==2 for i in db)
rec['mode_receipts']=db
k=rec['guest_ms_from_server']
base=next(i for i in read(reviews/"stop-trace-v1-pair-r2.json")["summary"]if i["group"]==rec["group"])
save=[round(k[u][b]-k[u][a],3)for u,a,b in (("pilot","save","cancel"),("runner","save","http"),("execution","save","saved"))]
assert read(p/'seed-storage.json')["stop_modules"]["semantic-server"]==read(b/base["trial"]/'seed-storage.json')["stop_modules"]["semantic-server"]
assert read(p/'seed-storage.json')["stop_modules"]["mujoco"]==read(b/base["trial"]/'seed-storage.json')["stop_modules"]["mujoco"]
rec.update(baseline=base['trial'],save_ms=save,save_total_ms=round(sum(save),3),save_drop_pct=round((1-sum(save)/base['save_total_ms'])*100,2),effect_drop_pct=round((1-rec['effect_ms']/base["physical_effect_ms"])*100,2))
print(len(db),save,rec["save_total_ms"],rec["save_drop_pct"],rec["effect_drop_pct"],rec["strict_full"])
