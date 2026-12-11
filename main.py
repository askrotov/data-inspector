"""Entry point. Dependency check, language selection, main window.

The module is importable without side effects so that the console script
declared in pyproject.toml can call run() directly.
"""
import sys


def check_dependencies():
    required = [
        ("PySide6", "PySide6"),
        ("pandas", "pandas"),
        ("numpy", "numpy"),
        ("scipy", "scipy"),
        ("chardet", "chardet"),
        ("matplotlib", "matplotlib"),
    ]
    missing = []
    for module, package in required:
        try:
            __import__(module)
        except ImportError:
            missing.append(package)
    if missing:
        print("Missing packages: " + ", ".join(missing))
        print("Install them with: uv sync   (or pip install -r requirements.txt)")
        sys.exit(1)


def pick_language(argv):
    """Extract --lang before QApplication sees the arguments.

    Priority: command line, DATA_INSPECTOR_LANG, otherwise en.
    """
    import argparse
    import os

    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--lang", choices=["en", "ru"], default=None)
    args, rest = parser.parse_known_args(argv)
    return args.lang or os.environ.get("DATA_INSPECTOR_LANG"), rest


def run(argv=None) -> int:
    """Build and show the main window, return the exit code."""
    check_dependencies()
    argv = sys.argv[1:] if argv is None else list(argv)
    lang, rest = pick_language(argv)

    import i18n
    if lang:
        i18n.set_language(lang)

    from PySide6.QtWidgets import QApplication

    from ui.main_window import MainWindow

    app = QApplication([sys.argv[0]] + rest)
    app.setApplicationName("Data Inspector")
    window = MainWindow()
    window.show()
    return app.exec()


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
