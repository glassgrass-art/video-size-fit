# Video Size Fit

**Fit a complete video under an upload limit.** A local Python desktop app and CLI for Windows, macOS and Linux. Uses FFmpeg, with no Python packages to install.

[中文说明](#中文说明) · [How it works](#how-it-works) · [Tests](#tests)

## Quick start

Install Python 3.10+ and FFmpeg with libx264, AAC and ffprobe. Put the executables on PATH. The desktop version also needs Tkinter. Check with `python -m tkinter`. On some systems use `python3` in place of `python`.

Download and extract the source ZIP. On Windows double-click **Start-Windows.cmd**. Alternatively run `python desktop.py`. Choose a local video, enter the maximum size in decimal MB and select a **new** MP4 filename. The app shows the encoding pass and saved byte count.

### Command line

```sh
python sizefit.py "recording.mov" --mb 10
python sizefit.py "demo.webm" --mb 4.5 --mute -o "small.mp4"
```

The first command creates `recording-fit.mp4`. Existing files are never overwritten. A clip already under the limit is skipped with an explanatory error unless you request mute. The CLI returns 0 when it writes a file and 1 for processing errors.

## How it works

- Budget video and audio from duration and the byte limit. **10 MB means strictly less than 10,000,000 bytes.**
- Choose a resolution ceiling and encode H.264 in two passes. Keep the first audio track as stereo AAC unless muted.
- Measure the MP4. If oversized, lower the bitrate and retry up to two more times. Verify video duration and expected audio presence before copying the result.
- If the budget is too small, fail without publishing a truncated video. Increase the limit, mute audio or trim the source yourself.

| Local example | Input | Limit | Output | Video duration |
| --- | ---: | ---: | ---: | ---: |
| Synthetic test pattern with tone | 20,602,015 B | 2 MB | 1,851,535 B | 20 s |

Example measured on Windows with FFmpeg 7.0. The test pattern went from 1280×720 to 640×360. Exact bytes and visual quality vary with content and encoder versions.

## Limits and privacy

Use trusted local MP4, MOV, MKV or WebM files. The app invokes your local FFmpeg tools and has no upload or analytics service. It processes only the first non-cover video and first audio track. Subtitles, chapters and additional tracks are dropped. No HDR tone mapping. Variable timestamps and unusual tracks may fail validation. Check quality and sync before sharing. Encoding is lossy and can consume significant CPU and temporary disk space. Keep the original.

## 中文说明

把视频压到上传限制以内。全程本机处理，保留原文件。需要 Python 3.10 以上版本（含 Tkinter），以及支持 libx264、AAC 的 FFmpeg 和 ffprobe。请确保在终端能执行 `python --version`、`ffmpeg -version`、`ffprobe -version`。

1. 下载源码 ZIP 并解压。Windows 双击 **Start-Windows.cmd**，也可执行 `python desktop.py`。
2. 选择视频，填入上限。10 MB 按 1000 万字节计算。需要去掉声音时勾选「静音」。
3. 选择一个不存在的新 MP4 文件名。等待两遍编码完成。超限会降低码率重试，最多尝试三轮。

只保留首条非封面视频及首条音轨，会丢弃多余音轨、字幕和章节。原片已小于上限且无需静音时，工具提示直接使用原片。若限制过低，请提高上限、静音或先剪短视频。压缩可能降低分辨率，请自行检查画质和音画同步。

## Tests

Run `python -m unittest -v`. Tests generate synthetic clips locally, including portrait video and audio. No user footage is required. To reproduce the example above, run the following in an empty directory.

```sh
ffmpeg -f lavfi -i testsrc2=size=1280x720:rate=24:duration=20 -f lavfi -i sine=duration=20 -c:v libx264 -preset ultrafast -crf 18 -c:a aac demo.mp4
python sizefit.py demo.mp4 --mb 2
```

Issues and pull requests are welcome. Include OS, FFmpeg version, input dimensions, duration and size limit. Prefer synthetic examples. Remove private paths and identifying details from logs. New files are ignored by default to keep media out of Git.

MIT for this project's source. FFmpeg is installed separately and is not bundled.
