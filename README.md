# 视频流

## 项目概述

本项目包含两个 Python 脚本，用于处理 RTSP 视频流并将处理后的视频流重新推送到指定的 RTSP 地址。其中`huidu.py`实现基础的 RTSP 流灰度化处理与推流，`yl.py`在灰度化基础上增加了 YOLOv8 姿态识别功能，可实时识别视频中的人体姿态并绘制骨架后推流。

## 环境依赖

### 基础依赖

- Python 3.7+
- OpenCV-Python (`cv2`)
- NumPy
- FFmpeg（需配置到系统环境变量，确保终端可直接调用`ffmpeg`命令）

```
# 基础依赖安装
pip install opencv-python numpy

# yl.py 额外依赖安装
pip install ultralytics
```

## 脚本功能说明

### 1. huidu.py - 灰度化 RTSP 流推流

#### 功能

从指定的输入 RTSP 地址读取视频流，将彩色视频帧转换为灰度帧，再通过 FFmpeg 将处理后的灰度视频流推送到输出 RTSP 地址。

#### 核心逻辑

- 动态获取输入 RTSP 流的实际分辨率，避免分辨率不匹配导致的花屏问题；
- 使用 FFmpeg 进行视频编码与 RTSP 推流，配置超低延迟参数（`ultrafast`预设、`zerolatency`调优）；
- 持续读取视频帧并转换为灰度格式，通过标准输入传递给 FFmpeg 进程。

### 2. yl.py - 姿态识别 + 灰度化 RTSP 流推流

#### 功能

在`huidu.py`基础上，集成 YOLOv8n-pose 姿态识别模型，对每一帧视频进行人体 17 个关键点检测并绘制骨架，再将绘制后的帧转换为灰度格式推流。

#### 核心逻辑

- 加载 YOLOv8n-pose 轻量化姿态模型（首次运行自动下载）；
- 对每帧视频执行姿态检测并绘制骨架线；
- 后续灰度转换、FFmpeg 推流逻辑与`huidu.py`一致。

## 使用步骤

### 1. 环境准备

确保已安装上述依赖，且 FFmpeg 可正常调用；确认 EasyDarwin（或其他 RTSP 服务端）已启动，输入 RTSP 地址（`rtsp://127.0.0.1:25544/input`）可正常访问。

![1](..\vid\photo\1.png)

### 2. 配置修改

```
# 输入RTSP流地址
rtsp_input_url = "rtsp://127.0.0.1:25544/input"
# 输出RTSP推流地址
rtsp_output_url = "rtsp://127.0.0.1:25544/output"
```

### 3. 运行脚本

```
import cv2
import subprocess
import numpy as np

# EasyDarwin的RTSP流地址
rtsp_input_url = "rtsp://127.0.0.1:25544/input"
# 新的RTSP发布地址
rtsp_output_url = "rtsp://127.0.0.1:25544/output"

# 先打开视频流，获取实际宽高
cap = cv2.VideoCapture(rtsp_input_url)
if not cap.isOpened():
    print(f"无法打开视频流：{rtsp_input_url}")
    exit()

# 动态获取视频实际宽高
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
print(f"实际视频分辨率: {width}x{height}")

# FFmpeg命令
ffmpeg_cmd = [
    'ffmpeg',
    '-y', # 覆盖已存在的文件（如果需要）
    '-f', 'rawvideo',
    '-pix_fmt', 'gray', # 指定输入像素格式为灰度
    '-s', f'{width}x{height}', # 动态使用实际分辨率
    '-i', '-', # 从标准输入读取数据
    '-c:v', 'libx264',
    '-preset', 'ultrafast',
    '-tune', 'zerolatency',
    '-crf', '28', # 设置视频质量 (可以调整)
    '-threads', '4', # 尝试使用多线程
    '-f', 'rtsp',
    rtsp_output_url
]

# 启动FFmpeg进程
process = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

while True:
    ret, frame = cap.read()
    if not ret:
        print("无法读取帧，退出")
        break

    # 将彩色帧转换为灰度帧
    gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # 将灰度帧转换为字节数据并写入FFmpeg的stdin
    try:
        process.stdin.write(gray_frame.tobytes())
    except BrokenPipeError:
        print("FFmpeg进程已关闭")
        break

    # 显示处理后的帧 (可选，仅用于本地查看)
    # cv2.imshow("Processed Frame", gray_frame)
    # if cv2.waitKey(1) & 0xFF == ord('q'):
    #     break

# 清理资源
cap.release()
cv2.destroyAllWindows()
if process.poll() is None:
    process.stdin.close()
    process.wait()
```

