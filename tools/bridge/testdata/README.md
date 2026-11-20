# Robot API 实测证据（xmj 采集，GUIDE §6）

- 采集环境：WSL Ubuntu 24.04 / Semantic-Framework main@6ade97fb / 2026-11-20
- 采集方式：对运行中的 semantic-server 直接 curl，未参考文档猜字段
- token 与密码一律打码（`<REDACTED-64hex>`）
- 文件：01-healthz / 02-无token401 / 03-登录响应结构 / 04-projects列表
  / 05-scene-catalog（当前为空）/ 06-runtime-installations（当前为空）
  / 07-scene启动报错
- 已验证可用：healthz、auth/login（顶层 token 字段）、鉴权拦截、
  Project 创建与幂等复用
- 待 lcr 的 plugin-mujoco 注册 runtime 后补测：GET robots / robot state /
  sensors / POST commands 轮询 / hold（GUIDE §6 六端点全表）
