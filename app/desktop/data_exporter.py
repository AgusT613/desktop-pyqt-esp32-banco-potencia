import csv
from datetime import datetime
from pathlib import Path
from PyQt6.QtCore import QSettings


CSV_COLUMNS = [
    "timestamp_iso",
    "elapsed_s",
    "rpm1",
    "power1",
    "mass_kg",
    "diameter_cm",
]


class DataExporter:
    """Manage export destination folder, real-time CSV writing, and CSV loading."""

    def __init__(self):
        self._settings = QSettings("PowerBench", "AppPyQt")
        saved_folder = self._settings.value("export/folder", "", type=str)
        self._folder = (
            saved_folder if saved_folder and Path(saved_folder).is_dir() else ""
        )

        self._file = None
        self._writer = None
        self._current_path: Path | None = None
        self._sample_count = 0
        self._mass_kg: float | None = None
        self._diameter_cm: float | None = None

    def get_folder(self) -> str:
        return self._folder

    def set_folder(self, folder: str):
        self._folder = folder.strip()
        self._settings.setValue("export/folder", self._folder)

    def is_recording(self) -> bool:
        return self._file is not None and not self._file.closed

    def get_current_path(self) -> str | None:
        return str(self._current_path) if self._current_path else None

    def get_sample_count(self) -> int:
        return self._sample_count

    def start_file(
        self, mass_kg: float | None = None, diameter_cm: float | None = None
    ) -> str:
        """Create a new timestamped CSV session file inside the configured folder."""
        if not self._folder:
            raise ValueError("No se ha seleccionado una carpeta de exportación.")

        if self.is_recording():
            self.close_file()

        folder_path = Path(self._folder)
        folder_path.mkdir(parents=True, exist_ok=True)

        filename = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self._current_path = folder_path / filename
        self._mass_kg = mass_kg
        self._diameter_cm = diameter_cm
        self._sample_count = 0

        self._file = open(self._current_path, mode="w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        self._writer.writerow(CSV_COLUMNS)
        self._file.flush()
        return str(self._current_path)

    def record_sample(
        self, timestamp_iso: str, elapsed_s: float, rpm1: float, power1: float
    ):
        """Append a single telemetry row and flush to disk."""
        if not self.is_recording() or self._writer is None or self._file is None:
            return

        self._writer.writerow(
            [
                timestamp_iso,
                f"{elapsed_s:.3f}",
                f"{rpm1:.3f}",
                f"{power1:.3f}",
                "" if self._mass_kg is None else f"{self._mass_kg:.4f}",
                "" if self._diameter_cm is None else f"{self._diameter_cm:.4f}",
            ]
        )
        self._file.flush()
        self._sample_count += 1

    def close_file(self) -> tuple[str | None, int]:
        """Close the active CSV file and remove it if zero samples were written."""
        if not self.is_recording():
            return None, 0

        path = self._current_path
        samples = self._sample_count

        try:
            self._file.flush()
            self._file.close()
        finally:
            self._file = None
            self._writer = None
            self._current_path = None
            self._sample_count = 0

        if path is not None and samples == 0 and path.exists():
            try:
                path.unlink()
            except OSError:
                pass
            return None, 0

        return (str(path) if path else None), samples

    @staticmethod
    def load_csv(path: str) -> dict:
        """Read an exported CSV session file and return series ready for plotting."""
        file_path = Path(path)
        if not file_path.is_file():
            raise FileNotFoundError(f"No se encontró el archivo: {path}")

        timestamps: list[str] = []
        elapsed_s: list[float] = []
        rpm1: list[float] = []
        power1: list[float] = []
        mass_kg: float | None = None
        diameter_cm: float | None = None

        with open(file_path, mode="r", newline="", encoding="utf-8") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise ValueError("El archivo CSV está vacío o no tiene encabezados.")

            required_columns = {"elapsed_s", "rpm1", "power1"}
            if not required_columns.issubset(set(reader.fieldnames)):
                missing = ", ".join(sorted(required_columns - set(reader.fieldnames)))
                raise ValueError(
                    f"Formato CSV inválido. Faltan columnas requeridas: {missing}"
                )

            for row in reader:
                try:
                    elapsed = float(row["elapsed_s"])
                    rpm = float(row["rpm1"])
                    power = float(row["power1"])
                except (TypeError, ValueError):
                    continue

                timestamps.append(row.get("timestamp_iso", ""))
                elapsed_s.append(elapsed)
                rpm1.append(rpm)
                power1.append(power)

                if mass_kg is None and row.get("mass_kg"):
                    try:
                        mass_kg = float(row["mass_kg"])
                    except ValueError:
                        pass
                if diameter_cm is None and row.get("diameter_cm"):
                    try:
                        diameter_cm = float(row["diameter_cm"])
                    except ValueError:
                        pass

        if not elapsed_s:
            raise ValueError("El archivo CSV no contiene muestras numéricas válidas.")

        return {
            "path": str(file_path),
            "timestamps": timestamps,
            "elapsed_s": elapsed_s,
            "rpm1": rpm1,
            "power1": power1,
            "mass_kg": mass_kg,
            "diameter_cm": diameter_cm,
        }
