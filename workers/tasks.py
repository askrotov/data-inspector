"""Background tasks. Package workers, file tasks.py.

Every core function runs here without blocking the window.
Task signature: fn(*args, cancel_event, signals, **kwargs).
A task must poll cancel_event inside its loops and report progress
through signals.progress.emit(percent, text), where percent = -1
means an indeterminate progress bar.
"""
import threading
import traceback

from PySide6.QtCore import QObject, QRunnable, Signal, Slot


class WorkerSignals(QObject):
    progress = Signal(int, str)
    result = Signal(object)
    error = Signal(str)
    finished = Signal()


class Worker(QRunnable):
    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()
        self.cancel_event = threading.Event()
        self.setAutoDelete(True)

    def cancel(self) -> None:
        self.cancel_event.set()

    @property
    def cancelled(self) -> bool:
        return self.cancel_event.is_set()

    @Slot()
    def run(self) -> None:
        try:
            result = self.fn(
                *self.args,
                cancel_event=self.cancel_event,
                signals=self.signals,
                **self.kwargs,
            )
        except Exception:
            # Errors are never swallowed: the full traceback goes to the log.
            self.signals.error.emit(traceback.format_exc())
        else:
            if not self.cancelled:
                self.signals.result.emit(result)
        finally:
            self.signals.finished.emit()
