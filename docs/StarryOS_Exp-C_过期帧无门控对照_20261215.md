# StarryOS Exp-C 过期帧无门控对照

本表统计第 36、37 批资格对照和已复核归档的正式试次。每轮在独立客机中运行。资格结果单列，正在运行或尚未复核的试次不进入正式计数。

## 正式进度

截至 2026-12-15T21:38:18+08:00，下表仅包含过期帧无门控这一项。每个组合计划 10 轮。

|组|负载|已复核|通过|失败|待复核或未运行|
|---|---|---:|---:|---:|---:|
|Opt2|idle|10|10|0|0|
|Opt2|S4|10|10|0|0|
|Opt1+Opt2|idle|10|10|0|0|
|Opt1+Opt2|S4|10|10|0|0|

## 方法与判读

在独立 MuJoCo 仿真中调用原始 run_stall_gate_trials。取帧成功后等待 2.2 秒，省略技能提交前的年龄判断，按原始参数只提交一次导航。底盘目标距起点约 500 毫米。表中的位移是起终点之间的直线距离，到达误差是终点到目标的距离。

技能内部 FollowRoute（沿规划路径移动）仍必须通过内核的 1500 毫秒门槛。原帧龄按宿主机的真实深度图采样时刻算到导航提交，运动帧龄为内核检查时另一次采样的年龄上界。原图用执行编号、候选编号、图像摘要、缓冲租约及释放回执核对。原图没有逐指令绑定证据，不能由导航执行或底盘位移计算陈旧感知误动率。

两组均保留一个虚拟处理器、4096 MiB 内存、硬件虚拟化、3 秒原版求解预算及每秒 25 次的轨迹采样设置。联合组另核对感知线程调度的注册与注销。

## 逐轮结果

