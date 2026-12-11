"""Web engine page, view, download handling, and rich context menu for arkBrowse."""

from __future__ import annotations

import os
from PyQt6.QtCore import QPoint, QTimer, QUrl
from PyQt6.QtGui import QAction, QContextMenuEvent, QKeySequence
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
from PyQt6.QtWebEngineCore import (
    QWebEngineContextMenuRequest,
    QWebEngineDownloadRequest,
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMenu,
    QMessageBox,
)

from .config import (
    DEFAULT_ACCEPT_LANGUAGE,
    DEFAULT_USER_AGENT,
    THEME_PALETTES,
)
from .network import (
    AdBlockInterceptor,
    BrowserSessionPolicy,
)
from .settings import SettingsManager
from .startpage import build_navigation_url, parse_search_pseudo_url
from .styles import make_svg_icon


def _notify_downloads_changed() -> None:
    app = QApplication.instance()
    if app is None:
        return
    for win in getattr(app, "arkbrowse_windows", []):
        if hasattr(win, "refresh_downloads_panel"):
            win.refresh_downloads_panel()


def handle_download_requested(download: QWebEngineDownloadRequest) -> None:
    """Prompt the user with a native 'Save As' dialog and track download progress."""
    suggested = download.downloadFileName() or "download"
    default_dir = os.path.expanduser("~/Downloads")
    default_path = os.path.join(default_dir, suggested)

    if download.isSavePageDownload():
        filter_str = (
            "Webpage, Complete (*.html *.htm);;"
            "Webpage, Single File (*.mhtml);;"
            "Webpage, HTML Only (*.html *.htm);;"
            "All Files (*.*)"
        )
    else:
        ext = os.path.splitext(suggested)[1].lower()
        if ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"):
            filter_str = f"Image Files (*{ext});;All Files (*.*)"
        else:
            filter_str = "All Files (*.*)"

    active_win = QApplication.activeWindow()
    file_path, selected_filter = QFileDialog.getSaveFileName(
        active_win,
        "Save Page As" if download.isSavePageDownload() else "Save File As",
        default_path,
        filter_str,
    )

    if not file_path:
        download.cancel()
        return

    folder, filename = os.path.split(file_path)
    download.setDownloadDirectory(folder)
    download.setDownloadFileName(filename)

    if download.isSavePageDownload():
        if "Single File" in selected_filter:
            download.setSavePageFormat(QWebEngineDownloadRequest.SavePageFormat.MimeHtmlSaveFormat)
        elif "HTML Only" in selected_filter:
            download.setSavePageFormat(QWebEngineDownloadRequest.SavePageFormat.SingleHtmlSaveFormat)
        else:
            download.setSavePageFormat(QWebEngineDownloadRequest.SavePageFormat.CompleteHtmlSaveFormat)

    app = QApplication.instance()
    if app is not None:
        if not hasattr(app, "arkbrowse_downloads"):
            app.arkbrowse_downloads = []
        record = {
            "filename": filename,
            "path": file_path,
            "folder": folder,
            "received": 0,
            "total": download.totalBytes(),
            "state": "In Progress",
        }
        app.arkbrowse_downloads.insert(0, record)

        def _on_progress():
            record["received"] = download.receivedBytes()
            record["total"] = download.totalBytes()
            _notify_downloads_changed()

        def _on_state():
            st = download.state()
            name = getattr(st, "name", str(st))
            if "Completed" in name:
                record["state"] = "Completed"
            elif "Cancelled" in name:
                record["state"] = "Cancelled"
            elif "Interrupted" in name:
                record["state"] = "Interrupted"
            record["received"] = download.receivedBytes()
            record["total"] = download.totalBytes()
            _notify_downloads_changed()

        download.receivedBytesChanged.connect(_on_progress)
        download.stateChanged.connect(_on_state)
        _notify_downloads_changed()

    download.accept()


