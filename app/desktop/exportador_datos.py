import csv
from datetime import datetime
from pathlib import Path
from PyQt6.QtCore import QSettings


COLUMNAS_CSV = [
    "timestamp_iso",
    "tiempo_seg",
    "rpm1",
    "pot1",
    "masa_kg",
    "diametro_cm",
]


class ExportadorDatos:
    """Gestiona la carpeta destino, escritura en tiempo real y lectura de sesiones CSV."""

    def __init__(self):
        self._settings = QSettings("BancoPotencia", "AppPyQt")
        carpeta_guardada = self._settings.value("export/carpeta", "", type=str)
        self._carpeta = carpeta_guardada if carpeta_guardada and Path(carpeta_guardada).is_dir() else ""

        self._archivo = None
        self._writer = None
        self._ruta_actual: Path | None = None
        self._muestras = 0
        self._masa_kg: float | None = None
        self._diametro_cm: float | None = None

    def obtener_carpeta(self) -> str:
        return self._carpeta

    def establecer_carpeta(self, carpeta: str):
        self._carpeta = carpeta.strip()
        self._settings.setValue("export/carpeta", self._carpeta)

    def esta_grabando(self) -> bool:
        return self._archivo is not None and not self._archivo.closed

    def obtener_ruta_actual(self) -> str | None:
        return str(self._ruta_actual) if self._ruta_actual else None

    def obtener_muestras(self) -> int:
        return self._muestras

    def iniciar_archivo(
        self, masa_kg: float | None = None, diametro_cm: float | None = None
    ) -> str:
        """Crea un nuevo archivo CSV con marca de tiempo en la carpeta configurada."""
        if not self._carpeta:
            raise ValueError("No se ha seleccionado una carpeta de exportación.")

        if self.esta_grabando():
            self.cerrar_archivo()

        carpeta_path = Path(self._carpeta)
        carpeta_path.mkdir(parents=True, exist_ok=True)

        nombre = f"sesion_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self._ruta_actual = carpeta_path / nombre
        self._masa_kg = masa_kg
        self._diametro_cm = diametro_cm
        self._muestras = 0

        self._archivo = open(self._ruta_actual, mode="w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._archivo)
        self._writer.writerow(COLUMNAS_CSV)
        self._archivo.flush()
        return str(self._ruta_actual)

    def registrar_muestra(
        self, timestamp_iso: str, tiempo_seg: float, rpm1: float, pot1: float
    ):
        """Escribe una fila de datos y la vacía al disco de forma segura."""
        if not self.esta_grabando() or self._writer is None or self._archivo is None:
            return

        self._writer.writerow(
            [
                timestamp_iso,
                f"{tiempo_seg:.3f}",
                f"{rpm1:.3f}",
                f"{pot1:.3f}",
                "" if self._masa_kg is None else f"{self._masa_kg:.4f}",
                "" if self._diametro_cm is None else f"{self._diametro_cm:.4f}",
            ]
        )
        self._archivo.flush()
        self._muestras += 1

    def cerrar_archivo(self) -> tuple[str | None, int]:
        """Cierra el CSV activo. Si no hubo muestras, elimina el archivo vacío."""
        if not self.esta_grabando():
            return None, 0

        ruta = self._ruta_actual
        muestras = self._muestras

        try:
            self._archivo.flush()
            self._archivo.close()
        finally:
            self._archivo = None
            self._writer = None
            self._ruta_actual = None
            self._muestras = 0

        if ruta is not None and muestras == 0 and ruta.exists():
            try:
                ruta.unlink()
            except OSError:
                pass
            return None, 0

        return (str(ruta) if ruta else None), muestras

    @staticmethod
    def cargar_csv(ruta: str) -> dict:
        """Lee un archivo CSV exportado y devuelve sus series listas para graficar."""
        ruta_path = Path(ruta)
        if not ruta_path.is_file():
            raise FileNotFoundError(f"No se encontró el archivo: {ruta}")

        timestamps: list[str] = []
        tiempo_seg: list[float] = []
        rpm1: list[float] = []
        pot1: list[float] = []
        masa_kg: float | None = None
        diametro_cm: float | None = None

        with open(ruta_path, mode="r", newline="", encoding="utf-8") as archivo:
            reader = csv.DictReader(archivo)
            if reader.fieldnames is None:
                raise ValueError("El archivo CSV está vacío o no tiene encabezados.")

            columnas_requeridas = {"tiempo_seg", "rpm1", "pot1"}
            if not columnas_requeridas.issubset(set(reader.fieldnames)):
                faltantes = ", ".join(sorted(columnas_requeridas - set(reader.fieldnames)))
                raise ValueError(
                    f"Formato CSV inválido. Faltan columnas requeridas: {faltantes}"
                )

            for fila in reader:
                try:
                    t = float(fila["tiempo_seg"])
                    r = float(fila["rpm1"])
                    p = float(fila["pot1"])
                except (TypeError, ValueError):
                    continue

                timestamps.append(fila.get("timestamp_iso", ""))
                tiempo_seg.append(t)
                rpm1.append(r)
                pot1.append(p)

                if masa_kg is None and fila.get("masa_kg"):
                    try:
                        masa_kg = float(fila["masa_kg"])
                    except ValueError:
                        pass
                if diametro_cm is None and fila.get("diametro_cm"):
                    try:
                        diametro_cm = float(fila["diametro_cm"])
                    except ValueError:
                        pass

        if not tiempo_seg:
            raise ValueError("El archivo CSV no contiene muestras numéricas válidas.")

        return {
            "ruta": str(ruta_path),
            "timestamps": timestamps,
            "tiempo_seg": tiempo_seg,
            "rpm1": rpm1,
            "pot1": pot1,
            "masa_kg": masa_kg,
            "diametro_cm": diametro_cm,
        }
