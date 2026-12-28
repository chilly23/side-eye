"""A local-only React Bits scene. No bridge to captures, credentials or the model."""
import json
from pathlib import Path
from PySide6.QtCore import QUrl, QUrlQuery, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings, QWebEngineUrlRequestInterceptor
from PySide6.QtWebEngineWidgets import QWebEngineView

ROOT = Path(__file__).parent / 'assets' / 'orb'

class LocalOnly(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        url = info.requestUrl()
        allowed = url.isLocalFile() and Path(url.toLocalFile()).resolve().is_relative_to(ROOT.resolve())
        info.block(not allowed)

class Page(QWebEnginePage):
    action = Signal(int)
    def acceptNavigationRequest(self,url,kind,main):
        tab=QUrlQuery(url).queryItemValue('tab')
        if url.isLocalFile() and Path(url.toLocalFile()).resolve()==(ROOT/'index.html').resolve() and tab in ('0','1','2'):
            self.action.emit(int(tab))
            return False
        return url.isLocalFile() and Path(url.toLocalFile()).resolve().is_relative_to(ROOT.resolve())

class Orb(QWebEngineView):
    action = Signal(int)
    def __init__(self, parent=None, navigation=False):
        super().__init__(parent)
        app=QApplication.instance()
        if not hasattr(app,'orb_profile'):
            app.orb_profile=QWebEngineProfile(app)
            app.orb_blocker=LocalOnly(app.orb_profile)
            app.orb_profile.setUrlRequestInterceptor(app.orb_blocker)
        self.profile = app.orb_profile
        page = Page(self.profile, self)
        page.action.connect(self.action)
        self.setPage(page)
        page.setBackgroundColor(QColor(Qt.transparent))
        settings = page.settings()
        for key in ('LocalContentCanAccessRemoteUrls','JavascriptCanOpenWindows','JavascriptCanAccessClipboard','FullScreenSupportEnabled'):
            settings.setAttribute(getattr(QWebEngineSettings.WebAttribute,key),False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls,True)
        self.setContextMenuPolicy(Qt.NoContextMenu)
        self.state = {'active':False,'reduced':False}
        self.loadFinished.connect(lambda ok:self.sync(force=True))
        url=QUrl.fromLocalFile(str(ROOT/'index.html'))
        if navigation:
            url.setFragment('nav')
        self.asset_url=url
        self.loaded=False

    def showEvent(self,event):
        super().showEvent(event)
        if not self.loaded:
            self.loaded=True
            self.setUrl(self.asset_url)

    def sync(self, force=False, **state):
        if not force and all(self.state.get(k)==v for k,v in state.items()):
            return
        self.state.update(state)
        if not self.loaded:
            return
        self.page().runJavaScript('window.setOrbState?.('+json.dumps(self.state)+')')

class OrbHost(QWidget):
    def __init__(self, reduced=False):
        super().__init__()
        self.reduced = reduced
        self.setMinimumHeight(220)
        self.box=QVBoxLayout(self)
        self.box.setContentsMargins(0,0,0,0)
        self.orb=Orb(self)
        self.box.addWidget(self.orb)
        self.orb.sync(reduced=reduced)

    def set_reduced(self,value):
        self.reduced=value
        self.orb.sync(reduced=value)
