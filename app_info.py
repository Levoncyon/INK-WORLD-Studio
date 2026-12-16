from pathlib import Path
import logging
from logging.handlers import RotatingFileHandler
import os
import sys

NAME = "INK WORLD Studio"
VERSION = "1.0"
ICON = Path(__file__).resolve().parent / "assets" / "studio.ico"


def configure_log():
    folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "INK WORLD" / "logs"
    try:
        folder.mkdir(exist_ok=True, parents=True)
        handler = RotatingFileHandler(folder / "studio.log",maxBytes=524288,
                                      backupCount=2,encoding="utf-8")
        logging.basicConfig(handlers=[handler],level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
        logging.info("%s %s started, frozen=%s",NAME,VERSION,getattr(sys,"frozen",False))
    except OSError:
        logging.basicConfig(handlers=[logging.NullHandler()])


def report_error(kind,exc,tb):
    logging.error("Unhandled exception",exc_info=(kind,exc,tb))
    message = f"程序遇到错误。请检查安装文件是否完整。\n{kind.__name__}: {exc}"
    if sys.platform=="win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,message,NAME,0x10)
    elif sys.stderr:
        sys.__excepthook__(kind,exc,tb)
