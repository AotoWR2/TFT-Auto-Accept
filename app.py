from __future__ import annotations
import json
from io import BytesIO
import os
import sys
import threading
import time
from pathlib import Path
import numpy as np
from PIL import Image
import windows as win
from profile_data import settings, safe_crop, valid_log, valid_size, safe_error, save_bytes
from guide import Guide
from confirmation import visual_acceptance, unchanged_target
from core import ready_seconds, LogTail, event, locate, age_seconds
from PySide6.QtCore import Qt, QTimer, Signal, QObject, QRect, QLockFile
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QIcon
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,
    QLabel,QPushButton,QCheckBox,QFileDialog,QMessageBox,QTextEdit,QDialog,
    QSystemTrayIcon,QMenu,QFrame)

DATA = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'TFTQueue'
DATA.mkdir(parents=True,exist_ok=True)
DEFAULT_LOG = str(Path(os.environ.get('LOCALAPPDATA',''))/'TFT/Saved/Logs/TFT.log')

def load_config():
    return settings(DATA)


class Worker(QObject):
    message = Signal(str)
    state = Signal(str)
    snapshot = Signal(object)
    stopped = Signal()

    def __init__(self):
        super().__init__()
        self.stop_event = threading.Event()
        self.thread = None

    def start(self, config, calibration=False, dry=True):
        self.stop_event.clear()
        self.thread = threading.Thread(target=self.run,args=(dict(config),calibration,dry),daemon=True)
        self.thread.start()

    def run(self, config, calibration, dry):
        try:
            path = config.get('log', DEFAULT_LOG)
            if not valid_log(path):
                self.message.emit('Select a local TFT log before monitoring.')
                return
            tail = LogTail(path)
            tail.read()
            if not calibration:
                image = safe_crop(DATA/'accept.png', config.get('size'))
                if image is None or not valid_size(config.get('size')):
                    self.message.emit('Invalid saved button. Capture Accept again.')
                    return
                template = np.array(image)
            pending = 0.0
            clicked = False
            attempts = 0
            ocr_available = True
            last_pop = None
            timer = None
            scans = 0
            started = 0.0
            last_mode = None
            misses = 0
            wide = False
            next_attempt = 0.0
            previous = None
            reason = 'Button not confidently located'
            last_status = ''
            self.message.emit('Watching new log entries. F9 stops immediately.')
            def poll():
                nonlocal pending, clicked, attempts, next_attempt, previous, reason, last_pop
                nonlocal timer, scans, started, last_mode, misses, wide
                for line in tail.read():
                    seconds = ready_seconds(line)
                    if seconds is not None and -1 <= age_seconds(line) <= 2:
                        timer = (time.monotonic(), seconds-max(0,age_seconds(line)))
                    kind = event(line)
                    if kind == 'pop' and line != last_pop and not pending:
                        last_pop = line
                        started = time.monotonic()
                        pending = started + 9.5 - max(0,age_seconds(line))
                        if timer and started-timer[0] < 2:
                            pending = min(pending,timer[0]+timer[1]-.5)
                        timer = None
                        scans, last_mode, misses, wide = 0, None, 0, False
                        clicked, previous, attempts, next_attempt = False, None, 0, 0.0
                        reason = 'Button not confidently located'
                        self.message.emit(f'Fresh queue pop detected. Scan window {max(0,pending-started):.1f}s.')
                    elif kind == 'accepted' and (pending or clicked):
                        pending = 0
                        self.message.emit('Acceptance confirmed by TFT after tool click.' if clicked else 'TFT reports acceptance; no click was sent by this tool.')
                        clicked = False
                    elif kind == 'cancel':
                        if pending and clicked:
                            self.message.emit('Ready check ended without confirmation.')
                        pending, clicked = 0, False

            while not self.stop_event.wait(.06 if pending else .2):
                poll()
                now = time.monotonic()
                hwnd = win.find_window()
                status = 'Waiting for verified TFT' if not hwnd else ('Waiting for log file' if not tail.path.exists() else 'Watching queue')
                if status != last_status:
                    self.state.emit(status)
                    last_status = status
                if not pending:
                    continue
                if now >= pending:
                    self.message.emit(f'{scans} scans. ' + ('No confirmation before timeout.' if clicked else reason+'; no click.'))
                    pending = 0
                    continue
                if not hwnd:
                    reason = 'No unique verified TFT window found'
                    continue
                if now<next_attempt:
                    continue
                foreground = win.restore(hwnd)
                if not foreground and self.stop_event.wait(.045):
                    break
                background = not foreground and win.user.GetForegroundWindow()!=hwnd
                capture_frame = win.capture
                mode = 'foreground'
                if background:
                    capture_frame = win.visible_capture
                    mode = 'visible without focus'
                scans += 1
                try:
                    try:
                        frame, rect = capture_frame(hwnd)
                    except OSError:
                        if not background:
                            raise
                        capture_frame = win.background_capture
                        mode = 'window only'
                        frame, rect = capture_frame(hwnd)
                except OSError as exc:
                    previous = None
                    reason = safe_error(exc)
                    if scans == 1 or scans % 10 == 0:
                        self.message.emit(f'Scan {scans} (+{time.monotonic()-started:.2f}s) {reason}')
                    continue
                if mode != last_mode:
                    previous = None
                    last_mode, misses, wide = mode, 0, False
                    self.message.emit(f'Scan {scans} (+{time.monotonic()-started:.2f}s) {mode}.')
                if calibration:
                    if mode == 'visible without focus':
                        continue
                    self.snapshot.emit(frame)
                    break
                # Check the expected UI scale first. Periodically expand to all scales.
                fast = not wide and misses % 4 != 3
                match = locate(frame,template,tuple(config['size']),fast=fast)
                if match and mode == 'visible without focus' and not win.visible_at(hwnd,match[0],rect):
                    match = None
                if match:
                    wide = not fast
                    misses = 0
                else:
                    wide = False
                    misses += 1
                if match or scans % 5 == 0:
                    result = f'Accept {match[1]:.1%}' if match else 'searching'
                    self.message.emit(f'Scan {scans} (+{time.monotonic()-started:.2f}s) {mode}, {result}.')
                current_pop = last_pop
                poll()
                if not pending or last_pop != current_pop or time.monotonic() >= pending:
                    continue
                if clicked and ocr_available:
                    try:
                        visual = visual_acceptance(frame)
                    except Exception:
                        visual = False
                        ocr_available = False
                        self.message.emit('Screen text unavailable. Waiting for TFT log confirmation.')
                    poll()
                    if not pending or last_pop != current_pop:
                        continue
                    if visual:
                        pending, clicked = 0, False
                        self.message.emit('Match accepted on screen. Clicks stopped.')
                        continue
                if not match:
                    reason = ('No usable Accept image in background. Bring TFT forward'
                              if background else 'Button not confidently located; recapture if its appearance changed')
                    previous = None
                    continue
                point,score = match
                stable = previous and previous[1:]==(rect,hwnd,background) and np.linalg.norm(np.array(previous[0])-point)<5
                previous = (point,rect,hwnd,background)
                if not stable:
                    continue
                if self.stop_event.is_set() or time.monotonic()>=pending:
                    continue
                def still_ready():
                    # The game or user can respond during image recognition or hover.
                    try:
                        fresh, bounds = capture_frame(hwnd)
                    except OSError:
                        return False
                    if mode == 'visible without focus' and not win.visible_at(hwnd,point,rect):
                        return False
                    if bounds != rect or not unchanged_target(frame, fresh, point, template, config['size']):
                        return False
                    poll()
                    return (last_pop == current_pop and time.monotonic() < pending
                            and not self.stop_event.is_set())

                click_target = win.window_click if background else win.click
                if dry:
                    self.message.emit(f'TEST: Accept located ({score:.1%}); no mouse input sent.')
                    pending = 0
                elif click_target(hwnd,point,rect,cancel=self.stop_event,verify=still_ready):
                    clicked = True
                    attempts += 1
                    next_attempt = time.monotonic()+.85
                    previous = None
                    method = 'TFT window (background)' if background else win.INPUT_BACKEND
                    self.message.emit(f'Click {attempts}: {method} ({score:.1%}). Waiting for TFT confirmation.')
                elif pending and last_pop == current_pop:
                    previous = None
                    next_attempt = time.monotonic()+.55
                    reason = 'Click guard blocked input: target changed, cursor moved or input busy'
                    self.message.emit(reason+'; rechecking before retry.')
        except Exception as exc:
            self.message.emit(f'Stopped: {safe_error(exc)}')
        finally:
            self.stopped.emit()

