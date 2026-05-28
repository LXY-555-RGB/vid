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