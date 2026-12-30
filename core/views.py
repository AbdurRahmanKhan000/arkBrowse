"""Web engine page, view, download handling, and rich context menu for arkBrowse."""

from __future__ import annotations

import datetime
import json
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
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
)

from .config import (
    DEFAULT_ACCEPT_LANGUAGE,
    THEME_PALETTES,
    build_user_agent,
    profile_storage_path,
)
from .network import (
    AdBlockInterceptor,
    BrowserSessionPolicy,
)
from .settings import SettingsManager
from .startpage import build_navigation_url, parse_search_pseudo_url
from .styles import make_svg_icon


def downloads_list(incognito: bool) -> list:
    """Session download records, strictly separated by profile type.

    Incognito downloads must never appear in a normal window (and vice
    versa), so the two lists live under different app attributes.
    """
    app = QApplication.instance()
    if app is None:
        return []
    attr = "arkbrowse_downloads_incognito" if incognito else "arkbrowse_downloads"
    if not hasattr(app, attr):
        setattr(app, attr, [])
    return getattr(app, attr)


def _notify_downloads_changed(incognito: bool = False) -> None:
    app = QApplication.instance()
    if app is None:
        return
    for win in getattr(app, "arkbrowse_windows", []):
        if getattr(win, "incognito", False) is incognito and hasattr(
            win, "refresh_downloads_panel"
        ):
            win.refresh_downloads_panel()


def handle_download_requested(download: QWebEngineDownloadRequest, incognito: bool = False) -> None:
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
        record = {
            "filename": filename,
            "path": file_path,
            "folder": folder,
            "received": 0,
            "total": download.totalBytes(),
            "state": "In Progress",
        }
        downloads_list(incognito).insert(0, record)

        def _on_progress():
            record["received"] = download.receivedBytes()
            record["total"] = download.totalBytes()
            _notify_downloads_changed(incognito)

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
            _notify_downloads_changed(incognito)

        download.receivedBytesChanged.connect(_on_progress)
        download.stateChanged.connect(_on_state)
        _notify_downloads_changed(incognito)

    download.accept()


def apply_profile_settings(profile: QWebEngineProfile, settings_manager: SettingsManager, incognito: bool = False) -> None:
    """Apply fast, privacy-first, LTR-safe WebEngine defaults to a profile."""
    # Phase 3 Remember-me: opt-in persistent cookies + disk cache in
    # normal windows only. Default OFF = memory-only privacy promise.
    # Incognito is ALWAYS memory-only, whatever the setting says.
    desired_remember = bool(settings_manager.get("remember_me_enabled")) and not incognito
    # Storage/cache mode is fixed when the profile is first used.
    # Switching an in-use ephemeral profile to persistent storage
    # (or back) from Settings is a native-crash suspect (owner
    # diagnostics exit, 2026-12-30, with Remember me just checked):
    # keep the applied mode until restart, whatever the saved
    # setting now says. Settings UI reports the pending state.
    applied_remember = getattr(profile, "_ark_applied_remember", None)
    if applied_remember is None:
        applied_remember = desired_remember
        profile._ark_applied_remember = applied_remember
    remember = bool(applied_remember) and not incognito
    try:
        if remember:
            storage = profile_storage_path()
            os.makedirs(storage, exist_ok=True)
            profile.setPersistentStoragePath(storage)
            profile.setCachePath(os.path.join(storage, "cache"))
            profile.setPersistentCookiesPolicy(
                QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
            )
            profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.DiskHttpCache)
        else:
            profile.setPersistentCookiesPolicy(
                QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
            )
            profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
        profile.setHttpCacheMaximumSize(256 * 1024 * 1024)
    except (AttributeError, OSError):
        pass

    # Accept-Language + UA aligned to the real Chromium major/OS
    # (Phase 3 captcha/video consistency; see config.build_user_agent).
    accept_lang = settings_manager.get("accept_language") or DEFAULT_ACCEPT_LANGUAGE
    try:
        from PyQt6.QtWebEngineCore import qWebEngineChromiumVersion

        chromium_version = qWebEngineChromiumVersion()
    except Exception:
        chromium_version = ""
    try:
        profile.setHttpAcceptLanguage(accept_lang)
        profile.setHttpUserAgent(build_user_agent(chromium_version))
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
    # Phase 3: plugins ON. In Chromium this gates internal media
    # plugins (Widevine CDM, PDF) — disabling it can break DRM/video
    # playback. There is no NPAPI/Flash surface left to protect.
    web_settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)
    web_settings.setAttribute(
        QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True
    )
    web_settings.setAttribute(
        QWebEngineSettings.WebAttribute.ScreenCaptureEnabled, True
    )
    # Speed, privacy-safe: GPU canvas/WebGL in memory;
    # DNS prefetch stays OFF (it would resolve link hosts before the
    # user chooses to visit them).
    for attr, value in (
        ("Accelerated2dCanvasEnabled", True),
        ("WebGLEnabled", True),
        ("ScrollAnimatorEnabled", True),
        ("DnsPrefetchEnabled", False),
        ("HyperlinkAuditingEnabled", False),
        ("LocalStorageEnabled", True),
        ("PdfViewerEnabled", True),
        ("AllowRunningInsecureContent", False),
    ):
        web_attr = getattr(QWebEngineSettings.WebAttribute, attr, None)
        if web_attr is not None:
            web_settings.setAttribute(web_attr, value)

    if not getattr(profile, "_download_connected", False):
        profile.downloadRequested.connect(
            lambda download, inc=incognito: handle_download_requested(download, inc)
        )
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
        # A named profile is required for persistent cookies/storage
        # (Remember-me). Ephemeral otherwise. Toggling Remember-me
        # therefore applies fully after an arkBrowse restart.
        if settings_manager.get("remember_me_enabled"):
            profile = QWebEngineProfile("arkBrowse", app)
        else:
            # Remember-me OFF means erase: a leftover persistent
            # profile would resurrect old cookies when re-enabled.
            # Delete it before any profile touches the directory.
            import shutil

            storage = profile_storage_path()
            if os.path.isdir(storage):
                shutil.rmtree(storage, ignore_errors=True)
            profile = QWebEngineProfile(app)
        interceptor = AdBlockInterceptor(settings_manager, policy, profile)
        profile.setUrlRequestInterceptor(interceptor)
        app.arkbrowse_profile = profile
        app.arkbrowse_interceptor = interceptor
    apply_profile_settings(profile, settings_manager)
    return profile, policy