def apply_profile_settings(profile: QWebEngineProfile, settings_manager: SettingsManager) -> None:
    """Apply fast, privacy-first, LTR-safe WebEngine defaults to a profile."""
    try:
        profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
        )
        profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
    except AttributeError:
        pass

    # Force explicit English LTR Accept-Language & standard Chrome User-Agent
    # so YouTube, LinkedIn, Facebook, etc. render in proper Left-to-Right layout.
    accept_lang = settings_manager.get("accept_language") or DEFAULT_ACCEPT_LANGUAGE
    try:
        profile.setHttpAcceptLanguage(accept_lang)
        profile.setHttpUserAgent(DEFAULT_USER_AGENT)
    except AttributeError:
        pass

    web_settings = profile.settings()
    web_settings.setAttribute(
        QWebEngineSettings.WebAttribute.JavascriptEnabled,
        bool(settings_manager.get("javascript_enabled")),
    )
    web_settings.setAttribute(
        QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture,
        bool(settings_manager.get("autoplay_requires_user_gesture")),
    )
    web_settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, False)

    if not getattr(profile, "_download_connected", False):
        profile.downloadRequested.connect(handle_download_requested)
        profile._download_connected = True


def shared_browser_session(settings_manager: SettingsManager):
    """Return the one ephemeral profile/policy shared by normal windows."""
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("QApplication must exist before creating a browser window")

    policy = getattr(app, "arkbrowse_session_policy", None)
    if policy is None:
        policy = BrowserSessionPolicy()
        app.arkbrowse_session_policy = policy

    profile = getattr(app, "arkbrowse_profile", None)
    if profile is None:
        profile = QWebEngineProfile(app)
        interceptor = AdBlockInterceptor(settings_manager, policy, profile)
        profile.setUrlRequestInterceptor(interceptor)
        app.arkbrowse_profile = profile
        app.arkbrowse_interceptor = interceptor
    apply_profile_settings(profile, settings_manager)
    return profile, policy


