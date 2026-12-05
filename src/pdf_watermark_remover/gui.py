from __future__ import annotations

import queue
import sys
import threading
from pathlib import Path
from tkinter import BooleanVar, StringVar, filedialog, messagebox, ttk

import pikepdf
from tkinterdnd2 import DND_FILES, TkinterDnD

from pdf_watermark_remover.core import remove_watermarks
from pdf_watermark_remover.storage import save_pdf

_RENAME_MODES = (
    "Append suffix",
    "Prepend prefix",
    "Custom name template",
    "Keep original name",
)


def collect_pdf_files(paths: list[Path], recursive: bool = False) -> list[Path]:
    """Collect unique PDF files from file and folder selections."""
    collected: dict[Path, Path] = {}
    for selected in paths:
        path = selected.expanduser()
        if path.is_dir():
            candidates = path.rglob("*") if recursive else path.iterdir()
            for candidate in candidates:
                if candidate.is_file() and candidate.suffix.lower() == ".pdf":
                    collected.setdefault(candidate.resolve(), candidate)
        elif path.is_file() and path.suffix.lower() == ".pdf":
            collected.setdefault(path.resolve(), path)
    return sorted(collected.values(), key=lambda item: str(item).casefold())


def output_filename(source: Path, mode: str, text: str, index: int) -> str:
    if mode == "Append suffix":
        stem = f"{source.stem}{text}"
    elif mode == "Prepend prefix":
        stem = f"{text}{source.stem}"
    elif mode == "Custom name template":
        stem = text.replace("{name}", source.stem).replace("{index}", str(index))
    else:
        stem = source.stem

    if not stem or stem in {".", ".."} or "/" in stem or "\\" in stem:
        raise ValueError(f"Invalid output name for {source.name}")
    return f"{stem}{source.suffix}"