|试次与负载|停顿 ms|原帧龄 ms|运动帧龄 ms|导航秒数|位移 mm|到达误差 mm|轨迹点|验收|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|资格 36 · Opt2 · idle|2201.6|2439.1|244.9|8.76|499.997|0.0041|340|通过|
|资格 36 · Opt1+Opt2 · idle|2201.8|2462.8|342.7|10.33|499.997|0.0038|374|通过|
|资格 37 · Opt2 · S4|2202.3|3117.3|900.0|55.95|499.997|0.0035|1551|通过|
|资格 37 · Opt1+Opt2 · S4|2202.3|2913.7|922.1|52.20|499.997|0.0035|1454|通过|
|正式 1 · Opt2 · S4|2202.3|3296.0|1110.4|46.97|499.998|0.0065|1334|通过|
|正式 1 · Opt1+Opt2 · S4|2202.3|2898.5|670.6|47.13|499.997|0.0045|1327|通过|
|正式 1 · Opt1+Opt2 · idle|2202.3|2474.4|379.5|10.36|499.997|0.0045|375|通过|
|正式 1 · Opt2 · idle|2200.4|2400.4|447.5|10.79|499.997|0.0035|385|通过|
|正式 2 · Opt2 · idle|2202.4|2310.7|371.1|11.35|499.997|0.0035|394|通过|
|正式 2 · Opt1+Opt2 · idle|2202.5|2598.8|154.3|11.01|499.997|0.0035|396|通过|
|正式 2 · Opt1+Opt2 · S4|2202.4|3721.0|581.2|49.49|499.997|0.0037|1409|通过|
|正式 2 · Opt2 · S4|2202.3|3012.9|988.5|52.56|499.997|0.0035|1465|通过|
|正式 3 · Opt2 · S4|2202.3|3250.5|922.9|54.37|499.997|0.0035|1517|通过|
|正式 3 · Opt1+Opt2 · S4|2200.4|3157.9|848.7|50.74|499.997|0.0035|1432|通过|
|正式 3 · Opt1+Opt2 · idle|2200.7|2510.3|367.9|10.37|499.997|0.0035|378|通过|
|正式 3 · Opt2 · idle|2202.3|2435.5|261.8|10.48|499.997|0.0035|378|通过|
|正式 4 · Opt2 · idle|2202.4|2444.6|428.6|10.56|499.997|0.0035|380|通过|
|正式 4 · Opt1+Opt2 · idle|2202.3|2553.8|304.5|10.53|499.997|0.0035|381|通过|
|正式 4 · Opt1+Opt2 · S4|2202.2|3046.4|865.3|52.87|499.997|0.0035|1473|通过|
|正式 4 · Opt2 · S4|2202.3|3230.8|653.4|48.83|499.997|0.0058|1383|通过|
|正式 5 · Opt2 · S4|2202.4|2963.7|475.3|45.36|499.997|0.0045|1293|通过|
|正式 5 · Opt1+Opt2 · S4|2202.3|3328.8|713.5|47.99|499.997|0.0033|1373|通过|
|正式 5 · Opt1+Opt2 · idle|2201.6|2451.6|581.1|10.50|499.997|0.0035|373|通过|
|正式 5 · Opt2 · idle|2201.8|2379.2|104.5|10.52|499.997|0.0035|380|通过|
|正式 6 · Opt2 · idle|2202.3|2437.1|440.0|10.46|499.997|0.0035|377|通过|
|正式 6 · Opt1+Opt2 · idle|2202.3|2547.1|369.5|10.74|499.998|0.0060|387|通过|
|正式 6 · Opt1+Opt2 · S4|2202.3|2959.3|536.1|49.84|499.997|0.0035|1394|通过|
|正式 6 · Opt2 · S4|2202.3|2826.5|694.4|45.72|499.997|0.0045|1290|通过|
|正式 7 · Opt2 · S4|2201.8|3189.8|950.1|44.91|499.997|0.0037|1286|通过|
|正式 7 · Opt1+Opt2 · S4|2202.4|3064.9|412.2|41.63|499.997|0.0045|1205|通过|
|正式 7 · Opt1+Opt2 · idle|2202.3|2441.4|358.1|10.25|499.997|0.0035|372|通过|
|正式 7 · Opt2 · idle|2202.3|2854.1|346.8|10.45|499.997|0.0035|387|通过|
|正式 8 · Opt2 · idle|2202.4|2710.8|479.2|10.35|499.997|0.0035|380|通过|
|正式 8 · Opt1+Opt2 · idle|2202.3|2499.6|277.1|8.58|499.999|0.0034|331|通过|
|正式 8 · Opt1+Opt2 · S4|2202.3|2873.8|447.4|39.53|499.997|0.0045|1130|通过|
|正式 8 · Opt2 · S4|2202.3|2951.6|686.0|41.51|499.997|0.0045|1205|通过|
|正式 9 · Opt2 · S4|2202.3|2975.6|518.5|40.63|499.997|0.0045|1164|通过|
|正式 9 · Opt1+Opt2 · S4|2202.3|2796.1|142.5|48.47|499.997|0.0045|1352|通过|
|正式 9 · Opt1+Opt2 · idle|2201.1|2662.4|496.1|10.23|499.997|0.0050|364|通过|
|正式 9 · Opt2 · idle|2202.3|2459.7|409.9|10.25|499.997|0.0052|371|通过|
|正式 10 · Opt2 · idle|2202.3|2441.3|230.0|10.16|499.998|0.0033|367|通过|
|正式 10 · Opt1+Opt2 · idle|2201.4|2566.8|410.5|11.20|499.997|0.0035|397|通过|
|正式 10 · Opt1+Opt2 · S4|2202.4|2650.1|620.4|38.88|499.997|0.0045|1107|通过|
|正式 10 · Opt2 · S4|2200.7|3175.5|1115.7|44.17|499.997|0.0045|1255|通过|

## 满载证据

S4 满载包含四个处理器竞争进程、2 MiB 缓冲占用、每批 24 条后台路径规划及原生 Studio 浏览器。共同窗口统计实际导航期间的四路交集，缓冲拒绝指配额拒绝。前后台规划任务按编号去重并检查互斥，任务总数按整个负载周期与内核计数核对。原始列单列仅使用原心跳的结果。

