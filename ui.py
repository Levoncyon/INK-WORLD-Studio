from concurrent.futures import ThreadPoolExecutor
import logging
from app_info import NAME,VERSION,ICON
from appearance import THEME,Combo,ParameterSlider,glyph,label,rule,section,field,slider_row
from PySide6.QtGui import QIcon
from PySide6.QtCore import QSize
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QColor, QImage, QPixmap, QShortcut,QKeySequence
from PySide6.QtWidgets import QApplication,QInputDialog,QSpinBox
from studio import Presets,Comparison,clipboard_rgb
from PySide6.QtWidgets import (QWidget, QLabel, QPushButton, QSlider, QHBoxLayout,
    QVBoxLayout, QFileDialog, QColorDialog, QMessageBox, QSizePolicy, QScrollArea, QCheckBox)
from image_processor import load, preview
from tonal_analyzer import analyze
from hatching_engine import Settings, STYLES
from renderer import render, save_png
from regions import partition
from region_panel import RegionPanel
from structure_view import visualize
from image_modes import detect, MODES
from languages import LANGUAGES, PATTERNS, preset


def prepare(path,profile="auto"):
    rgb = load(path) if isinstance(path,(Path,str)) else path
    if profile=="auto":
        profile = detect(rgb)
    small = preview(rgb,1920 if profile=="pixel" and rgb.shape[0]*rgb.shape[1]<=2100000 else 1400)
    return rgb, small, analyze(small,profile)


def prepare_document(path,precision=60,merge=50,profile="auto"):
    data = prepare(path,profile)
    return data,partition(data[1],data[2],precision,merge)


def load_document(path,precision,merge,choice):
    rgb = clipboard_rgb(path) if isinstance(path,QImage) else load(path)
    detected = detect(rgb)
    return detected,prepare_document(rgb,precision,merge,detected if choice=="auto" else choice)


def export(path, rgb, cached, settings, part=None):
    profile = part.maps.profile if part else "photo"
    save_png(path, render(cached if cached is not None else analyze(rgb,profile), settings, partition=part))
    return str(path)