class WatermarkRemoverApp:
    def __init__(self, root: TkinterDnD.Tk) -> None:
        self.root = root
        self.root.title("PDF Watermark Remover")
        self.root.geometry("980x610")
        self.root.minsize(760, 480)

        self.file_items: dict[str, Path] = {}
        self.event_queue: queue.Queue[tuple[str, str, str]] = queue.Queue()
        self.processing = False

        self.destination_mode = StringVar(value="source")
        self.destination_path = StringVar()
        self.rename_mode = StringVar(value="Append suffix")
        self.rename_text = StringVar(value="_cleaned")
        self.recursive = BooleanVar(value=False)
        self.replace_existing = BooleanVar(value=False)
        self.status_text = StringVar(
            value="Drop PDFs or folders here, or use Add files."
        )

        self._build_ui()
        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind("<<Drop>>", self._on_drop)
        self.root.after(100, self._poll_worker)

        startup_paths = [Path(argument) for argument in sys.argv[1:]]
        if startup_paths:
            self.add_paths(startup_paths)

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(1, weight=1)

        heading = ttk.Label(
            outer,
            text="Remove tagged watermarks from local PDFs",
            font=("TkDefaultFont", 15, "bold"),
        )
        heading.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        browser = ttk.LabelFrame(outer, text="Files", padding=8)
        browser.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        browser.columnconfigure(0, weight=1)
        browser.rowconfigure(0, weight=1)

        columns = ("location", "status")
        self.file_list = ttk.Treeview(
            browser,
            columns=columns,
            show="tree headings",
            selectmode="extended",
        )
        self.file_list.heading("#0", text="PDF")
        self.file_list.heading("location", text="Location")
        self.file_list.heading("status", text="Status")
        self.file_list.column("#0", width=170, minwidth=120)
        self.file_list.column("location", width=300, minwidth=120)
        self.file_list.column("status", width=145, minwidth=100)
        self.file_list.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(
            browser, orient="vertical", command=self.file_list.yview
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.file_list.configure(yscrollcommand=scrollbar.set)

        browser_buttons = ttk.Frame(browser)
        browser_buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.add_files_button = ttk.Button(
            browser_buttons, text="Add files...", command=self._choose_files
        )
        self.add_files_button.pack(side="left")
        self.add_folder_button = ttk.Button(
            browser_buttons, text="Add folder...", command=self._choose_folder
        )
        self.add_folder_button.pack(side="left", padx=(6, 0))
        self.remove_button = ttk.Button(
            browser_buttons, text="Remove selected", command=self._remove_selected
        )
        self.remove_button.pack(side="right")
        self.clear_button = ttk.Button(
            browser_buttons, text="Clear list", command=self._clear_list
        )
        self.clear_button.pack(side="right", padx=(0, 6))

        settings = ttk.LabelFrame(outer, text="Settings", padding=10)
        settings.grid(row=1, column=1, sticky="nsew")
        settings.columnconfigure(0, weight=1)

        ttk.Label(settings, text="Destination").grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(
            settings,
            text="Next to each source file",
            variable=self.destination_mode,
            value="source",
            command=self._update_destination_state,
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Radiobutton(
            settings,
            text="Use this folder",
            variable=self.destination_mode,
            value="custom",
            command=self._update_destination_state,
        ).grid(row=2, column=0, sticky="w")

        destination_row = ttk.Frame(settings)
        destination_row.grid(row=3, column=0, sticky="ew", pady=(4, 12))
        destination_row.columnconfigure(0, weight=1)
        self.destination_entry = ttk.Entry(
            destination_row, textvariable=self.destination_path, width=28
        )
        self.destination_entry.grid(row=0, column=0, sticky="ew")
        self.destination_browse_button = ttk.Button(
            destination_row, text="Browse...", command=self._choose_destination
        )
        self.destination_browse_button.grid(row=0, column=1, padx=(5, 0))

        ttk.Label(settings, text="Rename outputs").grid(
            row=4, column=0, sticky="w"
        )
        self.rename_picker = ttk.Combobox(
            settings,
            textvariable=self.rename_mode,
            values=_RENAME_MODES,
            state="readonly",
        )
        self.rename_picker.grid(row=5, column=0, sticky="ew", pady=(4, 0))
        self.rename_picker.bind(
            "<<ComboboxSelected>>", lambda _: self._update_rename_label()
        )
        self.rename_text_label = ttk.Label(settings, text="Suffix")
        self.rename_text_label.grid(row=6, column=0, sticky="w", pady=(8, 0))
        self.rename_entry = ttk.Entry(settings, textvariable=self.rename_text)
        self.rename_entry.grid(row=7, column=0, sticky="ew", pady=(4, 0))
        ttk.Label(
            settings,
            text="Template tokens: {name}, {index}",
            wraplength=230,
        ).grid(row=8, column=0, sticky="w", pady=(4, 10))

        ttk.Checkbutton(
            settings,
            text="Scan subfolders too",
            variable=self.recursive,
        ).grid(row=9, column=0, sticky="w")
        ttk.Checkbutton(
            settings,
            text="Replace existing files",
            variable=self.replace_existing,
        ).grid(row=10, column=0, sticky="w", pady=(4, 0))

        self.process_button = ttk.Button(
            settings,
            text="Remove watermarks",
            command=self._start_processing,
        )
        self.process_button.grid(row=11, column=0, sticky="ew", pady=(16, 0))

        ttk.Label(outer, textvariable=self.status_text).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(10, 0)
        )
        self._update_destination_state()
        self._update_rename_label()

    def _choose_files(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Select PDF files",
            filetypes=(("PDF files", "*.pdf"), ("All files", "*")),
        )
        if selected:
            self.add_paths([Path(item) for item in selected])

    def _choose_folder(self) -> None:
        selected = filedialog.askdirectory(title="Select a folder containing PDFs")
        if selected:
            self.add_paths([Path(selected)])

    def _choose_destination(self) -> None:
        selected = filedialog.askdirectory(title="Choose output folder")
        if selected:
            self.destination_path.set(selected)

    def _on_drop(self, event: object) -> None:
        dropped = self.root.tk.splitlist(getattr(event, "data"))
        self.add_paths([Path(item) for item in dropped])

    def add_paths(self, paths: list[Path]) -> None:
        try:
            files = collect_pdf_files(paths, recursive=self.recursive.get())
        except OSError as error:
            messagebox.showerror("Could not read selection", str(error), parent=self.root)
            return

        added = 0
        existing = {path.resolve() for path in self.file_items.values()}
        for path in files:
            resolved = path.resolve()
            if resolved in existing:
                continue
            item_id = str(len(self.file_items) + 1)
            while item_id in self.file_items:
                item_id = str(int(item_id) + 1)
            self.file_items[item_id] = path
            self.file_list.insert(
                "",
                "end",
                iid=item_id,
                text=path.name,
                values=(str(path.parent), "Ready"),
            )
            existing.add(resolved)
            added += 1

        if added:
            self.status_text.set(f"Added {added} PDF file(s).")
        elif not files:
            self.status_text.set("No PDF files found in that selection.")
        else:
            self.status_text.set("Those PDF files are already in the list.")

    def _remove_selected(self) -> None:
        for item_id in self.file_list.selection():
            self.file_list.delete(item_id)
            self.file_items.pop(item_id, None)

    def _clear_list(self) -> None:
        self.file_list.delete(*self.file_list.get_children())
        self.file_items.clear()

    def _update_destination_state(self) -> None:
        state = "normal" if self.destination_mode.get() == "custom" else "disabled"
        self.destination_entry.configure(state=state)
        self.destination_browse_button.configure(state=state)

    def _update_rename_label(self) -> None:
        labels = {
            "Append suffix": "Suffix",
            "Prepend prefix": "Prefix",
            "Custom name template": "Template",
            "Keep original name": "No rename text needed",
        }
        mode = self.rename_mode.get()
        self.rename_text_label.configure(text=labels.get(mode, "Suffix"))
        self.rename_entry.configure(
            state="disabled" if mode == "Keep original name" else "normal"
        )

    def _start_processing(self) -> None:
        if self.processing:
            return
        sources = list(self.file_items.items())
        if not sources:
            messagebox.showinfo("No files", "Add PDF files before processing.", parent=self.root)
            return
        if self.destination_mode.get() == "custom":
            destination_text = self.destination_path.get().strip()
            if not destination_text:
                messagebox.showerror(
                    "Destination required",
                    "Choose a destination folder.",
                    parent=self.root,
                )
                return
            destination = Path(destination_text).expanduser()
        else:
            destination = None

        mode = self.rename_mode.get()
        rename_text = self.rename_text.get()
        outputs: list[tuple[str, Path, Path]] = []
        seen_outputs: set[Path] = set()
        try:
            for index, (item_id, source) in enumerate(sources, start=1):
                filename = output_filename(source, mode, rename_text, index)
                output_dir = destination if destination is not None else source.parent
                output = (output_dir / filename).expanduser().absolute()
                resolved_output = output.resolve()
                if resolved_output == source.resolve():
                    raise ValueError(f"Output would overwrite its source: {source}")
                if resolved_output in seen_outputs:
                    raise ValueError(f"Multiple inputs map to the same output: {output}")
                seen_outputs.add(resolved_output)
                outputs.append((item_id, source, output))
        except ValueError as error:
            messagebox.showerror("Invalid output settings", str(error), parent=self.root)
            return

        if not self.replace_existing.get():
            existing = [str(output) for _, _, output in outputs if output.exists()]
            if existing:
                sample = "\n".join(existing[:5])
                more = f"\n...and {len(existing) - 5} more" if len(existing) > 5 else ""
                messagebox.showerror(
                    "Output files already exist",
                    f"Choose a different name or destination, or enable replace:\n{sample}{more}",
                    parent=self.root,
                )
                return

        self.processing = True
        self._set_controls_enabled(False)
        self.status_text.set(f"Processing {len(outputs)} PDF file(s)...")
        replace = self.replace_existing.get()
        threading.Thread(
            target=self._process_files,
            args=(outputs, replace),
            daemon=True,
        ).start()

    def _process_files(
        self, files: list[tuple[str, Path, Path]], replace: bool
    ) -> None:
        succeeded = 0
        failed = 0
        for item_id, source, output in files:
            self.event_queue.put(("status", item_id, "Processing..."))
            try:
                with pikepdf.open(source) as pdf:
                    removed = remove_watermarks(pdf)
                    save_pdf(pdf, output, replace=replace)
                self.event_queue.put(
                    ("status", item_id, f"Done - {removed} removed")
                )
                succeeded += 1
            except (OSError, pikepdf.PdfError, ValueError) as error:
                self.event_queue.put(("status", item_id, f"Error: {error}"))
                failed += 1
        self.event_queue.put(("finished", str(succeeded), str(failed)))

    def _poll_worker(self) -> None:
        try:
            while True:
                event, first, second = self.event_queue.get_nowait()
                if event == "status":
                    values = list(self.file_list.item(first, "values"))
                    self.file_list.item(first, values=(values[0], second))
                else:
                    self.processing = False
                    self._set_controls_enabled(True)
                    self.status_text.set(
                        f"Finished: {first} succeeded, {second} failed."
                    )
        except queue.Empty:
            pass
        self.root.after(100, self._poll_worker)

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for widget in (
            self.add_files_button,
            self.add_folder_button,
            self.remove_button,
            self.clear_button,
            self.rename_picker,
            self.process_button,
        ):
            widget.configure(state=state)
        self.destination_entry.configure(
            state=(
                "normal"
                if enabled and self.destination_mode.get() == "custom"
                else "disabled"
            )
        )
        self.destination_browse_button.configure(
            state=(
                "normal"
                if enabled and self.destination_mode.get() == "custom"
                else "disabled"
            )
        )
        self.rename_entry.configure(
            state=(
                "normal"
                if enabled and self.rename_mode.get() != "Keep original name"
                else "disabled"
            )
        )


def main() -> None:
    root = TkinterDnD.Tk()
    WatermarkRemoverApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