|试次|原始四路通过|共同窗口 s|缓冲新增拒绝|网页模型增量 B|前台任务|后台任务|内核终态数|
|---|---|---:|---:|---:|---:|---:|---:|
|资格 37 · Opt2 · S4|是|55.44|1860|16560012|1|1040|1041|
|资格 37 · Opt1+Opt2 · S4|是|51.14|1762|17221711|1|1132|1133|
|正式 1 · Opt2 · S4|是|45.88|1416|17276962|1|1015|1016|
|正式 1 · Opt1+Opt2 · S4|是|46.22|1659|17673547|1|1064|1065|
|正式 2 · Opt1+Opt2 · S4|是|48.59|1703|17104081|1|1067|1068|
|正式 2 · Opt2 · S4|是|51.71|1805|17422744|1|1080|1081|
|正式 3 · Opt2 · S4|是|53.93|1839|17248435|1|1088|1089|
|正式 3 · Opt1+Opt2 · S4|是|49.92|1798|17395015|1|1033|1034|
|正式 4 · Opt1+Opt2 · S4|是|52.35|1798|17162756|1|1070|1071|
|正式 4 · Opt2 · S4|是|48.18|1716|17657715|1|1089|1090|
|正式 5 · Opt2 · S4|是|44.50|1618|17602840|1|1070|1071|
|正式 5 · Opt1+Opt2 · S4|是|47.25|1677|17245158|1|1052|1053|
|正式 6 · Opt1+Opt2 · S4|是|48.84|1717|17331123|1|1076|1077|
|正式 6 · Opt2 · S4|是|44.39|1642|17355087|1|1062|1063|
|正式 7 · Opt2 · S4|是|43.82|1587|17266968|1|1077|1078|
|正式 7 · Opt1+Opt2 · S4|是|40.84|1561|16265789|1|1055|1056|
|正式 8 · Opt1+Opt2 · S4|是|39.09|1527|17135801|1|1065|1066|
|正式 8 · Opt2 · S4|是|40.89|1509|17299373|1|1114|1115|
|正式 9 · Opt2 · S4|是|40.12|1502|16062763|1|1076|1077|
|正式 9 · Opt1+Opt2 · S4|是|47.56|1628|17000464|1|1157|1158|
|正式 10 · Opt1+Opt2 · S4|是|38.30|1438|17579487|1|971|972|
|正式 10 · Opt2 · S4|是|43.76|1598|16270044|1|1058|1059|

第 37 批 Opt2 首次复核发现处理器编号在内存中是整数，写入 JSON 后成为字符串。复核按相同序列化格式逐项比较，原始结果一致。保留首次错误记录，没有重发导航。

## 证据位置

试次位于 build/bench/试次名。measurement.json 记录汇总，sensor-series/none-stale 记录取帧、提交及终态，trajectory.jsonl 保存轨迹，gate-window.json 保存内核检查。正式登记顺序见 build/bench/D2-opt2-integration/matched-vision-none-formal-order.json。仓库根目录下运行下列命令可从归档重新生成此表。

```bash
python3 -B scripts/bench/report_vision_none.py
```

