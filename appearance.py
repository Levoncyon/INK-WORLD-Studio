"""INK WORLD desktop palette, control glyphs and preview furniture."""
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QPainter,QColor,QIcon,QPixmap,QPen,QPolygonF
from PySide6.QtWidgets import QLabel,QComboBox,QHBoxLayout,QFrame,QSizePolicy,QSlider
from languages import STYLE_LABELS

THEME = """
QWidget {color:#e6e5d9; font:13px 'Microsoft YaHei UI'; background:#1c2422}
QWidget#header {background:#161e1c; border-bottom:1px solid #36403b}
QWidget#footer {background:#161e1c; border-top:1px solid #343e39}
QWidget#stage, QLabel#canvas {background:#0f1514}
QWidget#stage {border:1px solid #303a36}
QLabel {background:transparent}
QLabel#brand {font:bold 21px 'Georgia';color:#f0dfb8;letter-spacing:1px}
QLabel#section {color:#dbb574;font:bold 13px 'Microsoft YaHei UI'}
QLabel#muted {color:#a3afa6;font-size:12px}
QLabel#value {color:#ecc98f;font:14px 'Consolas';background:#151c1a;border-radius:4px;padding:3px}
QLabel#status {color:#d7be90;font-size:12px}
QLabel#canvas {color:#9faaa1;font-size:14px}
QFrame#rule {background:#39433e;border:0}
QPushButton,QComboBox,QSpinBox,QLineEdit {background:#262f2c;border:1px solid #3b4641;
    border-radius:5px;padding:5px 9px;min-height:19px}
QPushButton#tool {background:transparent;border-color:transparent;padding:6px 6px}
QPushButton:hover,QComboBox:hover,QSpinBox:hover,QPushButton#tool:hover {background:#303b36;border-color:#58675e}
QPushButton:checked,QPushButton#tool:checked {background:#3b362a;border-color:#987b4e;color:#f3d196}
QPushButton:pressed,QPushButton#tool:pressed {background:#101917}
QPushButton:focus,QComboBox:focus,QLineEdit:focus {border-color:#ab905f}
QPushButton:disabled,QComboBox:disabled {color:#77847a}
QPushButton#save {background:#ddb678;color:#14201c;font-weight:bold;padding:7px 15px;border:0}
QPushButton#save:hover {background:#f3cb8b}
QPushButton#save:pressed {background:#c6a166}
QPushButton#save:disabled {background:#4a4c3f;color:#989983}
QComboBox {padding-right:24px}
QComboBox::drop-down {width:0;border:0}
QComboBox#language {background:#2c3027;border-color:#796744;color:#f2d7a3;font-weight:bold;min-height:24px}
QAbstractItemView {background:#25302c;border:1px solid #46554e;
    selection-background-color:#544834;selection-color:#ffe0a3;outline:0}
QAbstractItemView::item {min-height:26px;padding:2px}
QSlider::groove:horizontal {background:#45504a;height:3px;border-radius:1px}
QSlider::sub-page:horizontal {background:#c29b5e;border-radius:1px}
QSlider::handle:horizontal {background:#ebc98d;width:11px;margin:-5px 0;border:1px solid #1a201d;border-radius:6px}
QSlider::handle:horizontal:hover {background:#ffdfa5;border-color:#cfa968}
QScrollArea {border:0}
QScrollBar:vertical {background:transparent;width:7px;margin:0}
QScrollBar::handle:vertical {background:#46544d;min-height:38px;border-radius:3px}
QScrollBar::handle:vertical:hover {background:#937c58}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none}
QToolTip {background:#2c3631;border:1px solid #54635a;color:#f4e7c9;padding:4px}
"""

def label(text,role):
    widget = QLabel(text)
    widget.setObjectName(role)
    return widget


def rule(vertical=False):
    line = QFrame()
    line.setObjectName("rule")
    if vertical:
        line.setFixedSize(1,20)
    else:
        line.setFixedHeight(1)
    return line


