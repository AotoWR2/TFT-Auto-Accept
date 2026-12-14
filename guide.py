"""Offline illustrated onboarding. Only the user's local button crop is displayed."""
from PySide6.QtCore import Qt, QRectF, QPointF
from profile_data import safe_crop
from PySide6.QtGui import QImage, QPainter, QColor, QPen, QFont, QPixmap, QRadialGradient, QPolygonF
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QHBoxLayout

PAGES = [
    ('Watch for the queue pop',
     'Keep TFT visible. Choose “Capture Accept on next queue pop” in the app, then start a queue in TFT. When Match Found appears, the tool freezes a picture for you.',
     'The real timer keeps running. Accept this match manually.'),
    ('Snip just the button',
     'Drag from the top left to the bottom right of the mint box. Include the label and its border. Leave out the countdown, the glowing ring and the rest of the popup.',
     'Press Esc to cancel. F8 takes another capture while monitoring is off.'),
    ('Try a queue without clicks',
     'Leave Test mode checked and switch Auto-accept on. Queue again. Look for “TEST: Accept located” in Activity, then accept the match yourself.',
     'If detection fails, stop and recapture at your current resolution.'),
    ('Turn on real clicks',
     'Turn Auto-accept off, uncheck Test mode and turn Auto-accept on again. The tool can re-aim if you move the mouse. Avoid dragging or holding buttons. Confirmation stops retries.',
     'F9 stops monitoring. Closing hides the app in the tray. Quit exits.')
]


class Guide(QDialog):
    def __init__(self, parent, profile):
        super().__init__(parent)
        self.setWindowTitle('TFT Queue  /  Visual guide')
        self.setFixedWidth(500)
        image = safe_crop(profile)
        self.profile = QPixmap()
        if image is not None:
            pixels = image.tobytes()
            self.profile = QPixmap.fromImage(QImage(pixels, image.width, image.height,
                                                     image.width*3, QImage.Format_RGB888))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22,18,22,18)
        layout.setSpacing(12)
        self.step, self.title, self.art, self.body, self.tip = [QLabel() for _ in range(5)]
        self.step.setStyleSheet('color:#74e6c6;font-weight:700;letter-spacing:1px;')
        self.title.setStyleSheet('font-size:21px;font-weight:700;')
        self.body.setStyleSheet('font-size:14px;')
        self.tip.setStyleSheet('color:#a6b6cd;')
        for widget in (self.step,self.title,self.art,self.body,self.tip):
            widget.setWordWrap(True)
            layout.addWidget(widget)
        self.body.setMinimumHeight(78)
        self.tip.setMinimumHeight(36)
        nav = QHBoxLayout()
        self.back = QPushButton('Back')
        self.next = QPushButton('Next')
        self.next.setObjectName('capture')
        self.next.setDefault(True)
        self.next.setMinimumWidth(118)
        self.back.clicked.connect(lambda: self.show_page(self.index-1))
        self.next.clicked.connect(lambda: self.show_page(self.index+1))
        nav.addWidget(self.back)
        nav.addStretch()
        nav.addWidget(self.next)
        layout.addLayout(nav)
        self.show_page(0)

    def show_page(self, index):
        if index >= len(PAGES):
            self.accept()
            return
        self.index = index
        name, body, tip = PAGES[index]
        self.step.setText(f'SETUP GUIDE     {index+1}  /  {len(PAGES)}')
        self.title.setText(name)
        self.body.setText(body)
        self.tip.setText(tip)
        self.back.setEnabled(index>0)
        self.next.setText('Done' if index==3 else 'Next')
        self.art.setPixmap(self.illustration(index))

    def illustration(self, index):
        canvas = QPixmap(912,440)
        canvas.setDevicePixelRatio(2)
        canvas.fill(QColor('#0d141e'))
        p = QPainter(canvas)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        mint = '#73efd0'
        def text(x,y,w,h,t,size=13,color='#f2f6ff',serif=False):
            f = QFont('Georgia' if serif else 'Segoe UI')
            f.setPixelSize(size)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(color))
            p.drawText(QRectF(x,y,w,h),Qt.AlignCenter,t)
        def panel(x,y,w,h,color):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(x,y,w,h),8,8)
        def button(x,y,w,h):
            p.setBrush(QColor('#1b3449'))
            p.setPen(QPen(QColor('#1ecbd2'),3))
            poly = [(0,.68),(.07,0),(.93,0),(1,.68),(.8,.9),(.5,1),(.2,.9)]
            p.drawPolygon(QPolygonF([QPointF(x+a*w,y+b*h) for a,b in poly]))
            text(x,y,w,h,'ACCEPT!',round(h*.39),'#cef8ff',True)
        if index==0:
            gradient = QRadialGradient(228,98,87)
            gradient.setColorAt(0,QColor('#45235e'))
            gradient.setColorAt(1,QColor('#161330'))
            p.setBrush(gradient)
            p.setPen(QPen(QColor('#ccab6d'),2))
            p.drawEllipse(QPointF(228,98),88,88)
            p.setPen(QPen(QColor('#48dae8'),4))
            p.drawEllipse(QPointF(228,98),80,80)
            text(0,42,456,30,'◆',24,mint)
            text(0,84,456,28,'MATCH FOUND',17,'#fff0cc',True)
            button(171,143,114,36)
            text(0,186,456,24,'10',18,'#fff0cc',True)
            text(302,17,26,26,'×',20,'#e0c58b')
        elif index==1:
            text(0,10,456,26,'DRAG INSIDE THE MINT OUTLINE',11,mint)
            if self.profile.isNull():
                button(103,68,250,78)
            else:
                pic = self.profile.scaled(250,78,Qt.KeepAspectRatio,Qt.SmoothTransformation)
                p.drawPixmap((456-pic.width())//2,(214-pic.height())//2,pic)
            p.setPen(QPen(QColor(mint),2,Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(97,61,262,92)
            for x,y in [(97,61),(359,153)]:
                p.fillRect(x-4,y-4,9,9,QColor(mint))
            text(38,42,58,22,'Start',12)
            text(360,153,60,22,'End',12)
            text(0,177,456,26,'Your saved crop' if not self.profile.isNull() else 'Label + border only',13)
        else:
            panel(32,20,392,180,'#1c2531')
            text(49,33,115,32,'Auto-accept',15)
            panel(331,34,65,30,mint)
            text(331,34,65,30,'ON',13,'#15372f')
            panel(59,83,20,20,mint if index==2 else '#4c596b')
            if index==2:
                text(59,82,20,20,'✓',15,'#102721')
            text(86,78,86,30,'Test mode',14)
            panel(55,123,346,56,'#0d141e')
            text(55,123,346,56,'TEST: Accept located' if index==2 else 'Acceptance confirmed by TFT',14,mint)
        p.end()
        return canvas
