## 八、面向机器人仿真的图形与显示支持

Studio 将几何和运动分两路交付。浏览器先取得 GLB，随后按 WebSocket 位姿更新模型。测试发现旧 EFI 即便返回 HTTP 200，也可能只送达 1,108,657 字节脚本；使用当前 ELF 对应 EFI 后收齐 1,140,440 字节并匹配摘要。另一项浏览器验收完成登录、进入现场、加载 12,039,988 字节 GLB，并持续绘制 35 个节点。页面打开、资源完整和机器人位姿持续变化分别检查。[浏览器验收](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md)

![Studio 的网页、模型和位姿传输](../../docs/figures/04-studio-web.png)

*图 12　Studio 显示路径。屏幕上的运动与物理验收通过场景实例和位姿序列对应。[主线原图](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/module-architecture/04-studio-web.png)*

**如何区别模型缺失和位姿停更。** 先核对同一 URL 的完整资源长度与摘要，再核对同一场景的 WebSocket 消息。只检查部分字节范围会漏掉前述截断；只看一次截图也无法判断节点是否继续更新。

| 实际检查 | 读回的结果 | 可以支持的判断 |
|---|---|---|
| 旧 EFI 与当前 EFI，脚本完整下载 | 1,108,657 与 1,140,440 字节 | 两边都能响应短请求，完整资源的交付不同 |
| 独立场景模型加载 | 12,039,988 字节的 GLB，35 个节点 | 模型资源完整到达浏览器 |
| 12 月 5 日 Studio 摘要的两条位姿帧 | 序号 1628 和 1693；各含 35 个节点 | 观测到了后续帧，两个离散样本不用于估算渲染帧率 |

页面、模型与更新流分别通过后，仍要去物理日志核验末端与箱体的接触。显示成功与搬运成功使用不同证据。[Studio 摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json) · [传输和页面验收](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md)
