import sys
from pathlib import Path
from app_info import NAME,VERSION,ICON,configure_log,report_error


def main():
    sys.excepthook = report_error
    configure_log()
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QIcon
    from ui import Window
    app = QApplication(sys.argv)
    app.setApplicationName(NAME)
    app.setApplicationVersion(VERSION)
    icon = QIcon(str(ICON))
    if icon.pixmap(32,32).isNull():
        raise RuntimeError("缺少应用图标，请重新安装完整软件。")
    app.setWindowIcon(icon)
    if sys.argv[1:2]==["--self-test"]:
        from verify_release import verify
        return verify(app,Path(sys.argv[2]),sys.argv[3])
    window = Window()
    window.show()
    if len(sys.argv) > 1:
        window.import_file(Path(sys.argv[1]))
    if "--regions" in sys.argv[2:]:
        window.inspect.setChecked(True)
    for option in sys.argv[2:]:
        if option.startswith("--language="):
            index = window.language.findData(option.split("=",1)[1])
            if index>=0:
                window.language.setCurrentIndex(index)
        if option.startswith("--edition="):
            index = window.edition.findData(option.split("=",1)[1])
            if index>=0:
                window.edition.setCurrentIndex(index)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
