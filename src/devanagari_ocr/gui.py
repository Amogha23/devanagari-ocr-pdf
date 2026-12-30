"""Lightweight Tkinter desktop GUI for devanagari-ocr-pdf."""

from __future__ import annotations

import os
import queue
import sys
import threading
from pathlib import Path

from devanagari_ocr import __version__
from devanagari_ocr.pipeline import ConversionCancelled, ConversionOptions, convert_pdf

LANGUAGE_PRESETS = [
    "hin+eng",
    "hin",
    "mar+eng",
    "mar",
    "san+eng",
    "san",
    "nep",
    "Devanagari",
]


def has_display() -> bool:
    """Return True if a graphical display appears available."""
    if os.name == "nt" or sys.platform == "darwin":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def launch_gui() -> int:
    """Open the Tkinter desktop window; gracefully return non-zero if headless."""
    if not has_display():
        print(
            "Error: No graphical display detected ($DISPLAY is not set). "
            "Run with CLI arguments instead (try `--help`).",
            file=sys.stderr,
        )
        return 1

    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except ImportError as exc:
        print(
            f"Error: Tkinter is not available ({exc}). Use the CLI interface instead.",
            file=sys.stderr,
        )
        return 1

    root = tk.Tk()
    root.title(f"Devanagari OCR Image-PDF to Text-PDF v{__version__}")
    root.geometry("680x500")
    root.minsize(600, 440)

    input_var = tk.StringVar()
    output_var = tk.StringVar()
    lang_var = tk.StringVar(value="hin+eng")
    dpi_var = tk.StringVar(value="300")
    layout_var = tk.StringVar(value="page")
    threshold_var = tk.StringVar(value="otsu")
    deskew_var = tk.BooleanVar(value=True)
    fix_danda_var = tk.BooleanVar(value=False)
    save_txt_var = tk.BooleanVar(value=False)
    status_var = tk.StringVar(value="Ready.")

    event_queue: queue.Queue[tuple[str, object]] = queue.Queue()
    cancel_event = threading.Event()
    worker_thread: dict[str, threading.Thread | None] = {"thread": None}

    main = ttk.Frame(root, padding=14)
    main.pack(fill=tk.BOTH, expand=True)
    main.columnconfigure(1, weight=1)

    def browse_input() -> None:
        selected = filedialog.askopenfilename(
            title="Select scanned Devanagari PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        if selected:
            input_var.set(selected)
            src = Path(selected)
            if not output_var.get().strip():
                output_var.set(str(src.with_name(f"{src.stem}_text.pdf")))

    def browse_output() -> None:
        selected = filedialog.asksaveasfilename(
            title="Save clean Devanagari text PDF as",
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
        )
        if selected:
            output_var.set(selected)

    def log(msg: str) -> None:
        log_text.configure(state=tk.NORMAL)
        log_text.insert(tk.END, msg + "\n")
        log_text.see(tk.END)
        log_text.configure(state=tk.DISABLED)

    # File pickers
    ttk.Label(main, text="Input PDF:").grid(row=0, column=0, sticky=tk.W, pady=4)
    ttk.Entry(main, textvariable=input_var).grid(row=0, column=1, sticky=tk.EW, padx=6, pady=4)
    ttk.Button(main, text="Browse...", command=browse_input).grid(row=0, column=2, pady=4)

    ttk.Label(main, text="Output PDF:").grid(row=1, column=0, sticky=tk.W, pady=4)
    ttk.Entry(main, textvariable=output_var).grid(row=1, column=1, sticky=tk.EW, padx=6, pady=4)
    ttk.Button(main, text="Save As...", command=browse_output).grid(row=1, column=2, pady=4)

    # Options row
    opts = ttk.LabelFrame(main, text="OCR & Output Options", padding=10)
    opts.grid(row=2, column=0, columnspan=3, sticky=tk.EW, pady=10)
    for col in (1, 3):
        opts.columnconfigure(col, weight=1)

    ttk.Label(opts, text="Language:").grid(row=0, column=0, sticky=tk.W, padx=(0, 6), pady=4)
    ttk.Combobox(opts, textvariable=lang_var, values=LANGUAGE_PRESETS, width=16).grid(
        row=0, column=1, sticky=tk.W, pady=4
    )

    ttk.Label(opts, text="DPI:").grid(row=0, column=2, sticky=tk.W, padx=(16, 6), pady=4)
    ttk.Combobox(opts, textvariable=dpi_var, values=["200", "300", "400"], state="readonly", width=10).grid(
        row=0, column=3, sticky=tk.W, pady=4
    )

    ttk.Label(opts, text="Layout:").grid(row=1, column=0, sticky=tk.W, padx=(0, 6), pady=4)
    ttk.Combobox(opts, textvariable=layout_var, values=["page", "flow"], state="readonly", width=16).grid(
        row=1, column=1, sticky=tk.W, pady=4
    )

    ttk.Label(opts, text="Threshold:").grid(row=1, column=2, sticky=tk.W, padx=(16, 6), pady=4)
    ttk.Combobox(
        opts, textvariable=threshold_var, values=["otsu", "adaptive", "none"], state="readonly", width=10
    ).grid(row=1, column=3, sticky=tk.W, pady=4)

    checks = ttk.Frame(opts)
    checks.grid(row=2, column=0, columnspan=4, sticky=tk.W, pady=(6, 0))
    ttk.Checkbutton(checks, text="Auto deskew", variable=deskew_var).pack(side=tk.LEFT, padx=(0, 14))
    ttk.Checkbutton(checks, text="Fix | → । danda", variable=fix_danda_var).pack(side=tk.LEFT, padx=(0, 14))
    ttk.Checkbutton(checks, text="Also save UTF-8 .txt sidecar", variable=save_txt_var).pack(side=tk.LEFT)

    # Progress & buttons
    progress = ttk.Progressbar(main, mode="determinate", maximum=100)
    progress.grid(row=3, column=0, columnspan=3, sticky=tk.EW, pady=(4, 2))
    ttk.Label(main, textvariable=status_var).grid(row=4, column=0, columnspan=3, sticky=tk.W, pady=(0, 6))

    btn_row = ttk.Frame(main)
    btn_row.grid(row=5, column=0, columnspan=3, sticky=tk.E, pady=(0, 8))

    def set_running(running: bool) -> None:
        convert_btn.configure(state=tk.DISABLED if running else tk.NORMAL)
        cancel_btn.configure(state=tk.NORMAL if running else tk.DISABLED)

    def start_conversion() -> None:
        in_str = input_var.get().strip()
        out_str = output_var.get().strip()
        if not in_str:
            messagebox.showwarning("Missing input", "Please select an input scanned PDF file.")
            return
        if not out_str:
            out_path = Path(in_str).with_name(f"{Path(in_str).stem}_text.pdf")
            out_str = str(out_path)
            output_var.set(out_str)

        options = ConversionOptions(
            input_pdf=Path(in_str),
            output_pdf=Path(out_str),
            lang=lang_var.get().strip() or "hin+eng",
            dpi=int(dpi_var.get()),
            layout=layout_var.get(),
            threshold=threshold_var.get(),
            deskew=deskew_var.get(),
            fix_danda=fix_danda_var.get(),
            save_txt=save_txt_var.get(),
        )

        cancel_event.clear()
        progress["value"] = 0
        status_var.set("Starting OCR...")
        log(f"Converting: {options.input_pdf} -> {options.output_pdf} (lang={options.lang})")
        set_running(True)

        def worker() -> None:
            try:
                result = convert_pdf(
                    options,
                    progress_callback=lambda cur, tot, msg: event_queue.put(("progress", (cur, tot, msg))),
                    cancel_event=cancel_event,
                )
                event_queue.put(("done", result))
            except ConversionCancelled:
                event_queue.put(("cancelled", None))
            except Exception as exc:
                event_queue.put(("error", str(exc)))

        t = threading.Thread(target=worker, daemon=True)
        worker_thread["thread"] = t
        t.start()

    def cancel_conversion() -> None:
        cancel_event.set()
        status_var.set("Cancelling after current page...")

    convert_btn = ttk.Button(btn_row, text="Convert to Text PDF", command=start_conversion)
    convert_btn.pack(side=tk.LEFT, padx=(0, 8))
    cancel_btn = ttk.Button(btn_row, text="Cancel", command=cancel_conversion, state=tk.DISABLED)
    cancel_btn.pack(side=tk.LEFT)

    # Log output
    log_frame = ttk.LabelFrame(main, text="Log", padding=6)
    log_frame.grid(row=6, column=0, columnspan=3, sticky=tk.NSEW)
    main.rowconfigure(6, weight=1)
    log_text = tk.Text(log_frame, height=8, wrap=tk.WORD, state=tk.DISABLED)
    scrollbar = ttk.Scrollbar(log_frame, command=log_text.yview)
    log_text.configure(yscrollcommand=scrollbar.set)
    log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def poll_queue() -> None:
        while True:
            try:
                kind, payload = event_queue.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                cur, tot, msg = payload  # type: ignore[misc]
                pct = (cur / tot * 100.0) if tot else 0.0
                progress["value"] = pct
                status_var.set(msg)
                log(f"[{cur}/{tot}] {msg}")
            elif kind == "done":
                res = payload
                progress["value"] = 100
                summary = (
                    f"Done: {res.pages_processed} page(s), {res.total_words} words, "  # type: ignore[attr-defined]
                    f"{res.mean_confidence:.1f}% avg conf ({res.elapsed_seconds:.1f}s)"  # type: ignore[attr-defined]
                )
                status_var.set(summary)
                log(summary)
                log(f"Saved: {res.output_pdf}")  # type: ignore[attr-defined]
                set_running(False)
                messagebox.showinfo("Conversion complete", f"Saved text PDF to:\n{res.output_pdf}")  # type: ignore[attr-defined]
            elif kind == "cancelled":
                status_var.set("Cancelled.")
                log("Conversion cancelled by user.")
                set_running(False)
            elif kind == "error":
                status_var.set("Error.")
                log(f"ERROR: {payload}")
                set_running(False)
                messagebox.showerror("Conversion error", str(payload))
        root.after(100, poll_queue)

    root.after(100, poll_queue)
    root.mainloop()
    return 0
