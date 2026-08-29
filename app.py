from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from src.document_generator import find_templates, generate_many, validate_expedient
from src.excel_reader import read_expedients
from src.utils import as_text, open_folder


ROOT = Path(__file__).resolve().parent


class ResolutionApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Generador de resoluciones académicas")
        self.geometry("980x700")
        self.minsize(800, 600)
        self.records: list[dict] = []
        self.modality = ""
        self.events: queue.Queue[tuple] = queue.Queue()
        self.excel_var = tk.StringVar()
        self.templates_var = tk.StringVar(value=str(ROOT / "plantillas"))
        self.output_var = tk.StringVar(value=str(ROOT / "salida"))
        self.modality_var = tk.StringVar(value="No detectada")
        self.progress_var = tk.DoubleVar()
        self._build_ui()
        self.after(100, self._drain_events)

    def _build_ui(self) -> None:
        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        for row, (label, variable, command) in enumerate((
            ("Archivo Excel", self.excel_var, self._choose_excel),
            ("Carpeta de plantillas", self.templates_var, self._choose_templates),
            ("Carpeta de salida", self.output_var, self._choose_output),
        )):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
            ttk.Entry(frame, textvariable=variable).grid(row=row, column=1, sticky="ew", padx=8)
            ttk.Button(frame, text="Examinar…", command=command).grid(row=row, column=2)
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text="Modalidad:").grid(row=3, column=0, sticky="w", pady=(8, 4))
        ttk.Label(frame, textvariable=self.modality_var).grid(row=3, column=1, sticky="w")

        list_frame = ttk.LabelFrame(frame, text="Expedientes (selección múltiple)", padding=8)
        list_frame.grid(row=4, column=0, columnspan=3, sticky="nsew", pady=8)
        frame.rowconfigure(4, weight=1)
        self.listbox = tk.Listbox(list_frame, selectmode=tk.EXTENDED, exportselection=False)
        scrollbar = ttk.Scrollbar(list_frame, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scrollbar.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        actions = ttk.Frame(frame)
        actions.grid(row=5, column=0, columnspan=3, sticky="ew")
        self.validate_button = ttk.Button(actions, text="Validar", command=self._validate)
        self.selected_button = ttk.Button(actions, text="Generar seleccionados", command=lambda: self._generate(False))
        self.all_button = ttk.Button(actions, text="Generar todos", command=lambda: self._generate(True))
        self.open_button = ttk.Button(actions, text="Abrir carpeta de salida", command=self._open_output)
        for button in (self.validate_button, self.selected_button, self.all_button, self.open_button):
            button.pack(side="left", padx=(0, 8))
        self.progress = ttk.Progressbar(frame, variable=self.progress_var, maximum=100)
        self.progress.grid(row=6, column=0, columnspan=3, sticky="ew", pady=8)
        self.messages = tk.Text(frame, height=10, wrap="word", state="disabled")
        self.messages.grid(row=7, column=0, columnspan=3, sticky="nsew")

    def _choose_excel(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("Excel", "*.xlsx")])
        if not path:
            return
        self.excel_var.set(path)
        try:
            self.modality, self.records, warnings = read_expedients(path)
            self.modality_var.set("Maestría" if self.modality == "maestria" else "Segunda especialidad")
            self.listbox.delete(0, tk.END)
            for record in self.records:
                self.listbox.insert(tk.END, f"{as_text(record.get('expediente_id'))} — {as_text(record.get('numero_expediente'))}")
            self._log(f"Se cargaron {len(self.records)} expedientes.")
            for warning in warnings:
                self._log("ADVERTENCIA: " + warning)
        except Exception as exc:
            messagebox.showerror("Error al leer Excel", str(exc))

    def _choose_templates(self) -> None:
        path = filedialog.askdirectory(initialdir=self.templates_var.get())
        if path:
            self.templates_var.set(path)

    def _choose_output(self) -> None:
        path = filedialog.askdirectory(initialdir=self.output_var.get())
        if path:
            self.output_var.set(path)

    def _selected_records(self, all_records: bool) -> list[dict]:
        if all_records:
            return self.records
        return [self.records[index] for index in self.listbox.curselection()]

    def _templates(self) -> dict:
        base = Path(self.templates_var.get())
        modal_folder = base / self.modality
        return find_templates(modal_folder if modal_folder.is_dir() else base, self.modality)

    def _validate(self) -> None:
        records = self._selected_records(False) or self.records
        if not records:
            messagebox.showwarning("Sin datos", "Seleccione primero un archivo Excel.")
            return
        try:
            templates = self._templates()
            for record in records:
                errors, warnings = validate_expedient(record, self.modality, templates)
                exp_id = as_text(record.get("expediente_id"))
                self._log(f"{exp_id}: " + ("VÁLIDO" if not errors else "ERROR: " + "; ".join(errors)))
                for warning in warnings:
                    self._log(f"{exp_id}: ADVERTENCIA: {warning}")
        except Exception as exc:
            messagebox.showerror("Error de validación", str(exc))

    def _generate(self, all_records: bool) -> None:
        records = self._selected_records(all_records)
        if not records:
            messagebox.showwarning("Sin selección", "Seleccione al menos un expediente.")
            return
        try:
            templates = self._templates()
        except Exception as exc:
            messagebox.showerror("Plantillas", str(exc))
            return
        self._set_busy(True)
        self.progress_var.set(0)
        threading.Thread(target=self._worker, args=(records, templates), daemon=True).start()

    def _worker(self, records: list[dict], templates: dict) -> None:
        try:
            results = generate_many(records, self.modality, templates, self.output_var.get(), lambda done, total: self.events.put(("progress", done, total)))
            self.events.put(("done", results))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def _drain_events(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "progress":
                    self.progress_var.set(event[1] * 100 / max(event[2], 1))
                elif event[0] == "done":
                    results = event[1]
                    ok = sum(item.status == "OK" for item in results)
                    self._log(f"Proceso terminado: {ok}/{len(results)} documentos generados.")
                    for item in results:
                        if item.status != "OK":
                            self._log(f"ERROR {item.expediente}/{item.resolution_type}: {item.message}")
                    self._set_busy(False)
                elif event[0] == "error":
                    self._log("ERROR: " + event[1])
                    self._set_busy(False)
        except queue.Empty:
            pass
        self.after(100, self._drain_events)

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for button in (self.validate_button, self.selected_button, self.all_button):
            button.configure(state=state)

    def _log(self, message: str) -> None:
        self.messages.configure(state="normal")
        self.messages.insert(tk.END, message + "\n")
        self.messages.see(tk.END)
        self.messages.configure(state="disabled")

    def _open_output(self) -> None:
        try:
            Path(self.output_var.get()).mkdir(parents=True, exist_ok=True)
            open_folder(self.output_var.get())
        except Exception as exc:
            messagebox.showerror("No se pudo abrir", str(exc))


if __name__ == "__main__":
    ResolutionApp().mainloop()