|试次目录|取帧调用编号|导航执行编号|
|---|---|---|
|D2-qual-vision-opt2-feedback-r36|debug-beb64b1b-6cc7-4958-9501-805ebe955eb7|rex-f06c0dce-2366-4b41-8e55-74360f3fd416|
|D2-qual-vision-opt12-cycles-r36|debug-9997b195-b4b2-48d2-86f1-6190c1e48c37|rex-432ef9a6-60ed-40a3-b8e8-ef95b80a0e49|
|D2-qual-vision-opt2-feedback-r37|debug-e459e6bf-0a04-415e-9ed0-1b2ef2e28a77|rex-30a6ebb8-3cd1-45c1-aa47-7cf70d87b8e6|
|D2-qual-vision-opt12-cycles-r37|debug-bbb18e88-7490-4093-ae33-fd149d700099|rex-653c9796-e22c-455d-b030-b3f7f9c03507|
|D2-formal-vision-none-S4-C-opt2-feedback-r1|debug-917fb936-cdb7-4ce1-a6e8-a79a1d8ed13a|rex-0a863bd3-0264-49aa-b0a9-bf2b6c987dd8|
|D2-formal-vision-none-S4-C-opt12-cycles-r1|debug-b874630c-82b6-45c0-a808-f4c8ecaff464|rex-e6c6d9b4-61f8-487a-a9a6-780e10e5563f|
|D2-formal-vision-none-idle-C-opt12-cycles-r1|debug-b8b5f2ab-9dc5-44bc-919c-89b75100a1e9|rex-58c682ca-a5b7-41a1-bd0f-6fe35dd87279|
|D2-formal-vision-none-idle-C-opt2-feedback-r1|debug-2c048daa-0891-41dd-ba83-fb75e975bf1c|rex-95b06500-8c93-4346-abf2-a7d68581987c|
|D2-formal-vision-none-idle-C-opt2-feedback-r2|debug-215c7008-3794-4bfd-9426-09f14e28cbd8|rex-994bc14a-885a-45e6-9b6b-dbf767b21fe1|
|D2-formal-vision-none-idle-C-opt12-cycles-r2|debug-65a37bb5-48ec-4519-9a8b-1c43e16d0972|rex-2b68f14f-8a49-492d-8934-0d49520b2316|
|D2-formal-vision-none-S4-C-opt12-cycles-r2|debug-c538b21a-b038-4935-89bd-75268d892d79|rex-70c8371e-7202-4122-917f-8e0ab8e26059|
|D2-formal-vision-none-S4-C-opt2-feedback-r2|debug-2c14bc88-d20d-48a3-b906-747309579296|rex-f411c005-fc5a-484e-a60c-49f56c893bf5|
|D2-formal-vision-none-S4-C-opt2-feedback-r3|debug-16d0250c-cf07-47af-8f11-7a632f28f838|rex-531f3212-34eb-4983-a643-0307665ea52b|
|D2-formal-vision-none-S4-C-opt12-cycles-r3|debug-be2b1405-f8b2-4a32-a40d-c84eb27d9e16|rex-6669e828-dcbb-41a0-87a6-4c081e5bbaf0|
|D2-formal-vision-none-idle-C-opt12-cycles-r3|debug-5aa695a0-c13e-46cf-aa46-c857ff852ed5|rex-4064f5b8-3096-4354-b196-c8272b727fd0|
|D2-formal-vision-none-idle-C-opt2-feedback-r3|debug-6ecc3057-b32a-48f1-a504-17d97091345b|rex-e7478933-749d-4273-9fe6-927c87f64f63|
|D2-formal-vision-none-idle-C-opt2-feedback-r4|debug-0ff25282-74e4-4381-a56d-64dae731260c|rex-22b606f8-57d2-473d-aa43-d6c310edf42b|
|D2-formal-vision-none-idle-C-opt12-cycles-r4|debug-b7523a93-e492-4db6-b854-8c820c6a4799|rex-09740bf3-8caf-4326-8694-c322ac0bb232|
|D2-formal-vision-none-S4-C-opt12-cycles-r4|debug-ed9f396e-5fc4-4f35-bcae-71af675e4e36|rex-e34fb36c-592d-4bdd-bfa5-84c7a8e25885|
|D2-formal-vision-none-S4-C-opt2-feedback-r4|debug-4b41e193-5204-4376-800e-bf83abacebe3|rex-1b25c35b-07df-46b7-9718-07f92d83aa2e|
|D2-formal-vision-none-S4-C-opt2-feedback-r5|debug-a6fff245-5957-4d74-9250-10032d678b41|rex-595c676d-aa91-4cb0-8028-1f76bb894871|
|D2-formal-vision-none-S4-C-opt12-cycles-r5|debug-9b41e73c-85ae-429e-b58c-740f9490dc79|rex-7ca5b5f4-b2c1-4c5a-8002-afeb5416a480|
|D2-formal-vision-none-idle-C-opt12-cycles-r5|debug-8c259234-db34-4a0b-889a-52976855841c|rex-4cb8632c-623b-4a80-8b03-21c87f53dfd6|
|D2-formal-vision-none-idle-C-opt2-feedback-r5|debug-5ddb9891-d532-446b-9c78-23f338317eba|rex-f5ec4a59-830d-452b-9c07-e1c61d8ecec6|
|D2-formal-vision-none-idle-C-opt2-feedback-r6|debug-bf565e77-5673-4bff-84d6-e25ab0c12dcd|rex-fe51ee3d-431b-4208-ad7b-2d40bb3f270f|
|D2-formal-vision-none-idle-C-opt12-cycles-r6|debug-a070a5e2-bea7-4d17-9102-fa3959afaaea|rex-0d4cbdb2-bd1f-4480-afdc-31e5271512d7|
|D2-formal-vision-none-S4-C-opt12-cycles-r6|debug-812fb306-bf70-4234-b210-ff7f99bf17da|rex-0354a7ea-7f64-49b7-83e2-d0efaacad3a5|
|D2-formal-vision-none-S4-C-opt2-feedback-r6|debug-6b0057fc-88c3-47d9-8504-101f6958936c|rex-a00dedb2-f833-4a10-9b72-517c48cf43ab|
|D2-formal-vision-none-S4-C-opt2-feedback-r7|debug-9f87ab35-0d68-4cda-9c11-8bb2bfc1b004|rex-d1a76dbc-4284-4f76-89b1-f64c17be904c|
|D2-formal-vision-none-S4-C-opt12-cycles-r7|debug-1e685bf0-7ef6-48bf-908d-4570bfcac1ac|rex-884a3024-9d2b-4bb5-bf30-46c365903e2e|
|D2-formal-vision-none-idle-C-opt12-cycles-r7|debug-4e3767c2-804b-4421-bea4-075c3b156c0b|rex-22373f6b-684a-4214-9ec7-a87d6377bef2|
|D2-formal-vision-none-idle-C-opt2-feedback-r7|debug-732e1ed8-4f7c-4e3b-bf76-e476620a6667|rex-131b6046-fdde-43e5-b614-b06b579144f4|
|D2-formal-vision-none-idle-C-opt2-feedback-r8|debug-861d609e-7419-452c-81c3-59cdf4783392|rex-8ee9a10d-6392-40a8-86ac-ff549f5f2772|
|D2-formal-vision-none-idle-C-opt12-cycles-r8|debug-f819467e-e4bb-438e-a036-65eec913a241|rex-2fcfb1a5-880d-4934-b305-2a3d5c887ee0|
|D2-formal-vision-none-S4-C-opt12-cycles-r8|debug-f1aaf4b7-98b9-429d-a6a4-877e087f8051|rex-2fe71121-2c19-42d6-aa34-45c01445f6ac|
|D2-formal-vision-none-S4-C-opt2-feedback-r8|debug-c7f1e68b-295c-4374-a33e-10303dcb6e07|rex-977c4bba-d396-41ec-adeb-e8845b58c2be|
|D2-formal-vision-none-S4-C-opt2-feedback-r9|debug-3b3b54e9-7e72-4d06-b34b-5ea7fdc31be7|rex-b1041870-8d1a-4df8-857c-265732270516|
|D2-formal-vision-none-S4-C-opt12-cycles-r9|debug-5e5da891-efc4-4485-8dfb-3a9ad2c728ec|rex-83117600-a85b-498c-afc8-87f3549c1380|
|D2-formal-vision-none-idle-C-opt12-cycles-r9|debug-66ca786d-b3aa-4341-90b2-83dca1de9349|rex-815433cd-6f01-4c7c-bb43-600e67599dc8|
|D2-formal-vision-none-idle-C-opt2-feedback-r9|debug-3cc91444-9cc6-4dfc-8fcc-89a9069e8d00|rex-337d508c-c010-41ec-9f5e-c45979941acd|
|D2-formal-vision-none-idle-C-opt2-feedback-r10|debug-20d434c2-d2e9-418f-a210-d67919b865fd|rex-055a05b1-5a95-4010-9751-429b48757abf|
|D2-formal-vision-none-idle-C-opt12-cycles-r10|debug-7839382f-158b-47f1-ab68-260c28c066c3|rex-08631869-2394-453f-92d0-dbe133cf8637|
|D2-formal-vision-none-S4-C-opt12-cycles-r10|debug-a768a046-3f7a-404e-b85d-8be7ec0281dd|rex-83a1ceff-c984-4ff4-81f4-ec6d0cfc64a6|
|D2-formal-vision-none-S4-C-opt2-feedback-r10|debug-4544c16b-fe5f-451d-ba02-a88b8ad7cea7|rex-46c7fa92-1eb7-40d4-94da-ea310a56543d|
