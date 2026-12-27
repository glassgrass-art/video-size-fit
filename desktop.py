"""Desktop launcher for Video Size Fit."""
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk, messagebox

from sizefit import compress, byte_limit


def launch():
    root = tk.Tk()
    root.title("Video Size Fit")
    root.configure(bg="#f2f6f5")
    root.columnconfigure(0, weight=1)
    root.minsize(530, 400)
    panel = tk.Frame(root, bg="#f2f6f5", padx=28, pady=22)
    panel.grid(sticky="nsew")
    panel.columnconfigure(0, weight=1)
    selected, limit, mute = tk.StringVar(), tk.StringVar(value="10"), tk.BooleanVar()
    status = tk.StringVar(value="本机处理  ·  Processed locally")
    events = Queue()

    def label(text, row, size=11):
        tk.Label(panel, text=text, bg="#f2f6f5", fg="#143732",
                 font=("Segoe UI", size, "bold")).grid(row=row, sticky="w", pady=(10, 5))

    def pick():
        name = filedialog.askopenfilename(filetypes=[("Video", "*.mp4 *.mov *.mkv *.webm")])
        if name:
            selected.set(name)
            status.set(f"{Path(name).stat().st_size / 1e6:.2f} MB  ·  {Path(name).name}")

    def poll():
        try:
            kind, text = events.get_nowait()
            status.set(text)
            if kind != "progress":
                bar.stop()
                for control in controls:
                    control.configure(state="normal")
                if kind == "error":
                    messagebox.showerror("Video Size Fit", text)
                return
        except Empty:
            pass
        root.after(120, poll)

    def start():
        src = Path(selected.get())
        if not src.is_file():
            messagebox.showerror("Video Size Fit", "请选择视频  ·  Choose a video")
            return
        try:
            mb = float(limit.get())
            byte_limit(mb)
        except ValueError:
            messagebox.showerror("Video Size Fit", "0.05 – 100000 MB")
            return
        dest = filedialog.asksaveasfilename(initialfile=src.stem + "-fit.mp4",
                                            initialdir=str(src.parent), defaultextension=".mp4",
                                            filetypes=[("New MP4", "*.mp4")])
        if not dest:
            return
        silent = mute.get()

        def work():
            try:
                size = compress(src, dest, mb, silent, lambda t: events.put(("progress", t)))
                events.put(("ok", f"已保存  ·  Saved  {size:,} bytes\n{dest}"))
            except Exception as exc:
                events.put(("error", str(exc)))

        for control in controls:
            control.configure(state="disabled")
        bar.start()
        Thread(target=work).start()
        poll()

    label("Video Size Fit", 0, 21)
    label("视频文件   /   Source", 1)
    source = ttk.Entry(panel, textvariable=selected, width=48)
    source.grid(row=2, sticky="ew", ipady=4)
    browse = ttk.Button(panel, text="选择  Browse", command=pick)
    browse.grid(row=2, column=1, padx=(8, 0))
    label("大小上限   /   Limit (MB)", 3)
    field = ttk.Entry(panel, textvariable=limit)
    field.grid(row=4, sticky="ew", ipady=4)
    quiet = ttk.Checkbutton(panel, text="静音  Mute", variable=mute)
    quiet.grid(row=4, column=1)
    save = ttk.Button(panel, text="压缩并另存   /   Compress to new MP4", command=start)
    save.grid(row=5, columnspan=2, sticky="ew", pady=20, ipady=6)
    controls = [source, browse, field, quiet, save]
    bar = ttk.Progressbar(panel, mode="indeterminate")
    bar.grid(row=6, columnspan=2, sticky="ew")
    tk.Label(panel, textvariable=status, bg="#f2f6f5", fg="#14675d", wraplength=460,
             justify="left").grid(row=7, columnspan=2, sticky="w", pady=10)
    root.protocol("WM_DELETE_WINDOW", lambda: root.destroy() if "disabled" not in save.state()
                  else root.bell())
    root.mainloop()


if __name__ == "__main__":
    launch()
