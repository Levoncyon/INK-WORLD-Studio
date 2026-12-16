from dataclasses import replace
from PySide6.QtCore import Qt, QEvent
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSpinBox
from appearance import Combo as QComboBox, section
from regions import CATEGORIES
from structure_view import VIEWS
from languages import LANGUAGES, PATTERNS, preset


class RegionPanel(QWidget):
    def __init__(self, window):
        super().__init__()
        self.win = window
        self.part = self.start = None
        self.ids = []
        box = QVBoxLayout(self)
        box.setContentsMargins(0,0,0,0)
        section(box,"区域分析")
        self.view = QComboBox()
        self.view.addItems(VIEWS)
        self.view.setCurrentIndex(2)
        self.view.currentIndexChanged.connect(self.show_view)
        box.addWidget(self.view)
        box.addWidget(QLabel("局部策略  ·  点击选区，Ctrl 多选"))
        self.local_language,self.local_pattern = QComboBox(),QComboBox()
        self.local_language.addItem("当前全局参数快照","current")
        for combo,items in ((self.local_language,LANGUAGES),(self.local_pattern,PATTERNS)):
            for key,label in items.items():
                combo.addItem(label,key)
            box.addWidget(combo)
        self.local_compression = QSpinBox()
        self.center = QPushButton("点选放射中心")
        self.center.setCheckable(True)
        self.center.hide()
        box.addWidget(self.center)
        self.center.toggled.connect(window.pick_center.setChecked)
        window.pick_center.toggled.connect(self.center.setChecked)
        self.local_compression.setRange(0,100)
        self.local_compression.setSuffix("%")
        row = QHBoxLayout()
        row.addWidget(QLabel("局部明暗压缩"),1)
        row.addWidget(self.local_compression)
        box.addLayout(row)
        self.apply_local = QPushButton("应用局部策略")
        self.follow = QPushButton("恢复自动 · 跟随全局")
        box.addWidget(self.apply_local)
        box.addWidget(self.follow)
        self.local_language.currentIndexChanged.connect(self.suggest)
        self.local_pattern.currentIndexChanged.connect(window.update_center)
        self.apply_local.clicked.connect(self.assign)
        self.previous = None
        self.precision,self.amount = QSpinBox(),QSpinBox()
        for title,widget,value in (("区域分割精度",self.precision,60),("区域合并程度",self.amount,50)):
            row = QHBoxLayout()
            row.addWidget(QLabel(title),1)
            widget.setRange(0,100)
            widget.setValue(value)
            widget.setSuffix("%")
            row.addWidget(widget)
            box.addLayout(row)
        row = QHBoxLayout()
        self.rebuild = QPushButton("重新分割")
        self.rebuild.setToolTip("重建分区及其绘制设置，可切回上一版")
        self.undo = QPushButton("切回上版")
        self.rebuild.clicked.connect(window.segment_again)
        self.undo.clicked.connect(lambda:self.install(*self.previous))
        row.addWidget(self.rebuild)
        row.addWidget(self.undo)
        box.addLayout(row)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.category.activated.connect(lambda i:self.update_regions(category=CATEGORIES[i]))
        box.addWidget(self.category)
        self.focus_button = QPushButton("设为重点区域")
        self.focus_button.clicked.connect(self.toggle_focus)
        box.addWidget(self.focus_button)
        self.merge = QPushButton("合并")
        self.cut = QPushButton("拖线拆分")
        self.cut.setCheckable(True)
        self.visibility = QPushButton("隐藏")
        self.apply = QPushButton("将下方排线参数应用到选区")
        row = QHBoxLayout()
        row.addWidget(self.merge)
        row.addWidget(self.cut)
        box.addLayout(row)
        box.addWidget(self.visibility)
        box.addWidget(self.apply)
        self.align = QPushButton("按各区主方向排线")
        box.addWidget(self.align)
        self.align.clicked.connect(self.align_selection)
        self.apply.clicked.connect(self.snapshot)
        self.follow.clicked.connect(lambda:self.update_regions(strategy=None))
        self.visibility.clicked.connect(lambda:self.update_regions(
            visible=not self.part.regions[self.ids[0]].visible))
        self.merge.clicked.connect(lambda:self.edit(None))
        self.refresh()

    def snapshot(self):
        p = self.win.settings()
        self.update_regions(strategy=replace(p,local=True) if
                            p.language!="custom" or p.pattern!="auto" or p.compression else p)

    def local_base(self):
        key = self.local_language.currentData()
        if key=="current":
            return self.win.settings()
        return preset(key,self.win.defaults)

    def suggest(self):
        self.local_compression.setValue(self.local_base().compression)

    def assign(self):
        p = self.local_base()
        kind = self.local_pattern.currentData()
        if self.local_language.currentIndex()==0 and kind=="auto":
            kind = p.pattern
        self.update_regions(strategy=replace(p,local=True,origin=self.win.origin,
            pattern=kind,mode=p.mode if kind=="auto" else "auto",
            compression=self.local_compression.value()))

    def toggle_focus(self):
        marked = all(self.part.regions[i].focus for i in self.ids)
        self.update_regions(focus=not marked)

    def levels(self):
        return self.precision.value(),self.amount.value()

    def install(self,part,levels):
        self.previous = self.part,self.applied
        self.part,self.applied = part,levels
        self.precision.setValue(levels[0])
        self.amount.setValue(levels[1])
        self.ids = []
        self.start = None
        self.refresh()
        self.view.setCurrentIndex(2)
        self.win.changed()
        self.win.display()

    def show_view(self):
        self.win.original.setChecked(False)
        self.win.display()

    def refresh(self):
        self.undo.setEnabled(self.previous is not None)
        self.rebuild.setEnabled(self.part is not None)
        count = len(self.ids)
        self.focus_button.setEnabled(count>0)
        marked = count and all(self.part.regions[i].focus for i in self.ids)
        self.focus_button.setText("取消重点保护" if marked else "设为重点区域")
        self.category.setEnabled(count>0)
        self.merge.setEnabled(count>1)
        self.cut.setEnabled(count==1)
        self.cut.setChecked(False)
        for b in (self.apply,self.align,self.visibility,self.follow,self.local_language,
                  self.local_pattern,self.local_compression,self.apply_local):
            b.setEnabled(count>0)
        if not self.part:
            self.summary.setText("导入图片后分析")
            return
        title = f"共 {len(self.part.regions)} 区 · Ctrl 点击多选"
        if count:
            r = self.part.regions[self.ids[0]]
            p = r.strategy
            self.local_language.setCurrentIndex(self.local_language.findData(p.language) if p else 0)
            self.local_pattern.setCurrentIndex(self.local_pattern.findData(p.pattern) if p else 0)
            self.local_compression.setValue((p or self.win.settings()).compression)
            self.category.setCurrentText(r.category)
            self.visibility.setText("隐藏" if r.visible else "显示")
            title += f"\n#{r.region_id}  ·  已选 {count} 区  ·  主向 {r.main_angle:.0f}°"
            title += f"\n边强 {r.edge_strength:.1f}  ·  轮廓曲率 {r.contour_curvature:.3f}"
            title += f"\n长宽比 {r.elongation:.1f}  ·  "
            title += "跟随全局" if not p else f"{LANGUAGES[p.language]} · {PATTERNS[p.pattern]}"
        else:
            self.category.setCurrentIndex(-1)
        self.summary.setText(title)
        self.summary.setMinimumHeight(self.summary.fontMetrics().lineSpacing() *
                                      (title.count("\n")+1)+8)

    def align_selection(self):
        items = self.part.regions.copy()
        for idx in self.ids:
            region = items[idx]
            strategy = replace(region.strategy or self.win.settings(),angle=round(region.main_angle))
            if strategy.language!="custom" or strategy.pattern!="auto" or strategy.compression:
                strategy = replace(strategy,local=True)
            items[idx] = replace(region,strategy=strategy)
        self.part = replace(self.part,regions=items)
        self.view.setCurrentIndex(0)
        self.refresh()
        self.win.changed()

    def update_regions(self, **values):
        self.part = self.part.update(self.ids,**values)
        self.refresh()
        if "strategy" in values:
            self.view.setCurrentIndex(0)
        self.win.changed()
        self.win.display()

    def edit(self,line):
        self.setEnabled(False)
        self.win.profile.setEnabled(False)
        self.win.open.setEnabled(False)
        self.win.save.setEnabled(False)
        self.win.jobs["edit"] = self.win.pool.submit(self.part.edit,tuple(self.ids),line)

    def point(self,event):
        c = self.win.canvas
        pm = c.pixmap()
        if pm is None or pm.isNull():
            return
        pos = event.position()
        size = pm.deviceIndependentSize()
        u = (pos.x()-(c.width()-size.width())/2)/size.width()
        v = (pos.y()-(c.height()-size.height())/2)/size.height()
        if 0<=u<1 and 0<=v<1:
            h,w = self.part.labels.shape
            return int(u*w),int(v*h)

    def eventFilter(self,obj,event):
        if (event.type()==QEvent.MouseButtonPress and event.button()==Qt.LeftButton
                and self.win.pick_center.isChecked() and self.part):
            pt = self.point(event)
            if pt:
                h,w = self.part.labels.shape
                self.win.origin = pt[0]/w,pt[1]/h
                self.win.pick_center.setChecked(False)
                self.win.changed()
            return True
        if not self.isVisible() or not self.isEnabled() or not self.part:
            return False
        if event.type() not in (QEvent.MouseButtonPress,QEvent.MouseButtonRelease):
            return False
        if event.button()!=Qt.LeftButton:
            return False
        pt = self.point(event)
        if event.type()==QEvent.MouseButtonRelease:
            if self.start and pt and self.start!=pt:
                self.edit((self.start,pt))
            self.start = None
        elif pt:
            if self.cut.isChecked():
                self.start = pt
            else:
                idx = int(self.part.labels[pt[1],pt[0]])
                if event.modifiers() & Qt.ControlModifier:
                    if idx in self.ids:
                        self.ids.remove(idx)
                    else:
                        self.ids.append(idx)
                else:
                    self.ids = [idx]
                self.refresh()
                if self.view.currentIndex() not in (2,3):
                    self.view.setCurrentIndex(2)
                self.show_view()
        return True