def section(layout,title):
    layout.addSpacing(4)
    line = QHBoxLayout()
    line.addWidget(label(title,"section"))
    line.addSpacing(4)
    line.addWidget(rule(),1)
    layout.addLayout(line)


def field(layout,title,widget):
    row = QHBoxLayout()
    name = label(title,"muted")
    name.setFixedWidth(56)
    row.addWidget(name)
    widget.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    row.addWidget(widget,1)
    layout.addLayout(row)


def style_picker(layout,combo):
    """Keep both selectors flat. Preview a choice's description before applying it."""
    hint = label("","muted")
    hint.setWordWrap(True)
    hint.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    for key,style in STYLE_LABELS.items():
        combo.addItem(style.title,key)
        combo.setItemData(combo.count()-1,style.description,Qt.ToolTipRole)
    layout.addWidget(combo)
    layout.addWidget(hint)

    def describe(index):
        style = STYLE_LABELS.get(combo.itemData(index))
        if style is None:
            hint.setText("使用当前全局参数作为局部设置。")
            return
        prefix = f'<span style="color:#dbb574">{style.category}</span> · ' if style.category else ""
        hint.setText(prefix+style.description)

    combo.currentIndexChanged.connect(describe)
    describe(combo.currentIndex())


class ParameterSlider(QSlider):
    def wheelEvent(self,event):
        # Let a scroll gesture continue through all the controls in the sidebar.
        event.ignore()


class Combo(QComboBox):
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumContentsLength(5)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)

    def wheelEvent(self,event):
        if self.view().isVisible():
            super().wheelEvent(event)
        else:
            event.ignore()

    def paintEvent(self,event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#b9bcae"),1.4,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        p.translate(self.width()-16,self.height()/2)
        p.drawPolyline(QPolygonF([QPointF(-4,-2),QPointF(0,2),QPointF(4,-2)]))
        p.end()


def glyph(key,color="#d4c6ab"):
    pm = QPixmap(64,64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(3.2,3.2)
    p.setPen(QPen(QColor(color),1.45,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    def line(*pts):
        p.drawPolyline(QPolygonF([QPointF(x,y) for x,y in pts]))
    if key=="open":
        line((2,16),(2,4),(8,4),(10,6),(17,6),(17,9))
        line((2,16),(5,9),(19,9),(16,16),(2,16))
    elif key=="export":
        line((3,12),(3,17),(17,17),(17,12))
        line((10,2),(10,12))
        line((6,8),(10,12),(14,8))
    elif key=="pin":
        line((6,3),(14,3),(13,9),(16,12),(4,12),(7,9),(6,3))
        line((10,12),(10,18))
    elif key=="original":
        p.drawRoundedRect(QRectF(2,3,16,14),2,2)
        p.drawEllipse(QPointF(7,7),1,1)
        line((2,15),(7,10),(10,13),(14,9),(18,14))
    elif key=="region":
        line((10,2),(18,6),(10,10),(2,6),(10,2))
        for y in (10,14):
            line((2,y),(10,y+4),(18,y))
    elif key=="about":
        p.drawEllipse(QPointF(10,10),8,8)
        line((9,9),(10,9),(10,14))
        p.drawPoint(QPointF(10,6))
    elif key=="book":
        line((5,3),(15,3),(15,17),(10,13),(5,17),(5,3))
    elif key=="library":
        for x in (3,7,11):
            line((x,4),(x,16))
        line((14,4),(18,16))
    p.end()
    return QIcon(pm)


def slider_row(layout,title,slider):
    row = QHBoxLayout()
    row.setSpacing(8)
    name = QLabel(title)
    name.setFixedWidth(max(68,name.fontMetrics().horizontalAdvance(title)+2))
    row.addWidget(name)
    slider.setMinimumWidth(55)
    slider.setFixedHeight(24)
    row.addWidget(slider,1)
    value = label("","value")
    value.setFixedWidth(46)
    value.setAlignment(Qt.AlignCenter)
    row.addWidget(value)
    layout.addLayout(row)
    return value
