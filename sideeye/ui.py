from __future__ import annotations

import html
import json
import sys
from datetime import date

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, QUrl, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QAction, QColor, QDesktopServices, QFont, QIcon, QPainter, QPen, QPixmap, QLinearGradient
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QMenu, QMessageBox, QPushButton, QScrollArea, QSpinBox, QSlider,
    QStackedWidget, QSystemTrayIcon, QTextBrowser, QVBoxLayout, QWidget, QGraphicsOpacityEffect)

from .analysis import validate_endpoint
from .reports import demo_report
from .settings import protect, save
from .credentials import forget
from .platforms import platform_notice
from .visuals import icon, native_backdrop
from .orb import OrbHost, Orb

STYLE = '''
QWidget { background:transparent; color:#ffffff; font-family:'Segoe UI'; font-size:13px; }
QLabel { background:transparent; } QLabel#muted { color:#b7b7b7; font-size:12px; }
QLabel#title { font-size:21px; font-weight:700; } QLabel#number {font-size:18px;font-weight:600;}
QPushButton { background:rgba(255,255,255,13); border:0; border-radius:20px; padding:10px 16px; min-height:22px; }
QPushButton:hover {background:rgba(255,255,255,28);} QPushButton:pressed {background:rgba(255,255,255,40);}
QPushButton:focus {background:rgba(242,91,208,35);} QPushButton:checked {background:rgba(255,255,255,32);}
QPushButton#primary {background:#F25BD0;color:#101010;border:0;font-weight:600;border-radius:20px;}
QPushButton#primary:hover {background:#fff;}
QPushButton#captureAction {background:#ffffff;color:#101010;border:0;border-radius:25px;padding:0;min-height:52px;max-height:52px;font-weight:600;}
QPushButton#captureAction:hover {background:#e6e6e6;}
QPushButton#captureAction:pressed {background:#cccccc;}
QSlider::groove:horizontal {height:4px;background:#343434;border-radius:2px;}
QSlider::sub-page:horizontal {background:#F25BD0;border-radius:2px;}
QSlider::handle:horizontal {background:white;width:16px;margin:-6px 0;border-radius:8px;} QPushButton:disabled {color:#707070;}
QLineEdit,QSpinBox,QComboBox {background:rgba(10,10,10,160);border:0;border-radius:20px;padding:10px;min-height:22px;selection-background-color:#555555;}
QLineEdit:focus,QSpinBox:focus,QComboBox:focus {background:rgba(242,91,208,35);}
QComboBox QAbstractItemView {background:#202020;color:#ffffff;selection-background-color:#444444;}
QCheckBox {spacing:10px;min-height:32px;} QCheckBox::indicator {width:20px;height:20px;}
QCheckBox::indicator:unchecked {border:0;border-radius:10px;background:#202020;}
QCheckBox::indicator:checked {border:0;border-radius:10px;background:#F25BD0;}
QListWidget,QTextBrowser {background:rgba(255,255,255,8);border:0;border-radius:24px;padding:14px;}
QListWidget::item {padding:12px;} QListWidget::item:selected {background:#444444;color:#fff;}
QScrollArea {border:0;} QToolTip,QMenu {background:#202020;color:white;padding:8px;border:0;}
QMenu::item {padding:8px 18px;} QMenu::item:selected {background:#444444;border-radius:5px;}
QScrollBar:vertical {background:transparent;width:7px;margin:3px;} QScrollBar::handle:vertical {background:#666666;border-radius:3px;min-height:28px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;} QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
'''


STYLE = STYLE.replace("'Segoe UI'", "'Helvetica Neue'" if sys.platform == 'darwin' else "'DejaVu Sans'" if sys.platform.startswith('linux') else "'Segoe UI'")

def label(text, style=None):
    item = QLabel(text)
    item.setWordWrap(True)
    item.setTextFormat(Qt.PlainText)
    if style:
        item.setObjectName(style)
    return item


def button(text, action, primary=False):
    result = QPushButton(text)
    if primary:
        result.setObjectName('primary')
    result.clicked.connect(action)
    return result


