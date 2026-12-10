# Source this file from Bash before using cargo xtask.
source "$HOME/.cargo/env"
export PATH="$HOME/.local/opt/e2fsprogs-1.47.2/sbin:$HOME/.local/opt/e2fsprogs-1.47.2/bin:$HOME/.local/bin:$HOME/toolchains/riscv64-linux-musl-cross/bin:$HOME/.local/opt/qemu-8.2.2/bin:$PATH"
export CARGO_BUILD_JOBS=2
export RUSTUP_DIST_SERVER=https://rsproxy.cn
export RUSTUP_UPDATE_ROOT=https://rsproxy.cn/rustup
