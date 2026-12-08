#!/usr/bin/env bash
# install-studio.sh — 1:1 复刻 lcr 联调机：官方 Semantic 全套（Studio:3000 + Server:8034 + MuJoCo:8036）
# 幂等可重跑；日志落 ~/EmbodiedOS/logs/semantic-install.log（持久，不受 WSL 重启清 /tmp 影响）
set -uo pipefail
LOG=~/EmbodiedOS/logs/semantic-install.log
mkdir -p ~/EmbodiedOS/logs
exec > >(tee -a "$LOG") 2>&1
echo "===== install-studio 开始 $(date '+%F %T') ====="

# 1. 取安装器（优先复用 /tmp 已下载的）
if [[ ! -f /tmp/semantic-install.sh ]]; then
  curl -fsSL https://semantic.insightos.cn/install.sh -o /tmp/semantic-install.sh || { echo "下载安装器失败"; exit 1; }
fi
echo "安装器就绪 $(ls -la /tmp/semantic-install.sh | awk '{print $5}') bytes"

# 2. 非交互安装（--yes 跳过 /dev/tty 确认；不用 --install-system-deps——
#    它需要交互式 sudo 授权，本机 sudo 免密只覆盖 apt-get 等具体命令；
#    缺系统库时按报错用 sudo apt-get 单独补装）
bash /tmp/semantic-install.sh --yes
RC=$?
echo "===== 安装器返回码 $RC $(date '+%F %T') ====="

# 3. 验证与凭据
export SEMANTIC_HOME="$HOME/.local/share/semantic"
export PATH="$SEMANTIC_HOME/bin:$PATH"
echo "=== semanticctl welcome ==="
semanticctl welcome || true
echo "=== semanticctl status ==="
semanticctl status || true
echo "=== 端口 ==="
curl -s -m 3 -o /dev/null -w "Studio3000=%{http_code}\n" http://127.0.0.1:3000/ || true
curl -s -m 3 -o /dev/null -w "API8034=%{http_code}\n" http://127.0.0.1:8034/api/v1/system/healthz || true
exit $RC