#### 运行姿态识别 + 灰度化推流脚本

```
import cv2
import subprocess
import numpy as np
from ultralytics import YOLO

# EasyDarwin的RTSP流地址
rtsp_input_url = "rtsp://127.0.0.1:25544/input"
# 新的RTSP发布地址
rtsp_output_url = "rtsp://127.0.0.1:25544/output"

# 【核心】换成YOLOv8姿态模型，自动下载
model = YOLO("yolov8n-pose.pt")

# 打开视频流
cap = cv2.VideoCapture(rtsp_input_url)
if not cap.isOpened():
    print(f"无法打开视频流：{rtsp_input_url}")
    exit()

# 获取视频真实分辨率（解决灰度花屏错乱）
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

# FFmpeg命令
ffmpeg_cmd = [
    'ffmpeg',
    '-y',
    '-f', 'rawvideo',
    '-pix_fmt', 'gray',
    '-s', f'{width}x{height}',
    '-i', '-',
    '-c:v', 'libx264',
    '-preset', 'ultrafast',
    '-tune', 'zerolatency',
    '-crf', '28',
    '-threads', '4',
    '-f', 'rtsp',
    rtsp_output_url
]

# 启动FFmpeg进程
process = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

while True:
    ret, frame = cap.read()
    if not ret:
        print("无法读取帧，退出")
        break

    # 【核心】姿态识别，自动画骨架
    results = model(frame, verbose=False)
    frame_result = results[0].plot()  # 这里会直接画出17个关键点和骨架线

    # 灰度处理
    gray_frame = cv2.cvtColor(frame_result, cv2.COLOR_BGR2GRAY)

    # 推流
    try:
        process.stdin.write(gray_frame.tobytes())
    except BrokenPipeError:
        print("FFmpeg进程已关闭")
        break

# 清理资源
cap.release()
cv2.destroyAllWindows()
if process.poll() is None:
    process.stdin.close()
    process.wait()
```

### 4. 验证推流

![2](..\vid\photo\2.png)通过 RTSP 播放器（如 VLC）访问输出地址（`rtsp://127.0.0.1:25544/output`)，验证是否能正常播放处理后的视频流。

## 关键参数说明

|        参数         |                             说明                             |
| :-----------------: | :----------------------------------------------------------: |
| `-preset ultrafast` | FFmpeg 编码预设，`ultrafast`为最快速度，牺牲部分压缩率，优先保证低延迟 |
| `-tune zerolatency` |               针对低延迟场景调优，适合实时推流               |
|      `-crf 28`      | 视频质量参数，值越小质量越高（18-28 为常用范围），可根据需求调整 |
|   `pix_fmt gray`    |     指定输入像素格式为灰度，匹配脚本中灰度转换后的帧格式     |

## 注意事项

1. 确保输入 RTSP 流地址可正常访问，否则脚本会直接退出并提示 “无法打开视频流”；
2. FFmpeg 进程异常关闭会触发`BrokenPipeError`，脚本会终止推流并清理资源；
3. `yl.py`首次运行会自动下载 YOLOv8n-pose 模型，需保证网络通畅；
4. 若推流卡顿，可调整`-crf`值（增大可降低码率）或`-threads`线程数；
5. 本地调试时，可取消`huidu.py`中`cv2.imshow`相关注释，实时查看处理后的帧。

## 资源清理

脚本退出时会自动执行以下操作：

- 释放视频流捕获对象（`cap.release()`）；
- 关闭 OpenCV 窗口（`cv2.destroyAllWindows()`）；
- 关闭 FFmpeg 进程的标准输入并等待进程结束，避免僵尸进程。

<video src="..\photo\3.mp4"></video>