_FEATURE_LABELS = {
    "Notifications": "send notifications",
    "Geolocation": "know your location",
    "MediaAudioCapture": "use your microphone",
    "MediaVideoCapture": "use your camera",
    "MediaAudioVideoCapture": "use your camera and microphone",
    "MouseLock": "lock your mouse pointer",
    "DesktopVideoCapture": "capture your screen",
    "DesktopAudioVideoCapture": "capture your screen and audio",
    "ClipboardReadWrite": "read and write your clipboard",
    "LocalFontsAccess": "access your local fonts",
}


class ArkWebEnginePage(QWebEnginePage):
    """Custom page: navigation gating, permissions, auth, fullscreen, certs.

    Permission model (Phase 1): default-deny. Every feature request from
    an http/https origin prompts the user (Allow once / Block); the
    decision is remembered per-origin in the session policy (memory
    only). Normal windows share one policy, incognito windows have their
    own, so decisions never cross the incognito boundary. Non-web
    origins are denied without a prompt. Nothing is granted silently.
    """

    def __init__(self, window, profile: QWebEngineProfile, parent=None):
        super().__init__(profile, parent)
        self._window = window
        try:
            self.renderProcessTerminated.connect(self._on_render_terminated)
        except Exception:
            pass
        self.featurePermissionRequested.connect(self._on_feature_permission)
        self.fullScreenRequested.connect(self._on_fullscreen_requested)
        self.authenticationRequired.connect(self._on_authentication_required)
        self.proxyAuthenticationRequired.connect(
            lambda _url, authenticator, _proxy: self._prompt_credentials(
                "Proxy sign-in", authenticator
            )
        )

    # -- diagnostics logging (opt-in, sanitised) -------------------------
    def _diag_log(self, event, **fields):
        logger = getattr(self._window, "diagnostic_logger", None)
        if logger is not None:
            logger.log(event, **fields)

    def javaScriptConsoleMessage(self, level, message, line_number, source_id):  # noqa: N802
        # Only warnings/errors: enough to evidence media/player
        # failures without logging ordinary page chatter.
        level_name = getattr(level, "name", str(level))
        if "Error" in level_name or "Warning" in level_name:
            self._diag_log(
                "console", level=level_name, message=message,
                line=line_number, source=source_id,
            )

    def _on_render_terminated(self, status, exit_code):
        self._diag_log(
            "renderer_terminated",
            status=getattr(status, "name", str(status)),
            exit_code=exit_code, url=self.url().toString(),
        )

    # -- permissions -------------------------------------------------------
    def _on_feature_permission(self, origin: QUrl, feature) -> None:
        feature_name = getattr(feature, "name", str(feature))
        policy = self._window.session_policy
        if origin.scheme().lower() not in ("http", "https") or not origin.host():
            self.setFeaturePermission(
                origin, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser
            )
            return
        remembered = policy.permission_decision(origin, feature_name)
        if remembered is not None:
            self.setFeaturePermission(
                origin,
                feature,
                QWebEnginePage.PermissionPolicy.PermissionGrantedByUser
                if remembered
                else QWebEnginePage.PermissionPolicy.PermissionDeniedByUser,
            )
            return
        label = _FEATURE_LABELS.get(feature_name, feature_name)
        box = QMessageBox(self._window)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Permission request")
        box.setText(f"{origin.scheme()}://{origin.host()}"
                    + (f":{origin.port()}" if origin.port() not in (-1, 80, 443) else "")
                    + f" wants to {label}.")
        box.setInformativeText(
            "arkBrowse blocks this unless you allow it. Your choice is "
            "remembered for this site only until arkBrowse closes"
            + (" (incognito choices are never shared)." if self._window.incognito else ".")
        )
        allow = box.addButton("Allow for this session", QMessageBox.ButtonRole.AcceptRole)
        block = box.addButton("Block", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(block)
        box.exec()
        granted = box.clickedButton() is allow
        policy.remember_permission(origin, feature_name, granted)
        self.setFeaturePermission(
            origin,
            feature,
            QWebEnginePage.PermissionPolicy.PermissionGrantedByUser
            if granted
            else QWebEnginePage.PermissionPolicy.PermissionDeniedByUser,
        )

    def _on_fullscreen_requested(self, request) -> None:
        # Fullscreen is a user-gesture UI state, not a data permission;
        # accept and mirror it on the window so Esc/exit works.
        request.accept()
        if request.toggleOn():
            self._window.showFullScreen()
        else:
            self._window.showNormal()

    def _prompt_credentials(self, title: str, authenticator) -> None:
        dialog = QDialog(self._window)
        dialog.setWindowTitle(title)
        layout = QFormLayout(dialog)
        layout.addRow(QLabel("The site is asking you to sign in."))
        user_edit = QLineEdit()
        pass_edit = QLineEdit()
        pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow("Username:", user_edit)
        layout.addRow("Password:", pass_edit)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            authenticator.setUser(user_edit.text())
            authenticator.setPassword(pass_edit.text())
        else:
            authenticator.setUser("")
            authenticator.setPassword("")

    def _on_authentication_required(self, url: QUrl, authenticator) -> None:
        self._prompt_credentials(f"Sign in to {url.host()}", authenticator)

    # -- navigation ---------------------------------------------------------
    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:  # noqa: N802
        if not is_main_frame:
            return True
        scheme = url.scheme().lower()
        engine = self._window.settings_manager.get("default_search_engine")

        if scheme == "arkbrowse":
            if url.host() == "newtab":
                return True  # the start page itself (setHtml base URL)
            if url.host() == "diagnostics" and getattr(
                self.parent(), "_ark_diagnostics", False
            ):
                return True  # the diagnostics page itself (setHtml)
            if url.host() == "diagnostics":
                # Built-in diagnostics; only reachable by typing it or
                # via Settings/command palette, never by a web page
                # (typed navigation or already on an internal page).
                view = self.parent()
                internal = bool(getattr(view, "_ark_start_page", False)) or (
                    self.url().scheme().lower() == "arkbrowse"
                )
                typed_nav = (
                    nav_type == QWebEnginePage.NavigationType.NavigationTypeTyped
                )
                if internal or typed_nav:
                    QTimer.singleShot(
                        0, lambda w=self._window: w.open_diagnostics()
                    )
                return False
            # Search bridge: only the arkBrowse start page itself may use
            # it. A web page navigating to arkbrowse://search is blocked.
            # (setHtml pages report an empty url(), so the view carries an
            # explicit start-page flag set by BrowserWindow._show_start_page.)
            view = self.parent()
            on_start_page = bool(getattr(view, "_ark_start_page", False)) or (
                self.url().scheme().lower() == "arkbrowse"
            )
            if not on_start_page:
                return False
            target = parse_search_pseudo_url(url, engine)
            if target is not None:
                QTimer.singleShot(0, lambda p=self, t=target: p.setUrl(t))
            return False

        if scheme == "view-source":
            inner = QUrl(url.toString()[len("view-source:"):])
            if inner.scheme().lower() not in ("http", "https"):
                return False
            if inner.scheme().lower() == "http":
                target = self._window.prepare_http_navigation(inner)
                if target is None:
                    return False
                if target.toString() != inner.toString():
                    QTimer.singleShot(
                        0,
                        lambda p=self, t=target: p.setUrl(QUrl("view-source:" + t.toString())),
                    )
                    return False
            return True

        typed = nav_type == QWebEnginePage.NavigationType.NavigationTypeTyped
        if scheme == "data" and typed and (
            getattr(self.parent(), "_ark_start_page", False)
            or getattr(self.parent(), "_ark_diagnostics", False)
        ):
            return True  # internal setHtml() start-page load
        if scheme in ("javascript", "data", "blob", "about", "chrome", "devtools"):
            # Never let a page (or a pasted link) run these top-level.
            return False
        if scheme == "file" and not typed:
            return False
        if scheme not in ("http", "https", "ftp", "file"):
            return False

        if scheme == "http":
            form_submitted = (
                nav_type == QWebEnginePage.NavigationType.NavigationTypeFormSubmitted
            )
            target = self._window.prepare_http_navigation(
                url, form_submitted=form_submitted
            )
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
        try:
            cert_host = error.url().host()
        except Exception:
            cert_host = ""
        box.setText(
            "arkBrowse could not verify the certificate for "
            + (cert_host or "this website") + "."
        )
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
        self._ark_start_page = False
        self.setPage(ArkWebEnginePage(window, profile, self))

    def createWindow(self, window_type):  # noqa: N802
        # window.open / OAuth popups expect about:blank they can
        # script; loading the start page broke opener assumptions.
        # Plain new-tab requests keep the start page.
        name = getattr(window_type, "name", str(window_type))
        if "Dialog" in name or "Window" in name:
            view = self._window.add_tab(url=QUrl("about:blank"), focus=True)
            view._ark_start_page = False
            return view
        return self._window.add_tab(focus=True)

    def focusInEvent(self, event) -> None:  # noqa: N802
        super().focusInEvent(event)
        if hasattr(self._window, "_note_view_focused"):
            self._window._note_view_focused(self)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        super().mousePressEvent(event)
        if hasattr(self._window, "_note_view_focused"):
            self._window._note_view_focused(self)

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

        # --- Student / Research & Developer Actions ---
        menu.addSeparator()

        if self.url().scheme() != "arkbrowse":
            reader_act = QAction(make_svg_icon("reader", color, 16), "Reader / Focus mode", menu)
            reader_act.setShortcut(QKeySequence("Alt+R"))
            reader_act.triggered.connect(self.toggle_reader_mode)
            menu.addAction(reader_act)

        shot_act = QAction(make_svg_icon("camera", color, 16), "Capture screenshot...", menu)
        shot_act.setShortcut(QKeySequence("Ctrl+Shift+S"))
        shot_act.triggered.connect(self.capture_screenshot)
        menu.addAction(shot_act)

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

    def toggle_reader_mode(self) -> None:
        """Toggle a clean, theme-matched Reader / Focus Mode overlay on the current page."""
        if self.url().scheme() == "arkbrowse":
            return
        theme_name = self._window.settings_manager.get("theme_name")
        palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["Obsidian Dark"])
        bg = json.dumps(palette["bg"])
        panel = json.dumps(palette["panel"])
        text = json.dumps(palette["text"])
        dim = json.dumps(palette["text_dim"])
        accent = json.dumps(palette["accent"])
        border = json.dumps(palette["border"])

        js = f"""(function() {{
          var existing = document.getElementById('__ark_reader_overlay');
          if (existing) {{ existing.remove(); document.body.style.overflow = ''; return; }}
          var src = document.querySelector('article') || document.querySelector('main') || document.querySelector('[role="main"]') || document.body;
          var title = document.querySelector('h1') ? document.querySelector('h1').innerText : document.title;
          var blocks = src.querySelectorAll('h1,h2,h3,h4,p,pre,code,blockquote,ul,ol,li');
          var html = '';
          if (blocks.length > 0) {{
            var seen = new Set();
            blocks.forEach(function(el) {{
              if (el.closest('nav,header,footer,aside,.sidebar,.ad,[role="navigation"]')) return;
              if (el.tagName === 'LI' && el.parentElement && seen.has(el.parentElement)) return;
              var t = el.innerText ? el.innerText.trim() : '';
              if (t.length < 2) return;
              seen.add(el);
              if (el.tagName === 'PRE') html += '<pre>' + el.innerText.replace(/</g,'&lt;') + '</pre>';
              else if (/^H[1-4]$/.test(el.tagName)) html += '<' + el.tagName.toLowerCase() + '>' + t.replace(/</g,'&lt;') + '</' + el.tagName.toLowerCase() + '>';
              else if (el.tagName === 'BLOCKQUOTE') html += '<blockquote>' + t.replace(/</g,'&lt;') + '</blockquote>';
              else if (el.tagName === 'UL' || el.tagName === 'OL') {{ var items=''; el.querySelectorAll(':scope > li').forEach(function(li){{ items += '<li>' + (li.innerText||'').trim().replace(/</g,'&lt;') + '</li>'; }}); html += '<' + el.tagName.toLowerCase() + '>' + items + '</' + el.tagName.toLowerCase() + '>'; }}
              else if (el.tagName === 'P') html += '<p>' + t.replace(/</g,'&lt;') + '</p>';
            }});
          }}
          if (!html) html = '<p>' + (src.innerText || '').replace(/</g,'&lt;').replace(/\\n+/g,'</p><p>') + '</p>';
          var ov = document.createElement('div');
          ov.id = '__ark_reader_overlay';
          ov.style.cssText = 'position:fixed;inset:0;z-index:2147483647;overflow-y:auto;background:' + {bg} + ';color:' + {text} + ';font-family:Georgia,"Segoe UI",serif;line-height:1.75;padding:32px 20px 80px 20px;';
          ov.innerHTML = '<div id="__ark_reader_bar" style="max-width:740px;margin:0 auto 28px auto;display:flex;align-items:center;justify-content:space-between;padding:10px 14px;background:' + {panel} + ';border:1px solid ' + {border} + ';border-radius:10px;font-family:Segoe UI,sans-serif;font-size:13px;">'
            + '<span style="color:' + {accent} + ';font-weight:700;">arkBrowse Reader Mode</span>'
            + '<div style="display:flex;gap:8px;align-items:center;">'
            + '<button id="__ark_r_dec" style="padding:4px 10px;border-radius:6px;border:1px solid ' + {border} + ';background:transparent;color:' + {text} + ';cursor:pointer;">A-</button>'
            + '<button id="__ark_r_inc" style="padding:4px 10px;border-radius:6px;border:1px solid ' + {border} + ';background:transparent;color:' + {text} + ';cursor:pointer;">A+</button>'
            + '<button id="__ark_r_exit" style="padding:4px 12px;border-radius:6px;border:none;background:' + {accent} + ';color:' + {bg} + ';font-weight:600;cursor:pointer;">Exit</button>'
            + '</div></div>'
            + '<article id="__ark_r_body" style="max-width:740px;margin:0 auto;font-size:18px;">'
            + '<h1 style="font-size:1.9em;line-height:1.25;margin-bottom:18px;">' + title.replace(/</g,'&lt;') + '</h1>'
            + '<div style="color:' + {dim} + ';font-size:13px;margin-bottom:26px;font-family:Segoe UI,sans-serif;">' + location.href + '</div>'
            + html + '</article>';
          document.body.appendChild(ov);
          document.body.style.overflow = 'hidden';
          var sz = 18;
          var bodyEl = document.getElementById('__ark_r_body');
          document.getElementById('__ark_r_inc').onclick = function() {{ sz = Math.min(28, sz + 2); bodyEl.style.fontSize = sz + 'px'; }};
          document.getElementById('__ark_r_dec').onclick = function() {{ sz = Math.max(13, sz - 2); bodyEl.style.fontSize = sz + 'px'; }};
          document.getElementById('__ark_r_exit').onclick = function() {{ ov.remove(); document.body.style.overflow = ''; }};
        }})();"""
        self.page().runJavaScript(js)
        if hasattr(self._window, "show_toast"):
            self._window.show_toast("Toggled Reader Mode (Alt+R)")

    def capture_screenshot(self) -> None:
        """Capture the current viewport as a crisp PNG file."""
        pixmap = self.grab()
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        default_dir = os.path.expanduser("~/Pictures")
        if not os.path.exists(default_dir):
            default_dir = os.path.expanduser("~/Downloads")
        default_path = os.path.join(default_dir, f"arkBrowse_{stamp}.png")
        file_path, _ = QFileDialog.getSaveFileName(
            self._window,
            "Save Screenshot",
            default_path,
            "PNG Image (*.png);;All Files (*.*)",
        )
        if file_path:
            saved = pixmap.save(file_path, "PNG")
            if hasattr(self._window, "show_toast"):
                self._window.show_toast(
                    f"Screenshot saved: {os.path.basename(file_path)}"
                    if saved else "Screenshot could not be saved"
                )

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