class ArkWebEnginePage(QWebEnginePage):
    """Custom page for navigation interception, certificate errors, and search handling."""

    def __init__(self, window, profile: QWebEngineProfile, parent=None):
        super().__init__(profile, parent)
        self._window = window

    def acceptNavigationRequest(self, url: QUrl, _nav_type, is_main_frame: bool) -> bool:  # noqa: N802
        engine = self._window.settings_manager.get("default_search_engine")
        target = parse_search_pseudo_url(url, engine)
        if is_main_frame and target is not None:
            QTimer.singleShot(0, lambda p=self, t=target: p.setUrl(t))
            return False
        if is_main_frame and url.scheme().lower() == "http":
            target = self._window.prepare_http_navigation(url)
            if target is None:
                return False
            if target.toString() != url.toString():
                QTimer.singleShot(0, lambda p=self, t=target: p.setUrl(t))
                return False
        return True

    def certificateError(self, error) -> bool:  # noqa: N802
        if not error.isOverridable():
            return False
        description = error.description() or "The site's certificate is invalid."
        box = QMessageBox(self._window)
        box.setIcon(QMessageBox.Icon.Critical)
        box.setWindowTitle("Certificate warning")
        box.setText("arkBrowse could not verify this website's certificate.")
        box.setInformativeText(
            f"{description}\n\nOnly continue if you trust this site."
        )
        proceed = box.addButton("Proceed anyway", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Go back", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(box.buttons()[-1])
        box.exec()
        if box.clickedButton() is proceed:
            error.acceptCertificate()
            return True
        error.rejectCertificate()
        return False


class BrowserView(QWebEngineView):
    """QWebEngineView with rich context menu, DevTools inspection, and tab creation."""

    def __init__(self, window, profile: QWebEngineProfile, parent=None):
        super().__init__(parent)
        self._window = window
        self.setPage(ArkWebEnginePage(window, profile, self))

    def createWindow(self, _type):  # noqa: N802
        return self._window.add_tab(focus=True)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802
        """Display a context-aware, sleek menu tailored for everyday and technical users."""
        menu = QMenu(self)

        theme_name = self._window.settings_manager.get("theme_name")
        palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["Obsidian Dark"])
        color = palette["text"]

        req = self.lastContextMenuRequest() if hasattr(self, "lastContextMenuRequest") else None
        is_image = False
        is_link = False
        is_editable = False
        selected_text = ""
        link_url = QUrl()
        media_url = QUrl()

        if req is not None:
            try:
                is_image = req.mediaType() == QWebEngineContextMenuRequest.MediaType.MediaTypeImage
                media_url = req.mediaUrl()
            except Exception:
                is_image = False
            try:
                link_url = req.linkUrl()
                is_link = bool(link_url and link_url.isValid() and link_url.toString())
            except Exception:
                is_link = False
            try:
                is_editable = bool(req.isContentEditable())
            except Exception:
                is_editable = False
            try:
                selected_text = (req.selectedText() or "").strip()
            except Exception:
                selected_text = ""

        # --- Editable text box actions ---
        if is_editable:
            cut_act = QAction(make_svg_icon("cut", color, 16), "Cut", menu)
            cut_act.setShortcut(QKeySequence("Ctrl+X"))
            cut_act.triggered.connect(lambda: self.page().triggerAction(QWebEnginePage.WebAction.Cut))
            menu.addAction(cut_act)

            copy_act = QAction(make_svg_icon("copy", color, 16), "Copy", menu)
            copy_act.setShortcut(QKeySequence("Ctrl+C"))
            copy_act.triggered.connect(lambda: self.page().triggerAction(QWebEnginePage.WebAction.Copy))
            menu.addAction(copy_act)

            paste_act = QAction(make_svg_icon("paste", color, 16), "Paste", menu)
            paste_act.setShortcut(QKeySequence("Ctrl+V"))
            paste_act.triggered.connect(lambda: self.page().triggerAction(QWebEnginePage.WebAction.Paste))
            menu.addAction(paste_act)

            sel_all_act = QAction("Select all", menu)
            sel_all_act.setShortcut(QKeySequence("Ctrl+A"))
            sel_all_act.triggered.connect(lambda: self.page().triggerAction(QWebEnginePage.WebAction.SelectAll))
            menu.addAction(sel_all_act)
            menu.addSeparator()

        # --- Selected text actions ---
        elif selected_text:
            copy_act = QAction(make_svg_icon("copy", color, 16), "Copy", menu)
            copy_act.setShortcut(QKeySequence("Ctrl+C"))
            copy_act.triggered.connect(lambda: self.page().triggerAction(QWebEnginePage.WebAction.Copy))
            menu.addAction(copy_act)

            engine = self._window.settings_manager.get("default_search_engine")
            preview = selected_text[:22] + ("..." if len(selected_text) > 22 else "")
            search_act = QAction(
                make_svg_icon("search", color, 16),
                f'Search {engine} for "{preview}"',
                menu,
            )
            search_act.triggered.connect(
                lambda _checked=False, q=selected_text, eng=engine: self._window.add_tab(
                    url=build_navigation_url(q, eng), focus=True
                )
            )
            menu.addAction(search_act)
            menu.addSeparator()

        # --- Image actions ---
        if is_image:
            if media_url.isValid() and media_url.toString():
                open_img_act = QAction(make_svg_icon("image", color, 16), "Open image in new tab", menu)
                open_img_act.triggered.connect(
                    lambda _checked=False, u=QUrl(media_url): self._window.add_tab(url=u, focus=True)
                )
                menu.addAction(open_img_act)

            save_img_action = QAction(make_svg_icon("save", color, 16), "Save image as...", menu)
            save_img_action.triggered.connect(
                lambda: self.page().triggerAction(QWebEnginePage.WebAction.DownloadImageToDisk)
            )
            menu.addAction(save_img_action)

            copy_img_action = QAction(make_svg_icon("copy", color, 16), "Copy image", menu)
            copy_img_action.triggered.connect(
                lambda: self.page().triggerAction(QWebEnginePage.WebAction.CopyImageToClipboard)
            )
            menu.addAction(copy_img_action)

            copy_img_url_action = QAction(make_svg_icon("link", color, 16), "Copy image address", menu)
            copy_img_url_action.triggered.connect(
                lambda: self.page().triggerAction(QWebEnginePage.WebAction.CopyImageUrlToClipboard)
            )
            menu.addAction(copy_img_url_action)
            menu.addSeparator()

        # --- Hyperlink actions ---
        if is_link:
            open_link_tab_action = QAction(make_svg_icon("window", color, 16), "Open link in new tab", menu)
            open_link_tab_action.triggered.connect(
                lambda: self.page().triggerAction(QWebEnginePage.WebAction.OpenLinkInNewTab)
            )
            menu.addAction(open_link_tab_action)

            open_link_incognito = QAction(
                make_svg_icon("incognito", color, 16), "Open link in Incognito window", menu
            )
            open_link_incognito.triggered.connect(
                lambda _checked=False, u=QUrl(link_url): self._window._open_incognito_window(url=u)
            )
            menu.addAction(open_link_incognito)

            copy_link_action = QAction(make_svg_icon("link", color, 16), "Copy link address", menu)
            copy_link_action.triggered.connect(
                lambda: self.page().triggerAction(QWebEnginePage.WebAction.CopyLinkToClipboard)
            )
            menu.addAction(copy_link_action)

            save_link_action = QAction(make_svg_icon("download", color, 16), "Save link as...", menu)
            save_link_action.triggered.connect(
                lambda: self.page().triggerAction(QWebEnginePage.WebAction.DownloadLinkToDisk)
            )
            menu.addAction(save_link_action)
            menu.addSeparator()

        # --- Standard Navigation Actions ---
        back_action = QAction(make_svg_icon("back", color, 16), "Back", menu)
        back_action.setShortcut(QKeySequence("Alt+Left"))
        back_action.setEnabled(self.history().canGoBack())
        back_action.triggered.connect(self.back)
        menu.addAction(back_action)

        forward_action = QAction(make_svg_icon("forward", color, 16), "Forward", menu)
        forward_action.setShortcut(QKeySequence("Alt+Right"))
        forward_action.setEnabled(self.history().canGoForward())
        forward_action.triggered.connect(self.forward)
        menu.addAction(forward_action)

        reload_action = QAction(make_svg_icon("reload", color, 16), "Reload", menu)
        reload_action.setShortcut(QKeySequence("Ctrl+R"))
        reload_action.triggered.connect(self.reload)
        menu.addAction(reload_action)

        menu.addSeparator()

        save_action = QAction(make_svg_icon("save", color, 16), "Save page as...", menu)
        save_action.setShortcut(QKeySequence("Ctrl+S"))
        save_action.triggered.connect(
            lambda: self.page().triggerAction(QWebEnginePage.WebAction.SavePage)
        )
        menu.addAction(save_action)

        print_action = QAction(make_svg_icon("print", color, 16), "Print...", menu)
        print_action.setShortcut(QKeySequence("Ctrl+P"))
        print_action.triggered.connect(self._print_page)
        menu.addAction(print_action)

        # --- Technical / Developer Actions ---
        menu.addSeparator()

        if self.url().scheme() != "arkbrowse":
            source_action = QAction(make_svg_icon("code", color, 16), "View page source", menu)
            source_action.setShortcut(QKeySequence("Ctrl+U"))
            source_action.triggered.connect(self._view_source)
            menu.addAction(source_action)

        inspect_action = QAction(make_svg_icon("inspect", color, 16), "Inspect element", menu)
        inspect_action.setShortcut(QKeySequence("F12"))
        inspect_action.triggered.connect(lambda: self._inspect_element(event.pos()))
        menu.addAction(inspect_action)

        menu.exec(event.globalPos())

    def _view_source(self) -> None:
        current = self.url().toString()
        if current and not current.startswith("arkbrowse://"):
            self._window.add_tab(url=QUrl("view-source:" + current), focus=True)

    def _inspect_element(self, pos: QPoint | None = None) -> None:
        self._window.open_devtools(self)
        if pos is not None:
            self.page().triggerAction(QWebEnginePage.WebAction.InspectElement)

    def _print_page(self) -> None:
        """Trigger native print dialog and print the current webpage."""
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dialog = QPrintDialog(printer, self)
        if dialog.exec() == QPrintDialog.DialogCode.Accepted:
            self.page().print(printer, lambda _success: None)