class Coverage(QWidget):
    def __init__(self):
        super().__init__()
        self.hours = [0]*24
        self.setMinimumHeight(118)
        self.setAccessibleName('Hourly screenshot count')

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        width = (self.width()-34) / 24
        peak = max(self.hours + [1])
        p.setPen(QColor('#b7b7b7'))
        p.setFont(QFont(QApplication.font().family(), 8))
        p.drawText(0, 15, str(peak))
        p.drawText(0, 87, '0')
        p.setPen(Qt.NoPen)
        for index, value in enumerate(self.hours):
            height = max(2, value / peak * 72)
            p.setBrush(QColor('#F25BD0' if value else '#333333'))
            p.drawRoundedRect(QRectF(30+index*width, 88-height, max(2,width-4),height),2,2)
        p.setPen(QColor('#b7b7b7'))
        for index, text in ((0,'00'), (6,'06'), (12,'12'), (18,'18'), (23,'23h')):
            p.drawText(int(30+index*width),110,text)


class PetWidget(QWidget):
    def __init__(self, window):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.window = window
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(48, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName('Side-eye. Click to open controls. Right click for menu.')
        self.setToolTip('Click: controls · Drag: move · Right click: menu')
        self.origin = None
        self.moved = False
        available = QApplication.primaryScreen().availableGeometry()
        self.move(available.right()-64, available.bottom()-40)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20,20,20,210))
        p.drawRoundedRect(QRectF(0,0,48,24),12,12)
        p.setBrush(QColor('#F25BD0' if self.window.engine.gate.active else '#777777'))
        p.drawEllipse(QRectF(20,8,8,8))

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.window.menu.popup(event.globalPosition().toPoint())
        elif event.button() == Qt.LeftButton:
            self.origin = event.globalPosition().toPoint() - self.pos()
            self.moved = False

    def mouseMoveEvent(self, event):
        if self.origin is not None and event.buttons() & Qt.LeftButton:
            new = event.globalPosition().toPoint() - self.origin
            if (new-self.pos()).manhattanLength() > 2:
                self.moved = True
            self.move(new)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and not self.moved:
            self.window.open_panel()
        self.origin = None


