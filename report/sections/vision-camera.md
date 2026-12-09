### 4.1 场景相机与输入校验

桥接端从场景相机读 RGB 数组。解析时核对类型、长宽、通道数与负载字节数；当前路径接收 640 × 480 的三通道 8 位输入。场景代次和帧序号标识一帧图像属于哪一轮。图像格式错误与视觉目标不存在应分别记录。[图像解析](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/tools/bridge/vision.py)
