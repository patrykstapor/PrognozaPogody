"""Okienkowy program z prognozą pogody dla wybranego miasta."""

from __future__ import annotations

import threading
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk
from typing import Any

from weather import WeatherError, get_forecast


WEEKDAYS = (
    "poniedziałek",
    "wtorek",
    "środa",
    "czwartek",
    "piątek",
    "sobota",
    "niedziela",
)


class WeatherApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("PrognozaPogody")
        self.geometry("760x480")
        self.minsize(640, 400)
        self.configure(bg="#0f172a")

        self._busy = False
        self._build_style()
        self._build_ui()
        self.city_entry.focus_set()

    def _build_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("App.TFrame", background="#0f172a")
        style.configure(
            "Title.TLabel",
            background="#0f172a",
            foreground="#f8fafc",
            font=("Segoe UI", 18, "bold"),
        )
        style.configure(
            "Hint.TLabel",
            background="#0f172a",
            foreground="#94a3b8",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Status.TLabel",
            background="#0f172a",
            foreground="#cbd5e1",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Search.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 6),
        )
        style.configure(
            "Forecast.Treeview",
            background="#111827",
            fieldbackground="#111827",
            foreground="#f8fafc",
            rowheight=28,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Forecast.Treeview.Heading",
            background="#1e293b",
            foreground="#e2e8f0",
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Forecast.Treeview", background=[("selected", "#1d4ed8")])

    def _build_ui(self) -> None:
        root = ttk.Frame(self, style="App.TFrame", padding=20)
        root.pack(fill="both", expand=True)

        ttk.Label(root, text="Prognoza pogody", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            root,
            text="Wpisz miasto i sprawdź prognozę na najbliższe dni.",
            style="Hint.TLabel",
        ).pack(anchor="w", pady=(4, 16))

        controls = ttk.Frame(root, style="App.TFrame")
        controls.pack(fill="x")

        ttk.Label(controls, text="Miasto", style="Hint.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(controls, text="Dni", style="Hint.TLabel").grid(
            row=0, column=1, sticky="w", padx=(12, 0)
        )

        self.city_var = tk.StringVar()
        self.city_entry = ttk.Entry(controls, textvariable=self.city_var, font=("Segoe UI", 11))
        self.city_entry.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.city_entry.bind("<Return>", lambda _event: self.search())

        self.days_var = tk.StringVar(value="7")
        self.days_box = ttk.Combobox(
            controls,
            textvariable=self.days_var,
            values=[str(day) for day in range(1, 8)],
            state="readonly",
            width=6,
            font=("Segoe UI", 11),
        )
        self.days_box.grid(row=1, column=1, sticky="w", padx=(12, 0), pady=(4, 0))

        self.search_button = ttk.Button(
            controls,
            text="Pokaż prognozę",
            style="Search.TButton",
            command=self.search,
        )
        self.search_button.grid(row=1, column=2, sticky="e", padx=(12, 0), pady=(4, 0))
        controls.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(value="Podaj miasto, np. Warszawa.")
        ttk.Label(root, textvariable=self.status_var, style="Status.TLabel").pack(
            anchor="w", pady=(16, 8)
        )

        table_frame = ttk.Frame(root, style="App.TFrame")
        table_frame.pack(fill="both", expand=True)

        columns = ("date", "weather", "t_min", "t_max", "rain", "wind")
        self.table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            style="Forecast.Treeview",
        )
        headings = {
            "date": "Dzień",
            "weather": "Pogoda",
            "t_min": "Min",
            "t_max": "Max",
            "rain": "Opady",
            "wind": "Wiatr",
        }
        widths = {
            "date": 160,
            "weather": 200,
            "t_min": 70,
            "t_max": 70,
            "rain": 80,
            "wind": 90,
        }
        for column in columns:
            self.table.heading(column, text=headings[column])
            anchor = "w" if column in {"date", "weather"} else "center"
            self.table.column(column, width=widths[column], anchor=anchor)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def search(self) -> None:
        if self._busy:
            return

        city = self.city_var.get().strip()
        if not city:
            messagebox.showinfo("PrognozaPogody", "Podaj nazwę miasta.")
            self.city_entry.focus_set()
            return

        try:
            days = int(self.days_var.get())
        except ValueError:
            days = 7

        self._set_busy(True, f"Pobieram prognozę dla: {city}...")
        thread = threading.Thread(
            target=self._load_forecast,
            args=(city, days),
            daemon=True,
        )
        thread.start()

    def _load_forecast(self, city: str, days: int) -> None:
        try:
            forecast = get_forecast(city, days=days)
        except WeatherError as exc:
            message = str(exc)
            self.after(0, lambda message=message: self._show_error(message))
            return
        except Exception:
            self.after(0, lambda: self._show_error("Wystąpił nieoczekiwany błąd."))
            return
        self.after(0, lambda forecast=forecast: self._show_forecast(forecast))

    def _show_forecast(self, forecast: dict[str, Any]) -> None:
        self._clear_table()
        for row in forecast["days"]:
            self.table.insert(
                "",
                "end",
                values=(
                    _format_day(row["date"]),
                    row["description"],
                    _format_temp(row["t_min"]),
                    _format_temp(row["t_max"]),
                    _format_unit(row["precipitation"], " mm"),
                    _format_unit(row["wind"], " km/h"),
                ),
            )
        self._set_busy(False, f"Prognoza dla: {forecast['location']}")

    def _show_error(self, message: str) -> None:
        self._clear_table()
        self._set_busy(False, message)
        messagebox.showerror("PrognozaPogody", message)

    def _set_busy(self, busy: bool, status: str) -> None:
        self._busy = busy
        self.status_var.set(status)
        state = "disabled" if busy else "normal"
        self.search_button.configure(state=state)
        self.city_entry.configure(state=state)
        self.days_box.configure(state="disabled" if busy else "readonly")

    def _clear_table(self) -> None:
        for item in self.table.get_children():
            self.table.delete(item)


def _format_day(iso_date: str) -> str:
    try:
        year, month, day = (int(part) for part in iso_date.split("-"))
        weekday = WEEKDAYS[date(year, month, day).weekday()]
        return f"{weekday}, {day:02d}.{month:02d}"
    except ValueError:
        return iso_date


def _format_temp(value: Any) -> str:
    if value is None:
        return "brak"
    return f"{value:g}°C"


def _format_unit(value: Any, suffix: str) -> str:
    if value is None:
        return "brak"
    return f"{value:g}{suffix}"


def main() -> None:
    app = WeatherApp()
    app.mainloop()


if __name__ == "__main__":
    main()
