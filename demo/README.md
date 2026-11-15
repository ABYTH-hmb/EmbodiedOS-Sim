# demo — 演示材料（方案 §16）

W14–W16 产出。每条演示都必须是**可核查的 trace**，不是动画：

| 演示 | 内容 | 对应门禁 |
|---|---|---|
| `demo-1-normal` | 一条正常目标移动闭环 trace（Studio 输入 → guest 执行 → 完成），可扩展抓取/搬运 | G4 |
| `demo-2-overload` | 一条过载降级恢复 trace：注入过载 → HI 事件 → 低关键降级 → 恢复 | G1/G3 |
| `demo-3-failure` | 一条故障/断网保持 trace：断连 → guest 保持状态 → 重连去重 | G4 |
| `demo-k230`（可选） | K230 专用模型链路，若依赖缺失则明确标注"未完成" | 增强项 |

纪律：演示任务用 task_id/job_id/sequence 与 Studio、guest、Runtime 三方记录关联；"机器人动了"不作为验收，比较响应分布、AoI、恢复时间。
