# Short Video Maker | 短视频制作工具

基于 Python + Tkinter + MoviePy 的桌面短视频制作工具。

## 功能

- 🖼 添加图片/视频/文字素材
- 🎬 动画效果 (zoom_in, zoom_out, ken_burns, pan, fade)
- 🔀 转场效果 (crossfade, slide, wipe, fade_black)
- 🎵 背景音乐 (可调音量)
- 📐 多种画幅 (9:16, 16:9, 1:1, 4:5)
- 💾 导出 MP4 (H.264 + AAC)
- 🎞 对比播放器 (原始 vs 混剪)

## 安装依赖

```bash
pip install moviepy Pillow numpy
```

## 使用

### GUI 模式
```bash
python3 video_maker.py
# 或双击 start.command
```

### 命令行混剪
```bash
python3 mix_short.py
```

### 对比播放
```bash
python3 compare_play.py
```