class Window(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.background_alpha = 255
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.drag_origin = None
        self.setWindowTitle('Side-eye')
        self.resize(460, 580)
        self.setMinimumSize(440, 560)
        self.setStyleSheet(STYLE)
        main = QVBoxLayout(self)
        main.setContentsMargins(20,18,20,16)
        main.setSpacing(12)
        top = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(icon('side-eye-mark',size=34).pixmap(34,34))
        top.addWidget(mark)
        brand = label('side-eye')
        brand.setStyleSheet('font-size:22px;font-weight:600;')
        top.addWidget(brand)
        top.addStretch()
        close = button('',self.close)
        close.setIcon(icon('x'))
        close.setFixedSize(44,44)
        close.setToolTip('Hide to tray')
        close.setAccessibleName('Hide to tray')
        top.addWidget(close)
        main.addLayout(top)
        tabs = QHBoxLayout()
        self.stack = QStackedWidget()
        self.tabs=[]
        for index, (name,glyph) in enumerate((('Today','scan-eye'),('Reports','notebook-pen'),('Connection','sliders-horizontal'))):
            tab=button(name, lambda checked=False, i=index: self.select(i))
            tab.setIcon(icon(glyph))
            tab.setCheckable(True)
            self.tabs.append(tab)
            tabs.addWidget(tab)
        self.tabs[0].setChecked(True)
        self.navigation=Orb(self,navigation=True)
        self.navigation.setFixedHeight(90)
        self.navigation.action.connect(self.select)
        main.addWidget(self.navigation)
        for tab in self.tabs:
            tab.hide()
        main.addWidget(self.stack, 1)
        self.build_today()
        self.build_reports()
        self.build_settings()
        self.setWindowIcon(icon('side-eye-mark',size=64))
        self.tray = QSystemTrayIcon(icon('side-eye-mark',size=64), self)
        self.menu = QMenu()
        self.menu.addAction('Open Side-eye', self.open_panel)
        self.start_action = self.menu.addAction('Start Side-eye', self.toggle)
        self.menu.addAction('Show / hide indicator', self.toggle_pet)
        self.menu.addSeparator()
        self.menu.addAction('Quit Side-eye', self.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda reason: self.open_panel() if reason == QSystemTrayIcon.Trigger else None)
        if not engine.preview:
            self.tray.show()
        self.pet = PetWidget(self)
        if engine.settings['widget'] and not engine.preview:
            self.pet.show()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.fade_effect=QGraphicsOpacityEffect(self.stack)
        self.fade_effect.setOpacity(1.)

        self.fade=QPropertyAnimation(self.fade_effect,b'opacity',self)
        self.fade.setDuration(180)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.backdrop_available=native_backdrop(self)
        self.transparency.setToolTip('Background only. Native blur is Windows-specific; other desktops use translucent color.')
        self.refresh()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(),Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(16,16,16,self.background_alpha))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),34,34)

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton and event.position().y()<78:
            self.drag_origin=event.globalPosition().toPoint()-self.pos()

    def mouseMoveEvent(self,event):
        if self.drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint()-self.drag_origin)

    def mouseReleaseEvent(self,event):
        self.drag_origin=None

    def build_today(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0,8,0,0)
        layout.setSpacing(10)
        self.hero=OrbHost(reduced=self.engine.settings.get('reduced_motion',False))
        layout.addWidget(self.hero, 1)
        self.headline = label('Off duty.', 'title')
        self.capture = label('')
        layout.addWidget(self.capture)
        self.toggle_button = button('Start', self.toggle, True)
        self.toggle_button.setToolTip('Start enables screenshots and the configured AI. Stop disables both.')
        self.toggle_button.setIcon(icon('power','#101010'))
        self.toggle_button.setObjectName('captureAction')
        self.toggle_button.setFixedSize(180,52)
        controls=QHBoxLayout()
        controls.addWidget(self.headline)
        controls.addStretch()
        controls.addWidget(self.toggle_button)
        layout.addLayout(controls)
        stats = QHBoxLayout()
        self.count = label('0', 'number')
        self.space = label('0 MB', 'number')
        self.count.setToolTip('Screenshots saved today')
        self.space.setToolTip('Pending image storage')
        stats.addWidget(self.count)
        stats.addStretch()
        stats.addWidget(self.space)
        layout.addLayout(stats)
        self.analysis = label('', 'muted')
        layout.addWidget(self.analysis)
        sample=button('Sample report', self.example)
        sample.setStyleSheet('QPushButton {background:transparent;color:#b7b7b7;padding:0;border:0;} QPushButton:hover {color:white;}')
        sample.setFixedSize(150,32)
        layout.addWidget(sample,0,Qt.AlignHCenter)
        self.stack.addWidget(page)

    def build_reports(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0,0,0,0)
        self.report_picker = QComboBox()
        self.report_picker.currentIndexChanged.connect(self.load_report)
        layout.addWidget(self.report_picker)
        self.report_text = QTextBrowser()
        self.report_text.setOpenExternalLinks(False)
        layout.addWidget(self.report_text, 1)
        self.coverage = Coverage()
        layout.addWidget(self.coverage)
        self.export = button('Open report', self.open_report)
        layout.addWidget(self.export)
        self.stack.addWidget(page)
        self.report_paths = []
        self.refresh_reports()

    def build_settings(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        form = QVBoxLayout(page)
        form.setContentsMargins(0,0,12,0)
        form.setSpacing(12)
        form.addWidget(label('Connection', 'title'))
        form.addWidget(label(platform_notice(), 'muted'))
        transparency_row=QHBoxLayout()
        transparency_row.addWidget(label('Background'))
        transparency_row.addStretch()
        self.transparency_value=label('')
        transparency_row.addWidget(self.transparency_value)
        form.addLayout(transparency_row)
        self.transparency=QSlider(Qt.Horizontal)
        self.transparency.setRange(0,100)
        self.transparency.setAccessibleName('Background glass: solid to transparent')
        self.transparency.setValue(self.engine.settings.get('transparency',0))
        self.transparency.valueChanged.connect(self.set_transparency)
        form.addWidget(self.transparency)
        self.set_transparency(self.transparency.value())
        self.endpoint = QLineEdit(self.engine.settings['endpoint'])
        self.endpoint.setToolTip('OpenAI-compatible vision endpoint. Cloud providers receive selected screenshots and window titles.')
        self.endpoint.setPlaceholderText('https://api.openai.com/v1 or http://localhost:1234/v1')
        self.model = QLineEdit(self.engine.settings['model'])
        self.model.setPlaceholderText('Vision model ID')
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText('Saved securely' if self.engine.settings['encrypted_key'] else 'Optional')
        self.exclusions = QLineEdit(', '.join(self.engine.settings['excluded_titles']))
        for caption, field in (('Endpoint',self.endpoint),('Model',self.model),('API key',self.key),('Exclude titles',self.exclusions)):
            name = label(caption)
            name.setBuddy(field)
            field.setAccessibleName(caption)
            form.addWidget(name)
            form.addWidget(field)
        self.clear_key = QCheckBox('Remove saved API key')
        form.addWidget(self.clear_key)
        self.budget = QSpinBox()
        self.budget.setRange(1,100)
        self.budget.setValue(self.engine.settings['max_gib'])
        self.budget.setSuffix(' GiB limit')
        self.budget.setAccessibleName('Image storage limit')
        form.addWidget(self.budget)
        self.motion=QCheckBox('Reduced motion')
        self.motion.setChecked(self.engine.settings.get('reduced_motion',False))
        self.motion.toggled.connect(self.hero.set_reduced)
        self.motion.toggled.connect(lambda value:self.navigation.sync(reduced=value))
        self.navigation.sync(reduced=self.engine.settings.get('reduced_motion',False))
        form.addWidget(self.motion)
        self.saved = label('', 'muted')
        form.addWidget(button('Data folder', lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.engine.store.root)))))
        form.addWidget(button('User guide & privacy', self.show_user_guide))
        form.addStretch()
        scroll.setWidget(page)
        settings_page=QWidget()
        settings_layout=QVBoxLayout(settings_page)
        settings_layout.setContentsMargins(0,0,0,0)
        settings_layout.addWidget(scroll,1)
        settings_layout.addWidget(self.saved)
        settings_layout.addWidget(button('Save',self.save_settings,True))
        self.stack.addWidget(settings_page)

    def show_user_guide(self):
        import sys
        from pathlib import Path
        root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
        viewer = QTextBrowser()
        viewer.setWindowTitle('Side-eye — User guide & privacy')
        viewer.setOpenExternalLinks(True)
        viewer.setMarkdown((root / 'USER_GUIDE.md').read_text('utf-8'))
        viewer.resize(760, 650)
        viewer.show()
        self.guide_viewer = viewer

    def set_transparency(self,value):
        self.background_alpha=round(255*(1-value/100))
        self.transparency_value.setText('Solid' if value==0 else 'Clear' if value==100 else f'{value}%')
        self.update()

    def toggle(self):
        if self.engine.gate.active:
            self.engine.stop()
        else:
            self.engine.start()
        self.refresh()

    def refresh(self):
        active = self.engine.gate.active
        self.hero.orb.sync(active=active)
        self.pet.update()
        self.sync_orb_host()
        self.headline.setText('On duty.' if active else 'Off duty.')
        status=self.engine.capture_status
        self.capture.setText(status)
        self.capture.setVisible(not status.startswith(('Inactive', 'Starting', 'Watching')))
        self.pet.setToolTip(('Active' if active else 'Inactive') + ' ? Click: controls ? Drag: move ? Right click: menu')
        self.analysis.setText(self.engine.analysis_status)
        self.analysis.setVisible(active and not self.engine.analysis_status.startswith(('Waiting', 'Stopped', 'Images stay local')))
        text = 'Stop Side-eye' if active else 'Start Side-eye'
        self.toggle_button.setText('Stop' if active else 'Start')
        self.start_action.setText(text)
        self.tray.setToolTip('Side-eye · ' + ('active' if active else 'inactive'))
        if self.isVisible():
            stats = self.engine.store.stats(date.today().isoformat())
            self.count.setText(f"{stats['count']:,} frames")
            self.space.setText(f"{stats['total_bytes']/1024**2:.1f} MB")

    def select(self, index):
        self.stack.setCurrentIndex(index)
        self.navigation.sync(selected=index)
        self.sync_orb_host()
        for i,tab in enumerate(self.tabs):
            tab.setChecked(i==index)
        if not self.engine.settings.get('reduced_motion',False):
            self.fade.stop()
            self.fade.setStartValue(.45)
            self.fade.setEndValue(1.)
            self.fade.start()
        if index == 1:
            self.refresh_reports()

    def refresh_reports(self):
        self.report_picker.blockSignals(True)
        self.report_paths = self.engine.store.report_list()
        self.report_picker.clear()
        for path in self.report_paths:
            self.report_picker.addItem(path.stem)
        self.report_picker.addItem('Example report · synthetic data')
        self.report_picker.blockSignals(False)
        self.load_report(self.report_picker.currentIndex())

    def example(self):
        self.select(1)
        self.report_picker.setCurrentIndex(len(self.report_paths))

    def load_report(self, index):
        if index < 0:
            return
        if index < len(self.report_paths):
            try:
                report = json.loads(self.report_paths[index].read_text('utf-8'))
            except (OSError, ValueError):
                self.report_text.setPlainText('This report could not be read. The original file is in your data folder.')
                return
        else:
            report = demo_report()
        self.current_report = report
        e = html.escape
        items = ''.join(f'<li>{e(item)}</li>' for item in report['observations'])
        m = report['metrics']
        coverage = report.get('coverage')
        evidence = (f"Visual sample: {coverage['selected_images']} of {coverage['captured_frames']:,} screenshots. Brief activities may be missed."
                    if coverage else '')
        self.report_text.setHtml(f'''<style>body{{font-family:'Segoe UI';color:#ffffff}}h1{{font-size:24px;font-weight:600}}h3{{font-size:14px;color:#F25BD0}}p,li{{font-size:14px}}small{{color:#b7b7b7}}</style>
<h1>{e(report['headline'])}</h1><p>{e(report['summary'])}</p>
<p><b>{m['sampled_minutes']:g} min sampled</b> &nbsp; · &nbsp; {m['frames']:,} screenshots</p><ul>{items}</ul><h3>One small upgrade</h3><p>{e(report['improvement'])}</p><h3>Another way</h3><p>{e(report['alternative'])}</p><p><i>{e(report['roast'])}</i></p>''')
        self.report_text.setToolTip(evidence)
        self.coverage.setToolTip('Screenshots per hour; gaps are unobserved time.')
        self.coverage.hours = m['hours']
        self.coverage.update()
        self.export.setEnabled(index < len(self.report_paths))

    def open_report(self):
        index = self.report_picker.currentIndex()
        if index < len(self.report_paths):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.report_paths[index].with_suffix('.html'))))

    def save_settings(self):
        if self.engine.preview:
            self.saved.setText('Preview only · settings are not saved')
            return
        if self.engine.gate.active:
            self.saved.setText('Stop Side-eye before changing its connection.')
            return
        try:
            endpoint, model = self.endpoint.text().strip(), self.model.text().strip()
            if bool(endpoint) != bool(model):
                raise ValueError('Enter both an endpoint and a model, or leave both blank for local capture only.')
            if endpoint:
                validate_endpoint(endpoint)
            settings = dict(self.engine.settings)
            settings.update(endpoint=endpoint, model=model,
                            excluded_titles=[s.strip() for s in self.exclusions.text().split(',') if s.strip()],
                            max_gib=self.budget.value())
            settings['reduced_motion']=self.motion.isChecked()
            settings['transparency']=self.transparency.value()
            if self.clear_key.isChecked():
                settings['encrypted_key'] = ''
            elif self.key.text():
                settings['encrypted_key'] = protect(self.key.text())
            previous = self.engine.settings['encrypted_key']
            try:
                save(self.engine.store.root, settings)
            except Exception:
                if settings['encrypted_key'] != previous:
                    forget(settings['encrypted_key'])
                raise
            self.engine.settings = settings
            cleanup_failed = False
            if previous != settings['encrypted_key']:
                try:
                    forget(previous)
                except Exception:
                    cleanup_failed = True
            self.key.clear()
            self.key.setPlaceholderText('Saved securely' if settings['encrypted_key'] else 'Optional')
            self.clear_key.setChecked(False)
            self.saved.setText('Saved. Old key could not be removed from the OS keychain; remove it there manually.' if cleanup_failed else 'Saved.')
        except Exception as error:
            self.saved.setText(str(error) if isinstance(error, ValueError) else 'Could not save settings securely.')

    def sync_orb_host(self):
        in_panel = self.isVisible() and self.stack.currentIndex() == 0 and not self.isMinimized()
        self.hero.orb.setVisible(in_panel)

    def showEvent(self,event):
        self.sync_orb_host()

    def hideEvent(self,event):
        self.sync_orb_host()

    def open_panel(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def toggle_pet(self):
        self.pet.setVisible(not self.pet.isVisible())
        self.sync_orb_host()

    def closeEvent(self, event):
        if QSystemTrayIcon.isSystemTrayAvailable() and not self.engine.preview:
            event.ignore()
            self.hide()
        else:
            self.quit()

    def quit(self):
        self.engine.close()
        self.tray.hide()
        self.pet.hide()
        QApplication.quit()
