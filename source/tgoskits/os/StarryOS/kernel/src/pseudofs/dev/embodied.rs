//! `/dev/embodied` 字符设备（比赛增量，上游无此节点）。
//!
//! 控制面入口：guest 通过 ioctl 下发命令、读文本观测计数。
//! 数据面（mmap 共享缓冲）在 P1 由 lcr 接入 [`DeviceOps::mmap`]。
//!
//! 设计参照：上游 `kpu.rs`（feature 门控的加速器设备）与本目录其他字符设备的
//! DeviceOps 实现风格；DeviceId 沿用主设备号 240（kpu 为 240:1，本设备 240:2）。

use alloc::{format, sync::Arc};
use core::any::Any;

use axfs_ng_vfs::{DeviceId, NodeFlags, NodeType, VfsError, VfsResult};

use crate::{
    embodied::{self, abi},
    mm::VmMutPtr,
    pseudofs::{Device, DeviceOps, DirMapping, SimpleFs},
    task::UserTaskRef,
};

/// /dev/embodied 的设备号（主 240，次 2；240 系列保留给本项目的设备）。
pub const EMBODIED_DEVICE_ID: DeviceId = DeviceId::new(240, 2);

/// 在 /dev 下注册 embodied 节点。由 pseudofs/dev/mod.rs 的 builder() 调用。
pub fn register(root: &mut DirMapping, fs: Arc<SimpleFs>) {
    root.add(
        "embodied",
        Device::new(
            fs,
            NodeType::CharacterDevice,
            EMBODIED_DEVICE_ID,
            Arc::new(EmbodiedDev),
        ),
    );
}

/// 控制面设备：骨架期实现 读文本 / 写计数 / 2 个 ioctl。
pub struct EmbodiedDev;

impl DeviceOps for EmbodiedDev {
    /// 文本观测面：cat /dev/embodied 输出计数快照（调试用，P2 后由 analyze 工具消费）。
    /// 必须按 offset 切片并在越界时返回 0，否则 cat 永远读不到 EOF（会死循环）。
    fn read_at(&self, buf: &mut [u8], offset: u64) -> VfsResult<usize> {
        let info = embodied::snapshot();
        let text = format!(
            "abi_version {}\nsubmissions {}\nsubmission_bytes {}\ncompletions {}\n",
            info.abi_version, info.submissions, info.submission_bytes, info.completions
        );
        let bytes = text.as_bytes();
        let start = (offset as usize).min(bytes.len());
        let n = (bytes.len() - start).min(buf.len());
        buf[..n].copy_from_slice(&bytes[start..start + n]);
        Ok(n)
    }

    /// 写入 = 提交一次 job（骨架期只计数；P1 替换为准入事务：画像→准入→排队）。
    fn write_at(&self, buf: &[u8], _offset: u64) -> VfsResult<usize> {
        embodied::account_submission(buf.len() as u64);
        Ok(buf.len())
    }

    fn ioctl(&self, current: &UserTaskRef, cmd: u32, arg: usize) -> VfsResult<usize> {
        match cmd {
            abi::IOC_GET_VERSION => {
                (arg as *mut u64)
                    .vm_write(current, abi::EMBODIED_ABI_VERSION)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                Ok(core::mem::size_of::<u64>())
            }
            abi::IOC_GET_INFO => {
                (arg as *mut abi::EmbodiedInfo)
                    .vm_write(current, embodied::snapshot())
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                Ok(core::mem::size_of::<abi::EmbodiedInfo>())
            }
            _ => Err(VfsError::NotATty),
        }
    }

    fn as_any(&self) -> &dyn Any {
        self
    }

    fn flags(&self) -> NodeFlags {
        NodeFlags::NON_CACHEABLE
    }
}