class CropDialog(QDialog):
    def __init__(self,frame,parent):
        super().__init__(parent)
        self.setWindowTitle('Select the Accept button — drag a tight rectangle including its text')
        self.frame = frame
        h,w = frame.shape[:2]
        self.factor = min(1,1100/w,700/h)
        image = QImage(frame.data,w,h,frame.strides[0],QImage.Format.Format_RGB888).copy()
        self.pixmap = QPixmap.fromImage(image).scaled(round(w*self.factor),round(h*self.factor),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        self.setFixedSize(self.pixmap.size())
        self.origin = None
        self.selection = QRect()
        self.crop = None
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self,e):
        p = QPainter(self)
        p.drawPixmap(0,0,self.pixmap)
        p.setPen(QPen(QColor('#57dfbd'),2))
        p.drawRect(self.selection)

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.origin = e.position().toPoint()

    def mouseMoveEvent(self,e):
        if self.origin is not None:
            self.selection = QRect(self.origin,e.position().toPoint()).normalized().intersected(self.rect())
            self.update()

    def mouseReleaseEvent(self,e):
        if self.origin is None:
            return
        self.mouseMoveEvent(e)
        self.origin = None
        r = self.selection
        x,y,w,h = [round(v/self.factor) for v in (r.x(),r.y(),r.width(),r.height())]
        if w<25 or h<12 or w>self.frame.shape[1]*.6 or h>self.frame.shape[0]*.3:
            QMessageBox.information(self,'Select just Accept','Drag around the complete Accept button, including its text and border. Avoid the whole popup.')
            return
        crop = self.frame[y:y+h,x:x+w].copy()
        if np.std(np.mean(crop,axis=2))<12:
            QMessageBox.information(self,'More detail needed','Include the button text and border in your selection.')
            return
        self.crop = crop
        self.accept()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.running = False
        self.setWindowTitle('TFT Queue 1.1')
        self.setFixedWidth(416)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(22,20,22,16)
        layout.setSpacing(14)

        def label(text, style):
            widget = QLabel(text)
            widget.setStyleSheet(style)
            return widget

        muted = 'color:#a6afbf;font-size:12px;'
        title = 'font-size:15px;font-weight:600;'
        top = QHBoxLayout()
        logo = QLabel()
        icon = QIcon(str(Path(__file__).with_name('queue.ico')))
        self.setWindowIcon(icon)
        logo.setPixmap(icon.pixmap(44,44))
        top.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('TFT Queue','font-size:21px;font-weight:700;'))
        titles.addWidget(label('Standalone client  /  v1.1',muted))
        top.addLayout(titles)
        top.addStretch()
        help_button = QPushButton('?')
        help_button.setFixedSize(30,30)
        help_button.setStyleSheet('padding:0;border-radius:15px;font-size:16px;font-weight:700;')
        help_button.setToolTip('Open visual setup guide (F1)')
        help_button.setAccessibleName('Visual setup guide')
        help_button.setShortcut('F1')
        help_button.clicked.connect(lambda: Guide(self, DATA/'accept.png').exec())
        top.addWidget(help_button)
        self.badge = QLabel('Inactive')
        self.badge.setObjectName('badge')
        top.addWidget(self.badge,0,Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(top)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet('background:#323844;')
        layout.addWidget(line)
        row = QHBoxLayout()
        words = QVBoxLayout()
        words.setSpacing(3)
        words.addWidget(label('Auto-accept',title))
        self.detail = label('Capture Accept once to get started.',muted)
        words.addWidget(self.detail)
        row.addLayout(words)
        row.addStretch()
        self.toggle = QPushButton('OFF')
        self.toggle.setObjectName('toggle')
        self.toggle.setCheckable(True)
        self.toggle.setFixedSize(72,34)
        self.toggle.clicked.connect(self.toggle_run)
        row.addWidget(self.toggle)
        layout.addLayout(row)
        self.test = QCheckBox('Test mode')
        self.test.setChecked(True)
        layout.addWidget(self.test)
        self.hint = label('',muted)
        self.test.toggled.connect(self.update_hint)
        self.update_hint()
        layout.addWidget(self.hint)
        self.setup = QPushButton('Capture Accept on next queue pop')
        self.setup.setObjectName('capture')
        self.setup.clicked.connect(self.calibrate)
        layout.addWidget(self.setup)
        buttons = QHBoxLayout()
        self.path_button = QPushButton('Choose TFT log...')
        self.path_button.clicked.connect(self.choose_log)
        buttons.addWidget(self.path_button)
        folder = QPushButton('Settings folder')
        folder.clicked.connect(lambda: os.startfile(DATA))
        buttons.addWidget(folder)
        layout.addLayout(buttons)
        activity = QHBoxLayout()
        activity.addWidget(label('Activity',title))
        activity.addStretch()
        clear = QPushButton('Clear')
        clear.setObjectName('clear')
        activity.addWidget(clear)
        layout.addLayout(activity)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.document().setMaximumBlockCount(200)
        clear.clicked.connect(self.log.clear)
        self.log.setFixedHeight(122)
        layout.addWidget(self.log)
        footer = QHBoxLayout()
        footer.addWidget(label('F8   Capture     /     F9   Stop',muted))
        footer.addStretch()
        leave = QPushButton('Quit')
        leave.setObjectName('clear')
        leave.clicked.connect(self.quit)
        footer.addWidget(leave)
        layout.addLayout(footer)
        self.setFixedHeight(layout.sizeHint().height()+8)
        self.worker = Worker()
        self.worker.message.connect(self.note)
        self.worker.state.connect(self.detail.setText)
        self.worker.snapshot.connect(self.crop)
        self.worker.stopped.connect(self.finished)
        self.tray = QSystemTrayIcon(self.windowIcon(),self)
        self.tray.setToolTip('TFT Queue — inactive')
        menu = QMenu()
        menu.addAction('Show TFT Queue',self.showNormal)
        menu.addAction('Stop',self.stop)
        menu.addSeparator()
        menu.addAction('Quit',self.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.showNormal() if reason==QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray.show()
        self.keys = set()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.hotkeys)
        self.timer.start(60)
        self.note('Button profile ready.' if self.profile_ready() else 'Setup: capture a real Accept button, then try Test mode.')

        self.finished()

    def update_hint(self):
        self.hint.setText('Detects Accept without moving your mouse.' if self.test.isChecked()
                          else 'Moves your mouse and clicks Accept when enabled.')

    def profile_ready(self):
        size = self.config.get('size')
        return valid_size(size) and safe_crop(DATA/'accept.png', size) is not None

    def note(self,text):
        self.log.append(f'{time.strftime("%H:%M:%S")}  {text}')
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
        try:
            path = DATA/'diagnostics.txt'
            if path.is_symlink():
                return
            if path.exists() and path.stat().st_size>256000:
                path.write_text('')
            with path.open('a',encoding='utf-8') as f:
                f.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")}  {text}\n')
        except OSError:
            pass

    def save(self):
        try:
            save_bytes(DATA/'settings.json', json.dumps(self.config,indent=2).encode())
        except OSError:
            self.note('Could not save settings. Check the settings folder.')

    def choose_log(self):
        path,_ = QFileDialog.getOpenFileName(self,'Select TFT.log',self.config.get('log',DEFAULT_LOG),'TFT logs (*.log)')
        if path:
            if not valid_log(path):
                self.note('Choose a local .log file.')
                return
            self.config['log'] = path
            self.save()
            self.note('Log location updated.')

    def begin(self,calibration=False):
        if self.worker.thread and self.worker.thread.is_alive():
            return
        self.running = True
        self.toggle.setChecked(True)
        self.toggle.setText('STOP' if calibration else 'ON')
        self.badge.setStyleSheet('background:#193e37;color:#7aefcf;')
        self.badge.setText('Capture armed' if calibration else ('Testing' if self.test.isChecked() else 'Active'))
        self.tray.setToolTip('TFT Queue — '+self.badge.text())
        self.setup.setEnabled(False)
        self.path_button.setEnabled(False)
        self.test.setEnabled(False)
        self.worker.start(self.config,calibration,self.test.isChecked())

    def toggle_run(self,checked):
        if not checked:
            self.stop()
        elif not self.profile_ready():
            self.toggle.setChecked(False)
            self.note('Capture the Accept button first.')
        else:
            self.begin()

    def stop(self):
        self.worker.stop_event.set()
        if self.running:
            self.detail.setText('Stopping...')

    def finished(self):
        self.running = False
        self.toggle.setChecked(False)
        self.toggle.setText('OFF')
        self.badge.setStyleSheet('')
        self.badge.setText('Inactive')
        self.detail.setText('Button profile ready' if self.profile_ready() else 'Capture Accept once to get started.')
        self.tray.setToolTip('TFT Queue — inactive')
        self.setup.setEnabled(True)
        self.path_button.setEnabled(True)
        self.test.setEnabled(True)

    def calibrate(self):
        self.note('Queue manually in TFT. On the next popup, a frozen image opens for button selection. Accept the real match yourself.')
        self.begin(calibration=True)

    def crop(self,frame):
        dialog = CropDialog(frame,self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try:
                encoded = BytesIO()
                Image.fromarray(dialog.crop).save(encoded, format='PNG')
                save_bytes(DATA/'accept.png', encoded.getvalue())
            except OSError:
                self.note('Could not save the capture. Check the settings folder.')
                return
            self.config['size'] = [frame.shape[1],frame.shape[0]]
            self.save()
            self.note('Accept profile saved. Use Test mode on your next queue pop.')
        if not self.running:
            self.finished()
        self.showNormal()

    def hotkeys(self):
        pressed = {k for k in (0x77,0x78) if win.user.GetAsyncKeyState(k)&0x8000}
        fresh = pressed-self.keys
        self.keys = pressed
        if 0x78 in fresh:
            self.stop()
            self.note('Emergency stop requested (F9).')
        if 0x77 in fresh and not self.running:
            hwnd = win.find_window()
            try:
                if not hwnd:
                    raise OSError('Open one standalone TFT client first.')
                frame,_ = win.capture(hwnd)
                self.crop(frame)
            except OSError as exc:
                self.note(safe_error(exc))

    def closeEvent(self,e):
        e.ignore()
        self.hide()
        self.tray.showMessage('TFT Queue','Still running in the tray. F9 stops; tray menu → Quit exits.',QSystemTrayIcon.MessageIcon.Information,2000)

    def quit(self):
        self.worker.stop_event.set()
        if self.worker.thread:
            self.worker.thread.join(timeout=3)
        self.tray.hide()
        QApplication.quit()

def main():
    app = QApplication(sys.argv)
    lock = QLockFile(str(DATA/'app.lock'))
    if not lock.tryLock(0):
        QMessageBox.information(None,'TFT Queue','TFT Queue is already running. Open it from the system tray.')
        return
    app.setQuitOnLastWindowClosed(False)
    app.setStyle('Fusion')
    app.setStyleSheet('''
        QWidget {background:#161a22;color:#f3f4f7;font-family:"Segoe UI";font-size:12px;}
        QPushButton {background:#2b2d35;border:1px solid #3b3e49;border-radius:8px;padding:9px;}
        QPushButton:hover {background:#373a45;border-color:#67e6c1;}
        QPushButton:checked {background:#67e6c1;color:#122920;font-weight:bold;}
        QPushButton:disabled {color:#686c78;}
        QTextEdit {background:#0f131a;border:1px solid #2d303a;border-radius:8px;padding:7px;color:#aab3c4;font-size:12px;}
        QLabel#badge {background:#292f3b;color:#c1cada;border-radius:13px;padding:6px 12px;font-weight:600;}
        QPushButton#toggle {border-radius:16px;font-weight:700;padding:3px;}
        QPushButton#capture {background:#72e6c6;color:#102721;border:none;font-weight:700;padding:12px;}
        QPushButton#capture:hover {background:#97f2da;}
        QPushButton#capture:disabled {background:#303846;color:#9daab9;}
        QPushButton#clear {background:transparent;color:#87dfcc;border:none;padding:2px 5px;}
        QPushButton#clear:hover {color:white;}
        QCheckBox {spacing:9px;font-weight:600;font-size:14px;}
        QCheckBox::indicator {width:17px;height:17px;}
    ''')
    window = MainWindow()
    window.show()
    if '--check-guide' in sys.argv:
        def preview_guide():
            dialog = Guide(window, DATA/'accept.png')
            dialog.show()
            for page in range(4):
                dialog.show_page(page)
                app.processEvents()
                dialog.grab().save(str(DATA/f'guide-{page}.png'))
            dialog.close()
            window.grab().save(str(DATA/'main.png'))
            try:
                import cv2
                frame = np.zeros((720,1280,3),np.uint8)
                cv2.putText(frame,'MATCH ACCEPTED',(400,400),0,1.4,(255,255,255),3)
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(1) as pool:
                    result = pool.submit(visual_acceptance, frame).result(timeout=8)
                    (DATA/'ocr-check.txt').write_text(str(result))
            except Exception as exc:
                (DATA/'ocr-check.txt').write_text(safe_error(exc))
            window.quit()
        QTimer.singleShot(200,preview_guide)
    if '--preview' in sys.argv:
        QTimer.singleShot(500,lambda: (window.grab().save(str(Path.cwd()/'preview.png')),window.quit()))
    sys.exit(app.exec())

if __name__=='__main__':
    main()