class Window(QWidget):
    def __init__(self,preset_path=None):
        super().__init__()
        self.setWindowTitle(f"{NAME}  {VERSION}")
        self.setAcceptDrops(True)
        self.presets = Presets(preset_path)
        self.comparison = Comparison()
        self.reference = None
        self.ready_version = -1
        available = self.screen().availableGeometry()
        self.resize(min(1220,available.width()-36),min(840,available.height()-58))
        self.setWindowIcon(QIcon(str(ICON)))
        self.pool = ThreadPoolExecutor(2)
        self.jobs = {}
        self.data = self.result = None
        self.version = 0
        self.defaults = Settings()
        self.paper = self.defaults.paper
        self.setStyleSheet(THEME)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        header = QWidget()
        header.setObjectName("header")
        top = QHBoxLayout(header)
        top.setContentsMargins(18,0,16,0)
        top.setSpacing(5)
        header.setFixedHeight(66)
        layout.addWidget(header)
        stamp = QLabel()
        stamp.setPixmap(self.windowIcon().pixmap(QSize(46,46),self.devicePixelRatioF()))
        top.addWidget(stamp)
        top.addSpacing(5)
        top.addWidget(label("INK WORLD","brand"))
        self.about = QPushButton()
        self.about.setToolTip(f"关于 {NAME}  {VERSION}")
        self.about.setAccessibleName("关于")
        self.about.clicked.connect(self.show_about)
        top.addWidget(self.about)
        top.addStretch()
        self.open = QPushButton("导入图片")
        self.original = QPushButton("查看原图")
        self.original.setCheckable(True)
        self.save = QPushButton("导出 PNG")
        self.save.setObjectName("save")
        self.inspect = QPushButton("区域分析")
        self.compare = Combo()
        self.compare.addItems(["单图预览","原图分屏","风格分屏"])
        self.compare.model().item(2).setEnabled(False)
        self.pin = QPushButton("固定左图")
        self.pin.setEnabled(False)
        self.pin.setToolTip("固定当前版画到左侧，然后选择另一种风格进行对照")
        self.pin.clicked.connect(self.freeze)
        self.compare.currentIndexChanged.connect(self.compare_changed)
        self.inspect.setCheckable(True)
        for b,key in ((self.about,"about"),(self.inspect,"region"),(self.original,"original"),
                      (self.pin,"pin"),(self.open,"open"),(self.save,"export")):
            b.setIcon(glyph(key,"#15201b" if b is self.save else "#d6c39f"))
            b.setIconSize(QSize(17,17))
            if b not in (self.save,self.open):
                b.setObjectName("tool")
        self.open.setToolTip("导入图片   Ctrl + O")
        self.save.setToolTip("导出完整图像   Ctrl + S")
        self.compare.setFixedWidth(106)
        for b in (self.inspect,self.original,self.compare,self.pin,rule(True),self.open,self.save):
            top.addWidget(b)
        self.original.toggled.connect(lambda on:self.original.setText("返回版画" if on else "查看原图"))
        self.save.setEnabled(False)
        self.original.setEnabled(False)
        self.open.clicked.connect(self.choose)
        self.original.toggled.connect(self.display)
        self.save.clicked.connect(self.destination)
        body = QHBoxLayout()
        body.setSpacing(0)
        layout.addLayout(body, 1)
        panel = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(282)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.verticalScrollBar().setSingleStep(24)
        scroll.setWidget(panel)
        self.scroll = scroll
        body.addWidget(scroll)
        controls = QVBoxLayout(panel)
        controls.setContentsMargins(16,10,14,14)
        controls.setSpacing(6)
        self.profile_cache = {}
        self.origin = self.defaults.origin
        section(controls,"艺术风格")
        self.language,self.pattern = Combo(),Combo()
        self.language.setObjectName("language")
        for combo,items in ((self.language,LANGUAGES),(self.pattern,PATTERNS)):
            for key,caption in items.items():
                combo.addItem(caption,key)
        self.language.setItemText(0,"自定义")
        controls.addWidget(self.language)
        row = QHBoxLayout()
        self.store_button = QPushButton("保存预设")
        self.library = QPushButton("我的预设")
        self.store_button.setIcon(glyph("book"))
        self.library.setIcon(glyph("library"))
        self.store_button.clicked.connect(self.save_style)
        self.library.clicked.connect(self.manage_styles)
        row.addWidget(self.store_button)
        row.addWidget(self.library)
        controls.addLayout(row)
        field(controls,"排线类型",self.pattern)
        self.pick_center = QPushButton("点选放射中心")
        self.pick_center.setCheckable(True)
        self.pick_center.hide()
        controls.addWidget(self.pick_center)
        self.edition = Combo()
        for code,title in (("faithful","忠实版画"),("bold","强对比版画"),
                           ("art","艺术重构"),("p13","原版渲染 · P1.3")):
            self.edition.addItem(title,code)
        field(controls,"明暗处理",self.edition)
        self.plate_button = QPushButton("展开块面与刻线")
        self.plate_button.setCheckable(True)
        controls.addWidget(self.plate_button)
        self.plate_panel = QWidget()
        plate_box = QVBoxLayout(self.plate_panel)
        plate_box.setContentsMargins(0,0,0,4)
        self.plate_sliders = {}
        for key,title in (("black","黑色块面强度"),("white","白色留白强度"),
                          ("positive","正向排线比例"),("negative","负向排线比例"),
                          ("midtones","中间调保留"),("rebuild","艺术重构程度"),
                          ("join","暗部合并程度"),("lights","高光强化程度"),("subject","主体对比度")):
            if key=="join":
                advanced = QPushButton("明暗细调")
                advanced.setCheckable(True)
                plate_box.addWidget(advanced)
                details = QWidget()
                plate_box.addWidget(details)
                details.hide()
                advanced.toggled.connect(details.setVisible)
                plate_box = QVBoxLayout(details)
                plate_box.setContentsMargins(0,0,0,0)
            slider = ParameterSlider(Qt.Horizontal)
            value = slider_row(plate_box,title,slider)
            slider.setRange(0,100)
            slider.valueChanged.connect(lambda v,l=value:l.setText(f"{v}%"))
            slider.setValue(getattr(self.defaults,key))
            slider.valueChanged.connect(self.changed)
            self.plate_sliders[key] = slider
        self.plate_panel.hide()
        controls.addWidget(self.plate_panel)
        self.plate_button.toggled.connect(self.plate_panel.setVisible)
        self.plate_button.toggled.connect(lambda on:self.plate_button.setText("收起块面与刻线" if on else "展开块面与刻线"))
        self.edition.currentIndexChanged.connect(self.change_edition)
        self.profile = Combo()
        for code,title in MODES.items():
            self.profile.addItem(title,code)
        self.profile.currentIndexChanged.connect(self.switch_profile)
        field(controls,"图像模式",self.profile)
        self.pigment = QCheckBox("保留油画底色")
        self.pigment.setChecked(True)
        self.pigment.toggled.connect(self.changed)
        self.pigment.hide()
        controls.addWidget(self.pigment)
        self.regions = RegionPanel(self)
        controls.insertWidget(0,self.regions)
        self.regions.hide()
        self.inspect.toggled.connect(self.regions.setVisible)
        self.inspect.toggled.connect(self.regions.show_view)
        self.inspect.toggled.connect(lambda: scroll.verticalScrollBar().setValue(0))
        self.mode = Combo()
        for title, key in [("自动混合","auto"),("手动混合","manual"),("经典波浪线 · P0","legacy")]:
            self.mode.addItem(title, key)
        field(controls,"线条混合",self.mode)
        self.mix = QWidget()
        box = QVBoxLayout(self.mix)
        box.setContentsMargins(0,0,0,4)
        box.addWidget(QLabel("相对权重  ·  设为 0 关闭该类型"))
        self.weights = []
        for title, default in zip(STYLES, self.defaults.weights):
            line = QHBoxLayout()
            box.addLayout(line)
            line.addWidget(QLabel(title))
            slider = ParameterSlider(Qt.Horizontal)
            slider.setRange(0,100)
            number = QLabel()
            number.setFixedWidth(32)
            number.setAlignment(Qt.AlignRight)
            slider.valueChanged.connect(lambda v, label=number: label.setNum(v))
            slider.setValue(default)
            slider.valueChanged.connect(self.mix_changed)
            self.weights.append(slider)
            line.addWidget(slider)
            line.addWidget(number)
        controls.addWidget(self.mix)
        self.mix.hide()
        self.mode.currentIndexChanged.connect(self.mix_changed)
        self.language.currentIndexChanged.connect(self.apply_language)
        self.pattern.currentIndexChanged.connect(self.select_pattern)
        self.inspect.toggled.connect(self.update_center)
        section(controls,"排线参数")
        self.sliders = {}
        for key, title, low, high, unit in [
            ("detail","细节保护",0,100,"%"), ("protect","边缘保护",0,100,"%"),
            ("density","排线密度",35,175,"%"), ("width","线条粗细",25,180,"%"),
            ("spacing","线条间距",3,16,""), ("angle","排线方向",-90,90,"°"),
            ("contrast","明暗对比度",40,190,"%"), ("compression","明暗压缩",0,100,"%"),
            ("grain","纸张纹理",0,100,"%")]:
            if key=="contrast":
                section(controls,"明暗与纸张")
            slider = ParameterSlider(Qt.Horizontal)
            value = slider_row(controls,title,slider)
            slider.setRange(low, high)
            slider.valueChanged.connect(lambda v, l=value, u=unit: l.setText(f"{v}{u}"))
            slider.setValue(getattr(self.defaults, key))
            value.setText(f"{slider.value()}{unit}")
            slider.valueChanged.connect(self.changed)
            self.sliders[key] = slider
        self.color = QPushButton()
        self.color.clicked.connect(self.pick)
        field(controls,"纸张颜色",self.color)
        self.swatch()
        controls.addStretch()
        reset = QPushButton("恢复默认")
        reset.clicked.connect(self.reset)
        controls.addWidget(reset)
        self.canvas = QLabel()
        self.canvas.setText('<div align="center"><span style="font-size:18px;color:#e1d8c3">拖入或点击导入图片</span>'
                            '<p style="font-size:13px;color:#a2aca5">Ctrl + O &nbsp; 导入　 · 　Ctrl + V &nbsp; 粘贴</p></div>')
        self.canvas.installEventFilter(self.regions)
        self.canvas.installEventFilter(self)
        for spin in self.findChildren(QSpinBox):
            spin.installEventFilter(self)
        self.canvas.setObjectName("canvas")
        self.canvas.setCursor(Qt.PointingHandCursor)
        self.canvas.setAlignment(Qt.AlignCenter)
        self.canvas.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        stage = QWidget()
        stage.setObjectName("stage")
        preview = QVBoxLayout(stage)
        preview.setContentsMargins(12,12,12,12)
        preview.addWidget(self.canvas,1)
        body.addWidget(stage,1)
        self.split_bar = QWidget()
        split = QHBoxLayout(self.split_bar)
        split.setContentsMargins(0,0,0,0)
        self.left_caption,self.right_caption = QLabel(),QLabel()
        self.divider = QSlider(Qt.Horizontal)
        self.divider.setRange(1,99)
        self.divider.setValue(50)
        self.divider.valueChanged.connect(self.display)
        split.addWidget(self.left_caption)
        split.addWidget(self.divider,1)
        split.addWidget(self.right_caption)
        preview.addWidget(self.split_bar)
        self.split_bar.hide()
        footer = QWidget()
        footer.setFixedHeight(34)
        footer.setObjectName("footer")
        bar = QHBoxLayout(footer)
        bar.setContentsMargins(17,0,18,0)
        bar.setSpacing(18)
        self.filename = label("INK WORLD   /   "+VERSION,"muted")
        self.dimensions = label("","muted")
        self.resolution = label("","muted")
        self.status = label("支持 JPG、PNG、WebP、BMP、TIFF","status")
        for info in (self.filename,self.dimensions,self.resolution,self.status):
            info.setTextFormat(Qt.PlainText)
            bar.addWidget(info)
        self.filename.setMaximumWidth(260)
        self.status.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        bar.setStretch(3,1)
        layout.addWidget(footer)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(25)
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.draw)
        if self.presets.error:
            self.status.setText(self.presets.error)
        for seq,action in (("Ctrl+O",self.choose),("Ctrl+S",self.save.click),("Ctrl+V",self.paste)):
            QShortcut(QKeySequence(seq),self,activated=action)

    def show_about(self):
        box = QMessageBox(self)
        box.setWindowTitle("关于 " + NAME)
        box.setIconPixmap(self.windowIcon().pixmap(72,72))
        box.setText(f"{NAME}   {VERSION}")
        box.setInformativeText("离线版画创作工具\n将照片与绘画转换为排线、刻线和黑白块面。"
            "\n支持五种艺术语言、局部绘制和原尺寸 PNG 导出。\n\n"
            "GPL-3.0-only  ·  Python / PySide6 / OpenCV / NumPy / Pillow")
        box.setDetailedText("个人预设\n"+str(self.presets.path)+"\n日志\n%LOCALAPPDATA%\\INK WORLD\\logs")
        box.exec()

    def eventFilter(self,obj,event):
        if obj is not self.canvas:
            if event.type()==QEvent.KeyPress and event.matches(QKeySequence.Paste):
                self.paste()
                return True
            return False
        if (not self.data and event.type()==QEvent.MouseButtonRelease
                and event.button()==Qt.LeftButton and "load" not in self.jobs):
            self.choose()
            return True
        if event.type() in (QEvent.Resize,QEvent.DevicePixelRatioChange):
            self.display()
        if (event.type() in (QEvent.MouseButtonPress,QEvent.MouseMove)
                and event.buttons() & Qt.LeftButton and self.split_bar.isVisible()
                and not self.inspect.isChecked() and not self.pick_center.isChecked()):
            pm = self.canvas.pixmap()
            if pm and pm.width():
                width = pm.deviceIndependentSize().width()
                x = event.position().x()-(self.canvas.width()-width)/2
                self.divider.setValue(round(x*100/width))
                return True
        return False

    def save_style(self):
        name,ok = QInputDialog.getText(self,"保存预设","为当前全局风格命名")
        if ok:
            try:
                self.presets.save(name,self.settings())
                self.status.setText("已保存预设  ·  "+name.strip())
            except (ValueError,OSError) as exc:
                QMessageBox.warning(self,"保存失败",str(exc))

    def manage_styles(self):
        if not self.presets.items:
            self.status.setText(self.presets.error or "还没有个人预设，请先保存当前风格。")
            return
        from PySide6.QtWidgets import QDialog,QListWidget
        dialog = QDialog(self)
        dialog.setWindowTitle("我的预设")
        dialog.resize(350,300)
        box = QVBoxLayout(dialog)
        names = QListWidget()
        names.addItems(sorted(self.presets.items))
        names.setCurrentRow(0)
        box.addWidget(names)
        row = QHBoxLayout()
        box.addLayout(row)
        remove,apply = QPushButton("删除"),QPushButton("加载")
        row.addWidget(remove)
        row.addWidget(apply)
        apply.setDefault(True)
        def delete():
            name = names.currentItem().text()
            if QMessageBox.question(dialog,"删除个人预设",f"确定删除「{name}」？",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                return
            try:
                self.presets.delete(name)
                names.takeItem(names.currentRow())
                if not names.count():
                    dialog.reject()
            except (ValueError,OSError) as exc:
                QMessageBox.warning(dialog,"删除失败",str(exc))
        remove.clicked.connect(delete)
        apply.clicked.connect(dialog.accept)
        names.itemDoubleClicked.connect(dialog.accept)
        if dialog.exec():
            self.load_style(names.currentItem().text())

    def load_style(self,name):
        p = self.presets.items[name]
        self.custom_paper = True
        self.language.setCurrentIndex(self.language.findData(p.language))
        self.edition.setCurrentIndex(self.edition.findData(p.edition))
        self.mode.setCurrentIndex(self.mode.findData(p.mode))
        self.pattern.setCurrentIndex(self.pattern.findData(p.pattern))
        self.paper,self.origin = p.paper,p.origin
        self.swatch()
        self.pigment.setChecked(p.pigment)
        for slider,value in zip(self.weights,p.weights):
            slider.blockSignals(True)
            slider.setValue(value)
            slider.blockSignals(False)
        for key,slider in (self.sliders | self.plate_sliders).items():
            slider.setValue(getattr(p,key))
        self.status.setText("已加载预设  ·  "+name)
        self.changed()

    def freeze(self):
        if self.result is None or self.ready_version!=self.version:
            return
        self.reference = self.result
        self.reference_title = self.language.currentText()
        self.compare.model().item(2).setEnabled(True)
        self.compare.setCurrentIndex(2)
        self.compare_changed()

    def compare_changed(self):
        self.original.setChecked(False)
        if self.compare.currentIndex():
            self.inspect.setChecked(False)
        self.display()

    def swatch(self):
        c = QColor(*self.paper)
        self.color.setText(c.name().upper())
        patch = QPixmap(32,32)
        patch.fill(c)
        self.color.setIcon(QIcon(patch))
        self.color.setIconSize(QSize(17,17))

    def pick(self):
        c = QColorDialog.getColor(QColor(*self.paper), self, "选择纸色")
        if c.isValid():
            self.custom_paper = True
            self.paper = c.getRgb()[:3]
            self.swatch()
            self.changed()

    def apply_language(self):
        key = self.language.currentData()
        p = preset(key,self.defaults)
        self.pattern.setCurrentIndex(0)
        self.mode.setCurrentIndex(0)
        self.edition.setCurrentIndex(self.edition.findData(p.edition))
        for name,slider in (self.sliders | self.plate_sliders).items():
            if name!="grain":
                slider.setValue(getattr(p,name))
        self.pigment.setVisible(bool(self.data and self.data[2].profile=="paint" and key=="custom"))
        self.changed()

    def update_center(self):
        radial = self.pattern.currentData()=="radial" or (
            self.inspect.isChecked() and self.regions.local_pattern.currentData()=="radial")
        self.pick_center.setVisible(self.pattern.currentData()=="radial")
        self.regions.center.setVisible(self.regions.local_pattern.currentData()=="radial")
        if not radial:
            self.pick_center.setChecked(False)

    def select_pattern(self):
        if self.pattern.currentIndex():
            self.mode.setCurrentIndex(0)
        self.update_center()
        self.changed()

    def mix_changed(self):
        if self.mode.currentIndex():
            self.pattern.setCurrentIndex(0)
        self.mix.setVisible(self.mode.currentData() == "manual")
        if not any(s.value() for s in self.weights):
            self.sender().setValue(1)
            return
        self.changed()

    def change_edition(self):
        code = self.edition.currentData()
        self.plate_button.setVisible(code!="p13")
        if code=="p13":
            self.plate_button.setChecked(False)
        if not getattr(self,"custom_paper",False):
            self.paper = (255,255,255) if code in ("bold","art") else self.defaults.paper
            self.swatch()
        self.changed()

    def reset(self):
        self.custom_paper = False
        self.origin = self.defaults.origin
        self.language.setCurrentIndex(0)
        self.pattern.setCurrentIndex(0)
        self.edition.setCurrentIndex(0)
        for key,slider in self.plate_sliders.items():
            slider.setValue(getattr(self.defaults,key))
        self.pigment.setChecked(True)
        self.mode.setCurrentIndex(0)
        for slider, value in zip(self.weights, self.defaults.weights):
            slider.setValue(value)
        for key, slider in self.sliders.items():
            slider.setValue(getattr(self.defaults, key))
        self.paper = self.defaults.paper
        self.swatch()
        self.changed()

    def settings(self):
        return Settings(paper=self.paper, mode=self.mode.currentData(),pigment=self.pigment.isChecked(),
                        edition=self.edition.currentData(),origin=self.origin,
                        language=self.language.currentData(),pattern=self.pattern.currentData(),
                        **{k:s.value() for k,s in self.plate_sliders.items()},
                        weights=tuple(s.value() for s in self.weights),
                        **{k:s.value() for k,s in self.sliders.items()})

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)")
        if path:
            self.import_file(Path(path))

    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.canvas.setStyleSheet("QLabel#canvas {border: 3px solid #ebc489;background:#272621}")

    def dragLeaveEvent(self,event):
        self.canvas.setStyleSheet("")
        event.accept()

    def dropEvent(self,event):
        self.canvas.setStyleSheet("")
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.import_urls(event.mimeData().urls())

    def import_urls(self,urls):
        if len(urls)!=1 or not urls[0].isLocalFile():
            self.status.setText("请一次拖入或复制一张本机图片。")
            return
        self.import_file(Path(urls[0].toLocalFile()))

    def paste(self):
        board = QApplication.clipboard()
        mime = board.mimeData()
        if mime and mime.hasUrls() and any(url.isLocalFile() for url in mime.urls()):
            self.import_urls(mime.urls())
        elif mime and mime.hasImage():
            self.import_file(board.image())
        else:
            self.status.setText("剪贴板中没有可用图片。")

    def import_file(self, path):
        if "save" in self.jobs:
            self.status.setText("请等待当前导出完成后再导入。")
            return
        pasted = isinstance(path,QImage)
        if not pasted:
            path = Path(path)
            if path.suffix.lower() not in (".jpg",".jpeg",".png",".bmp",".webp",".tiff",".tif"):
                self.status.setText("不支持该格式，请选择 JPG、PNG、WebP、BMP 或 TIFF 图片。")
                return
            if "load" in self.jobs and self.pending==path:
                return
        # Removing the future from jobs also discards any running obsolete result.
        for key in ("preview","load","profile","edit","segment"):
            future = self.jobs.pop(key,None)
            if future is not None:
                future.cancel()
        self.version += 1
        self.delay.stop()
        self.pin.setEnabled(False)
        self.pending = Path("剪贴板.png") if pasted else path
        self.pending_clipboard = pasted
        self.open.setEnabled(True)
        self.save.setEnabled(False)
        self.status.setText("正在读取  ·  "+self.pending.name)
        self.regions.setEnabled(False)
        self.profile.setEnabled(False)
        self.jobs["load"] = self.pool.submit(load_document,path,*self.regions.levels(),self.profile.currentData())

    def switch_profile(self):
        if not self.data:
            return
        key = self.profile.currentData()
        target = self.detected if key=="auto" else key
        current = self.data[2].profile
        if target==current:
            return
        r = self.regions
        self.profile_cache[current] = (self.data,r.part,r.previous,r.applied,r.ids.copy())
        if target in self.profile_cache:
            self.restore_profile(self.profile_cache.pop(target))
            return
        for widget in (self.open,self.save,r,self.profile):
            widget.setEnabled(False)
        self.status.setText("正在分析图像 · "+MODES[target])
        self.jobs["profile"] = self.pool.submit(prepare_document,self.data[0],*r.levels(),target)

    def restore_profile(self,state):
        r = self.regions
        self.data,r.part,r.previous,r.applied,r.ids = state
        r.precision.setValue(r.applied[0])
        r.amount.setValue(r.applied[1])
        r.start = None
        r.refresh()
        self.profile.setItemText(self.profile.findData("auto"),"自动 · "+MODES[self.data[2].profile])
        self.filename.setText(self.filename.fontMetrics().elidedText(self.path.name,Qt.ElideMiddle,252))
        self.filename.setToolTip(str(self.path))
        h,w = self.data[0].shape[:2]
        ph,pw = self.data[1].shape[:2]
        self.dimensions.setText(f"原图  {w} × {h}")
        self.resolution.setText(f"预览  {pw} × {ph}")
        self.pigment.setVisible(self.data[2].profile=="paint" and self.language.currentIndex()==0)
        self.result = None
        self.canvas.setText("正在生成排线…")
        self.changed()
        self.display()

    def segment_again(self):
        r = self.regions
        if not self.data or not r.isEnabled():
            return
        r.setEnabled(False)
        self.profile.setEnabled(False)
        self.open.setEnabled(False)
        self.save.setEnabled(False)
        self.status.setText("正在重新分割，保留上一版供还原…")
        self.jobs["segment"] = self.pool.submit(partition,self.data[1],self.data[2],
                                               *r.levels(),r.part.maps)

    def destination(self):
        suggested = self.path.with_name(self.path.stem + "_ink.png")
        if self.from_clipboard:
            from PySide6.QtCore import QStandardPaths
            suggested = Path(QStandardPaths.writableLocation(QStandardPaths.PicturesLocation) or Path.home()) / suggested.name
        path, _ = QFileDialog.getSaveFileName(self, "导出 PNG",
            str(suggested), "PNG (*.png)")
        if path:
            if not path.lower().endswith(".png"):
                path += ".png"
                if Path(path).exists() and QMessageBox.question(self,"覆盖文件？", path) != QMessageBox.Yes:
                    return
            self.export_file(Path(path))

    def export_file(self, path):
        if not self.from_clipboard and path.resolve() == self.path.resolve():
            QMessageBox.warning(self, "请选择其他文件名", "请保留原图。")
            return
        self.save.setEnabled(False)
        self.open.setEnabled(False)
        self.status.setText("正在按原始分辨率导出…")
        rgb, small, analysis = self.data
        self.jobs["save"] = self.pool.submit(export, path, rgb,
            analysis if rgb is small else None, self.settings(), self.regions.part)

    def changed(self):
        self.version += 1
        self.pin.setEnabled(False)
        if self.data and "load" not in self.jobs and "save" not in self.jobs:
            self.status.setText("正在更新预览  ·  "+self.language.currentText())
        self.original.setChecked(False)
        self.delay.start(65)

    def draw(self):
        if self.data and "preview" not in self.jobs and "load" not in self.jobs:
            self.active = self.version
            self.jobs["preview"] = self.pool.submit(render, self.data[2], self.settings(),
                                                    partition=self.regions.part)

    def poll(self):
        for key, future in list(self.jobs.items()):
            if self.jobs.get(key) is not future or not future.done():
                continue
            del self.jobs[key]
            try:
                result = future.result()
                if key == "load":
                    self.path = self.pending
                    self.from_clipboard = self.pending_clipboard
                    self.reference = None
                    self.result = None
                    self.comparison.cache.clear()
                    self.compare.setCurrentIndex(0)
                    self.compare.model().item(2).setEnabled(False)
                    self.pick_center.setChecked(False)
                    self.regions.view.setCurrentIndex(0 if self.data else self.regions.view.currentIndex())
                    self.profile_cache.clear()
                    self.detected,(data,part) = result
                    self.original.setEnabled(True)
                    self.restore_profile((data,part,None,self.regions.levels(),[]))
                elif key=="profile":
                    self.restore_profile((*result,None,self.regions.levels(),[]))
                elif key == "segment":
                    self.regions.install(result,self.regions.levels())
                elif key == "edit":
                    self.regions.part = result
                    self.regions.ids = self.regions.ids[:1]
                    self.regions.refresh()
                    self.changed()
                    self.display()
                elif key == "save":
                    self.status.setText("已导出   " + result)
                elif self.active == self.version:
                    self.result = result
                    self.result_title = self.language.currentText()
                    self.ready_version = self.active
                    self.pin.setEnabled(True)
                    self.display()
                    if not self.jobs:
                        self.status.setText("●   已就绪")
                elif not self.delay.isActive():
                    self.draw()
            except Exception as exc:
                logging.exception("Background task failed: %s",key)
                if key=="load":
                    if self.data:
                        choice = self.profile.currentData()
                        if (self.detected if choice=="auto" else choice)!=self.data[2].profile:
                            self.profile.setCurrentIndex(self.profile.findData(self.data[2].profile))
                        self.changed()
                    self.status.setText("图片读取失败  ·  "+self.pending.name)
                    QMessageBox.warning(self,"无法导入图片",f"请检查文件是否损坏、存在或可读取。\n{exc}")
                elif key=="profile":
                    self.profile.setCurrentIndex(self.profile.findData(self.data[2].profile))
                if key!="load":
                    title = {"save":"PNG 导出失败","preview":"版画渲染失败",
                             "profile":"图像分析失败"}.get(key,"区域处理失败")
                    hint = ("请检查目标目录、写入权限和可用磁盘空间。" if key=="save"
                            else "可尝试恢复默认参数或重新载入图片。")
                    self.status.setText(title)
                    QMessageBox.warning(self,title,f"{hint}\n{exc}")
            if key in ("load","edit","segment","profile"):
                self.regions.setEnabled(True)
                self.profile.setEnabled(True)
            if not self.jobs.keys() & {"load","edit","save","segment","profile"}:
                self.open.setEnabled(True)
                self.save.setEnabled(self.data is not None)

    def display(self):
        if not self.data:
            return
        original = self.original.isChecked()
        arr = self.data[1] if original else self.result
        view = self.regions.view.currentIndex()
        analyzing = self.inspect.isChecked() and view and not original
        mode = self.compare.currentIndex()
        split = bool(mode and not original and not analyzing and self.result is not None)
        self.split_bar.setVisible(split)
        ratio = self.canvas.devicePixelRatioF()
        size = self.canvas.size()*ratio
        if size.isEmpty():
            return
        self.canvas.setCursor(Qt.SplitHCursor if split and not self.inspect.isChecked() else Qt.ArrowCursor)
        if split:
            left = self.data[1] if mode==1 else self.reference
            self.left_caption.setText("左  ·  "+("原图" if mode==1 else self.reference_title))
            self.right_caption.setText("右  ·  "+self.result_title)
            pm = self.comparison.split(left,self.result,size,self.divider.value())
            pm.setDevicePixelRatio(ratio)
            self.canvas.setPixmap(pm)
            return
        if analyzing:
            arr = visualize(self.data[1],self.regions.part,view,self.regions.ids)
        if arr is None:
            return
        side = "view" if analyzing else ("left" if original else "right")
        pm = QPixmap(self.comparison.side(side,arr,size))
        pm.setDevicePixelRatio(ratio)
        self.canvas.setPixmap(pm)

    def closeEvent(self, event):
        if "save" in self.jobs:
            self.status.setText("导出完成后即可关闭")
            event.ignore()
            return
        self.timer.stop()
        self.delay.stop()
        self.pool.shutdown(wait=False, cancel_futures=True)
        event.accept()
