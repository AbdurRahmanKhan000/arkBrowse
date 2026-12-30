"""BrowserWindow, FindBar, SidePanel, and CommandPalette for arkBrowse."""

from __future__ import annotations

import os
from PyQt6.QtCore import (
    QCoreApplication,
    QStringListModel,
    QEasingCurve,
    QEvent,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
    QUrl,
)
from PyQt6.QtGui import QAction, QDesktopServices, QIcon, QKeySequence
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QCompleter,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTabBar,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .config import (
    APP_NAME,
    BRAND_RED,
    NEW_TAB_URL,
    THEME_PALETTES,
    resource_path,
)
from .blocking import (
    CATEGORY_LABELS,
    BlockStatsStore,
    is_h264_heavy_site,
    is_video_site,
    site_key,
    video_compat_paused,
)
from .diagnostic_log import DiagnosticLogger
from .diagnostics import build_diagnostics_html, collect_diagnostics
from .dialogs import SettingsDialog
from .network import (
    AdBlockInterceptor,
    BrowserSessionPolicy,
)
from .settings import SettingsManager
from .startpage import (
    build_navigation_url,
    build_start_page_html,
)
from .styles import (
    apply_windows_titlebar_theme,
    build_stylesheet,
    make_svg_icon,
)
from .urltools import is_local_or_lan_host, validate_stored_url
from .views import (
    BrowserView,
    apply_profile_settings,
    downloads_list,
    shared_browser_session,
)


class ArkTabBar(QTabBar):
    """Equal-width pill tabs, Chrome-style.

    Every tab gets the same width: capped at 216 px when few are open,
    shrinking evenly as tabs are added, never below 72 px (favicon,
    elided title and the close X always fit). Past that, Qt's scroll
    buttons handle overflow.
    """

    MIN_TAB_WIDTH = 72
    MAX_TAB_WIDTH = 216

    def tabSizeHint(self, index):  # noqa: N802 (Qt API)
        hint = super().tabSizeHint(index)
        count = max(1, self.count())
        available = self.width() if self.width() > 0 else count * self.MAX_TAB_WIDTH
        width = available // count
        width = max(self.MIN_TAB_WIDTH, min(self.MAX_TAB_WIDTH, width))
        hint.setWidth(width)
        return hint


class CommandPalette(QDialog):
    """Keyboard-first floating Command Palette (Ctrl+K) for fast navigation and actions."""

    def __init__(self, commands: list[tuple[str, str, callable]], parent=None):
        super().__init__(parent)
        self.setObjectName("CommandPalette")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Popup)
        self.setMinimumWidth(520)
        self.setMaximumHeight(420)
        self._all_commands = commands

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self.input = QLineEdit()
        self.input.setObjectName("CommandInput")
        self.input.setPlaceholderText("Type a command, theme, bookmark, or tab...")
        self.input.textChanged.connect(self._filter)
        self.input.returnPressed.connect(self._execute_selected)
        layout.addWidget(self.input)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("CommandList")
        self.list_widget.itemActivated.connect(self._execute_item)
        layout.addWidget(self.list_widget)

        self._filter("")
        self.input.setFocus()

    def _filter(self, text: str) -> None:
        query = text.strip().lower()
        self.list_widget.clear()
        for label, shortcut, handler in self._all_commands:
            if not query or query in label.lower():
                display = f"{label}    [{shortcut}]" if shortcut else label
                item = QListWidgetItem(display)
                item.setData(Qt.ItemDataRole.UserRole, handler)
                self.list_widget.addItem(item)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _execute_selected(self) -> None:
        item = self.list_widget.currentItem()
        if item is not None:
            self._execute_item(item)

    def _execute_item(self, item: QListWidgetItem) -> None:
        handler = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        if callable(handler):
            QTimer.singleShot(0, handler)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Down:
            row = min(self.list_widget.currentRow() + 1, self.list_widget.count() - 1)
            self.list_widget.setCurrentRow(row)
            return
        if event.key() == Qt.Key.Key_Up:
            row = max(self.list_widget.currentRow() - 1, 0)
            self.list_widget.setCurrentRow(row)
            return
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)


class BrowserWindow(QMainWindow):
    def __init__(
        self,
        settings_manager: SettingsManager,
        incognito: bool = False,
        profile: QWebEngineProfile | None = None,
        session_policy: BrowserSessionPolicy | None = None,
        initial_url: QUrl | None = None,
    ):
        super().__init__()
        self.settings_manager = settings_manager
        self.incognito = incognito
        self._closed_tabs: list[str] = []
        self._sidebar_open = False
        self._sidebar_tab = "bookmarks"
        self._devtools_view: QWebEngineView | None = None
        self._devtools_panel: QWidget | None = None
        self._devtools_target: BrowserView | None = None
        self._active_pane = "main"  # "main" (tab) or "split"
        self._omnibox_last_synced = ""
        # Phase 3: session history for omnibox suggestions. Memory
        # only in this window; never written unless the user bookmarks.
        self._session_history: list[str] = []
        self._preconnected_hosts: set[str] = set()
        self._tab_last_active: dict[int, float] = {}
        self._audible_view_ids: set[int] = set()
        self.diagnostic_logger = DiagnosticLogger(settings_manager)
        # Restart-only settings as applied by THIS process.
        self._active_remember_me = bool(settings_manager.get("remember_me_enabled")) and not incognito
        self._active_hardware_video = bool(settings_manager.get("hardware_video_acceleration"))

        if session_policy is None:
            if incognito:
                session_policy = BrowserSessionPolicy()
            else:
                _, session_policy = shared_browser_session(settings_manager)
        self.session_policy = session_policy

        title = f"{APP_NAME}" + (" (Incognito)" if incognito else "")
        self.setWindowTitle(title)
        self.resize(1320, 840)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        icon_path = resource_path("icon_512.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        if incognito:
            self.profile = profile or QWebEngineProfile(self)
            self.interceptor = AdBlockInterceptor(
                self.settings_manager, self.session_policy, self.profile,
                incognito=True,
            )
            self.profile.setUrlRequestInterceptor(self.interceptor)
        else:
            if profile is None:
                self.profile, self.session_policy = shared_browser_session(
                    settings_manager
                )
            else:
                self.profile = profile
            self.interceptor = getattr(
                QApplication.instance(), "arkbrowse_interceptor", None
            )
            if self.interceptor is None:
                self.interceptor = AdBlockInterceptor(
                    self.settings_manager, self.session_policy, self.profile
                )
                self.profile.setUrlRequestInterceptor(self.interceptor)
        apply_profile_settings(self.profile, self.settings_manager, incognito=self.incognito)
        # Active mode is what the profile actually applied (a saved
        # Remember-me change waits for restart; see views.py).
        self._active_remember_me = bool(
            getattr(self.profile, "_ark_applied_remember", False)
        ) and not incognito

        # --- Root container with progress bar, find bar, main splitter, and sidebar ---
        root_widget = QWidget()
        root_layout = QVBoxLayout(root_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.load_progress = QProgressBar()
        self.load_progress.setObjectName("LoadProgress")
        self.load_progress.setRange(0, 100)
        self.load_progress.setTextVisible(False)
        self.load_progress.hide()
        root_layout.addWidget(self.load_progress)
        # Phase 3.2 landing polish: smooth, honest progress. The bar
        # eases toward the engine's reported percentage and never
        # runs ahead of it (no fake 8% jump); completion fills then
        # fades by hiding after a short beat.
        self._progress_target = 0
        self._progress_shown = 0.0
        self._progress_timer = QTimer(self)
        self._progress_timer.setInterval(16)
        self._progress_timer.timeout.connect(self._tick_progress)
        # Debounced preconnect: typing must stay instant; warm the
        # typed host once the user pauses, not on every keystroke.
        self._preconnect_timer = QTimer(self)
        self._preconnect_timer.setSingleShot(True)
        self._preconnect_timer.setInterval(180)
        self._preconnect_timer.timeout.connect(self._do_preconnect)
        self._preconnect_pending = ""

        self._build_find_bar()
        root_layout.addWidget(self.find_bar)

        content_row = QHBoxLayout()
        content_row.setContentsMargins(0, 0, 0, 0)
        content_row.setSpacing(0)

        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_splitter.setChildrenCollapsible(False)

        self.tabs = QTabWidget()
        self.tabs.setTabBar(ArkTabBar())
        # Custom circular close button per tab (see add_tab); the native
        # close button stays off so there is exactly one clear X per tab.
        self.tabs.setTabsClosable(False)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabBar().setIconSize(QSize(16, 16))
        # Scroll buttons appear only if tabs truly overflow the bar.
        self.tabs.tabBar().setUsesScrollButtons(True)
        self.tabs.currentChanged.connect(self._on_current_tab_changed)
        self.tabs.tabBar().installEventFilter(self)

        self.new_tab_btn = QPushButton()
        self.new_tab_btn.setObjectName("NewTabButton")
        self.new_tab_btn.setFixedSize(30, 30)
        self.new_tab_btn.setIconSize(QSize(16, 16))
        self.new_tab_btn.setToolTip("New tab (Ctrl+T)")
        self.new_tab_btn.clicked.connect(lambda: self.add_tab(focus=True))
        self.tabs.setCornerWidget(self.new_tab_btn, Qt.Corner.TopRightCorner)

        self.main_splitter.addWidget(self.tabs)

        self.workspace_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.workspace_splitter.setChildrenCollapsible(False)
        self.workspace_splitter.addWidget(self.main_splitter)

        self._build_split_panel()
        self.workspace_splitter.addWidget(self.split_panel)
        self.split_panel.hide()

        content_row.addWidget(self.workspace_splitter, 1)

        self._build_sidebar()
        content_row.addWidget(self.side_panel)

        root_layout.addLayout(content_row, 1)
        self.setCentralWidget(root_widget)

        self.toast_label = QLabel(self)
        self.toast_label.setObjectName("ToastLabel")
        self.toast_label.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.toast_label.hide)

        self._build_toolbar()
        self._build_shortcuts()
        self.apply_theme()

        # Periodic live stats refresh for shield badge & privacy panel
        self._stats_timer = QTimer(self)
        self._stats_timer.setInterval(700)
        self._stats_timer.timeout.connect(self._refresh_stats_ui)
        self._stats_timer.start()
        # Phase 3: discard long-idle background tabs to free RAM.
        # Chromium reloads a discarded tab when it is selected again.
        self._idle_timer = QTimer(self)
        self._idle_timer.setInterval(60_000)
        self._idle_timer.timeout.connect(self._discard_idle_tabs)
        self._idle_timer.start()

        if initial_url is not None and initial_url.isValid() and initial_url.toString():
            self.add_tab(url=initial_url, focus=True)
        else:
            start_url = self.settings_manager.get("homepage_url")
            if start_url in (NEW_TAB_URL, "arkbrowse:newtab", "", None) or not validate_stored_url(
                start_url, allow_new_tab=True
            ):
                self.add_tab(focus=True)
            else:
                self.add_tab(url=QUrl(start_url), focus=True)

    # -- Event filter for middle-click tab close -----------------------------

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.FocusIn and hasattr(self, "split_omnibox"):
            if obj is self.split_omnibox:
                self._set_active_pane("split")
            elif obj is getattr(self, "omnibox", None):
                self._set_active_pane("main")
        if obj is self.tabs.tabBar() and event.type() == QEvent.Type.MouseButtonRelease:
            if event.button() == Qt.MouseButton.MiddleButton:
                idx = self.tabs.tabBar().tabAt(event.pos())
                if idx != -1:
                    self.close_tab(idx)
                    return True
        # Tab close X turns brand-red on hover, back to text colour on leave.
        if getattr(obj, "objectName", lambda: "")() == "TabCloseBtn":
            if event.type() in (QEvent.Type.Enter, QEvent.Type.Leave):
                theme_name = self.settings_manager.get("theme_name")
                palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["Obsidian Dark"])
                color = BRAND_RED if event.type() == QEvent.Type.Enter else palette["text"]
                obj.setIcon(make_svg_icon("close", color, 12))
        return super().eventFilter(obj, event)

    # -- Find Bar (animated slide) -------------------------------------------

    def _build_find_bar(self) -> None:
        self.find_bar = QFrame()
        self.find_bar.setObjectName("FindBar")
        self.find_bar.setMaximumHeight(0)
        self.find_bar.hide()

        layout = QHBoxLayout(self.find_bar)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(6)

        self.find_input = QLineEdit()
        self.find_input.setObjectName("FindInput")
        self.find_input.setPlaceholderText("Find in page...")
        self.find_input.textChanged.connect(lambda _t: self._find_text(forward=True))
        self.find_input.returnPressed.connect(lambda: self._find_text(forward=True))
        layout.addWidget(self.find_input)

        self.find_case_check = QCheckBox("Match case")
        self.find_case_check.toggled.connect(lambda _c: self._find_text(forward=True))
        layout.addWidget(self.find_case_check)

        self.find_prev_btn = QPushButton()
        self.find_prev_btn.setObjectName("IconFlatBtn")
        self.find_prev_btn.setToolTip("Previous match")
        self.find_prev_btn.clicked.connect(lambda: self._find_text(forward=False))
        layout.addWidget(self.find_prev_btn)

        self.find_next_btn = QPushButton()
        self.find_next_btn.setObjectName("IconFlatBtn")
        self.find_next_btn.setToolTip("Next match")
        self.find_next_btn.clicked.connect(lambda: self._find_text(forward=True))
        layout.addWidget(self.find_next_btn)

        layout.addStretch(1)

        self.find_close_btn = QPushButton()
        self.find_close_btn.setObjectName("IconFlatBtn")
        self.find_close_btn.setToolTip("Close (Esc)")
        self.find_close_btn.clicked.connect(self.hide_find_bar)
        layout.addWidget(self.find_close_btn)

        self._find_anim = QPropertyAnimation(self.find_bar, b"maximumHeight", self)
        self._find_anim.setDuration(180)
        self._find_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def show_find_bar(self) -> None:
        self.find_bar.show()
        self._find_anim.stop()
        self._find_anim.setStartValue(self.find_bar.maximumHeight())
        self._find_anim.setEndValue(46)
        self._find_anim.start()
        self.find_input.setFocus()
        self.find_input.selectAll()

    def hide_find_bar(self) -> None:
        view = self.active_view()
        if view is not None:
            view.findText("")
        self._find_anim.stop()
        self._find_anim.setStartValue(self.find_bar.maximumHeight())
        self._find_anim.setEndValue(0)
        self._find_anim.finished.connect(self._on_find_hidden)
        self._find_anim.start()

    def _on_find_hidden(self) -> None:
        try:
            self._find_anim.finished.disconnect(self._on_find_hidden)
        except TypeError:
            pass
        if self.find_bar.maximumHeight() == 0:
            self.find_bar.hide()

    def _find_text(self, forward: bool = True) -> None:
        view = self.active_view()
        if view is None:
            return
        query = self.find_input.text()
        flags = QWebEnginePage.FindFlag(0)
        if not forward:
            flags |= QWebEnginePage.FindFlag.FindBackward
        if self.find_case_check.isChecked():
            flags |= QWebEnginePage.FindFlag.FindCaseSensitively
        view.findText(query, flags)

    # -- Technical & Productivity Sidebar (animated slide) -------------------

    def _build_sidebar(self) -> None:
        self.side_panel = QFrame()
        self.side_panel.setObjectName("SidePanel")
        self.side_panel.setMaximumWidth(0)
        self.side_panel.setMinimumWidth(0)
        self.side_panel.hide()

        layout = QVBoxLayout(self.side_panel)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self.side_title = QLabel("Bookmarks")
        self.side_title.setObjectName("SideTitle")
        layout.addWidget(self.side_title)

        # Header tabs
        tab_row = QHBoxLayout()
        tab_row.setSpacing(4)
        self.sb_btn_bookmarks = QPushButton("Bookmarks")
        self.sb_btn_downloads = QPushButton("Downloads")
        self.sb_btn_privacy = QPushButton("Privacy")
        for key, btn in (
            ("bookmarks", self.sb_btn_bookmarks),
            ("downloads", self.sb_btn_downloads),
            ("privacy", self.sb_btn_privacy),
        ):
            btn.setCheckable(True)
            btn.setObjectName("SegmentButton")
            btn.clicked.connect(lambda _c=False, k=key: self._switch_sidebar_tab(k))
            tab_row.addWidget(btn)

        self.sb_close_btn = QPushButton()
        self.sb_close_btn.setObjectName("IconFlatBtn")
        self.sb_close_btn.clicked.connect(lambda: self.toggle_sidebar(force=False))
        tab_row.addWidget(self.sb_close_btn)
        layout.addLayout(tab_row)

        self.side_list = QListWidget()
        self.side_list.setObjectName("SideList")
        self.side_list.setWordWrap(True)
        self.side_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        # itemActivated only: connecting itemClicked too fired every
        # bookmark/download action twice.
        self.side_list.itemActivated.connect(self._on_side_item_activated)
        layout.addWidget(self.side_list, 1)

        self.side_footer_btn = QPushButton("Remove Selected Bookmark")
        self.side_footer_btn.clicked.connect(self._on_side_footer_action)
        layout.addWidget(self.side_footer_btn)

        self._side_anim = QPropertyAnimation(self.side_panel, b"maximumWidth", self)
        self._side_anim.setDuration(220)
        self._side_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def toggle_sidebar(self, tab: str | None = None, force: bool | None = None) -> None:
        if force is not None:
            open_now = force
        elif tab is not None and self._sidebar_open and self._sidebar_tab != tab:
            open_now = True
        else:
            open_now = not self._sidebar_open

        if tab is not None:
            self._sidebar_tab = tab

        self._sidebar_open = open_now
        self.sidebar_action.setChecked(open_now)

        if open_now:
            self.side_panel.show()
            self._switch_sidebar_tab(self._sidebar_tab)
            self._side_anim.stop()
            self._side_anim.setStartValue(self.side_panel.maximumWidth())
            self._side_anim.setEndValue(310)
            self._side_anim.start()
        else:
            self._side_anim.stop()
            self._side_anim.setStartValue(self.side_panel.maximumWidth())
            self._side_anim.setEndValue(0)
            self._side_anim.finished.connect(self._on_sidebar_hidden)
            self._side_anim.start()

    def _on_sidebar_hidden(self) -> None:
        try:
            self._side_anim.finished.disconnect(self._on_sidebar_hidden)
        except TypeError:
            pass
        if not self._sidebar_open:
            self.side_panel.hide()

    def _switch_sidebar_tab(self, tab: str) -> None:
        self._sidebar_tab = tab
        if hasattr(self, "side_title"):
            self.side_title.setText(
                {"bookmarks": "Bookmarks", "downloads": "Downloads",
                 "privacy": "Privacy Shield"}.get(tab, "Sidebar")
            )
        self.sb_btn_bookmarks.setChecked(tab == "bookmarks")
        self.sb_btn_downloads.setChecked(tab == "downloads")
        self.sb_btn_privacy.setChecked(tab == "privacy")
        self._populate_sidebar()

    def _populate_sidebar(self) -> None:
        self.side_list.clear()
        if self._sidebar_tab == "bookmarks":
            self.side_footer_btn.setText("Remove Selected Bookmark")
            self.side_footer_btn.show()
            for bm in self.settings_manager.get_bookmarks():
                title = bm.get("title", "Bookmark")
                url = bm.get("url", "")
                item = QListWidgetItem(f"{title}\n{url}")
                item.setData(Qt.ItemDataRole.UserRole, ("bookmark", url))
                self.side_list.addItem(item)
            if self.side_list.count() == 0:
                self.side_list.addItem("No bookmarks yet.\nPress Ctrl+D to bookmark a page.")
        elif self._sidebar_tab == "downloads":
            self.side_footer_btn.setText("Open Downloads Folder")
            self.side_footer_btn.show()
            # Strictly separated lists: incognito must never list
            # normal downloads (Phase 3.3 audit, was reading the
            # normal list in every window).
            downloads = downloads_list(self.incognito)
            for dl in downloads:
                rec = dl.get("received", 0)
                tot = dl.get("total", 0)
                kb = round(rec / 1024, 1)
                tot_kb = round(tot / 1024, 1) if tot > 0 else "?"
                item = QListWidgetItem(
                    f"{dl['filename']}\n{dl['state']} ({kb} / {tot_kb} KB)"
                )
                item.setData(Qt.ItemDataRole.UserRole, ("download", dl["folder"]))
                self.side_list.addItem(item)
            if self.side_list.count() == 0:
                self.side_list.addItem(
                    "No incognito downloads in this session."
                    if self.incognito
                    else "No downloads in this session."
                )
        else:
            self._populate_privacy_panel()

    # -- Phase 2 privacy shield panel --------------------------------------
    def _current_site_host(self) -> str:
        view = self.active_view()
        if view is None:
            return ""
        url = view.url()
        return url.host() if url.scheme() in ("http", "https") else ""

    def _current_page_stats(self):
        view = self.active_view()
        if view is None:
            return self.session_policy.block_stats.for_page("site:unknown")
        url = view.url()
        key = BlockStatsStore.page_key(url.toString(), url.host())
        return self.session_policy.block_stats.for_page(key)

    def blocking_paused_for_current_site(self) -> bool:
        host = self._current_site_host()
        if not host:
            return False
        if self.incognito:
            return self.session_policy.is_session_blocking_paused(host)
        return self.settings_manager.is_blocking_paused(host)

    def toggle_blocking_for_current_site(self) -> None:
        host = self._current_site_host()
        if not host:
            self.show_toast("Open a website first, then pause blocking for it")
            return
        site = site_key(host)
        paused = not self.blocking_paused_for_current_site()
        if self.incognito:
            # Session-only: never written to settings from incognito.
            self.session_policy.set_session_blocking_paused(host, paused)
            self.show_toast(
                f"Blocking paused on {site} for this incognito session"
                if paused else f"Blocking resumed on {site}"
            )
        else:
            if not self.settings_manager.set_blocking_paused(host, paused):
                self.show_toast(self.settings_manager.last_error or "Could not save settings")
                return
            self.show_toast(
                f"Blocking paused on {site} (remembered)"
                if paused else f"Blocking resumed on {site}"
            )
        view = self.active_view()
        if view is not None:
            view.reload()
        self._refresh_stats_ui()
        if self._sidebar_open and self._sidebar_tab == "privacy":
            self._populate_sidebar()

    def _populate_privacy_panel(self) -> None:
        stats = self._current_page_stats()
        host = self._current_site_host()
        site = site_key(host) if host else ""
        paused = self.blocking_paused_for_current_site()
        enabled = bool(self.settings_manager.get("adblock_enabled"))
        mode = self.settings_manager.get("blocking_mode") or "standard"
        video_auto = bool(
            host
            and enabled
            and not paused
            and video_compat_paused(
                host,
                bool(self.settings_manager.get("video_compatibility_enabled")),
                self.session_policy.video_force_blocking_sites,
            )
        )
        if video_auto:
            self.side_footer_btn.setText(f"Block trackers on {site} anyway")
        else:
            self.side_footer_btn.setText(
                f"Resume blocking on {site}" if paused else f"Pause blocking on {site}"
                if site else "Pause blocking on this site"
            )
        self.side_footer_btn.show()
        self.side_list.addItem(f"This page: {stats.total} blocked requests")
        for category, label in CATEGORY_LABELS.items():
            count = stats.by_category.get(category, 0)
            if count:
                self.side_list.addItem(f"  {label}: {count}")
        self.side_list.addItem(
            f"Session total: {self.session_policy.blocked_count} blocked requests"
        )
        self.side_list.addItem(f"HTTPS Upgrades: {self.session_policy.https_upgraded_count}")
        if host and is_video_site(host):
            if video_auto:
                self.side_list.addItem(
                    "Video compatibility ON: blocking is auto-paused on "
                    f"{site} so playback does not stop. Trackers are "
                    "not blocked here. Use the button below to block "
                    "them anyway (video may stop)."
                )
            elif site in self.session_policy.video_force_blocking_sites:
                self.side_list.addItem(
                    "Video compatibility overridden: you chose to block "
                    f"trackers on {site} this session. If video stops, "
                    "pause blocking here."
                )
            else:
                self.side_list.addItem(
                    "Video site: ad endpoints needed by the player are "
                    "allowed so playback does not break."
                )
        if host and is_h264_heavy_site(host):
            self.side_list.addItem(
                "Codec limit: this site's video is mostly H.264/AAC, "
                "which arkBrowse's engine cannot decode (check "
                "arkbrowse://diagnostics). If reels stop, press "
                "Ctrl+K and choose Open Current Page in Default "
                "Browser — that browser has the codecs."
            )
        self.side_list.addItem(
            "Blocking: " + ("Off" if not enabled else f"{mode.capitalize()} mode")
            + (f" — paused on {site}" if paused else " — auto-paused (video)" if video_auto else "")
        )
        if stats.domains:
            self.side_list.addItem("--- Blocked on this page ---")
            for domain, count, category in stats.sorted_domains()[:30]:
                self.side_list.addItem(f"{domain} ×{count} ({CATEGORY_LABELS[category]})")
        elif site:
            self.side_list.addItem("Nothing blocked on this page yet.")
        else:
            self.side_list.addItem("Open a website to see what arkBrowse blocks there.")

    def refresh_downloads_panel(self) -> None:
        if self._sidebar_open and self._sidebar_tab == "downloads":
            self._populate_sidebar()

    def _on_side_item_activated(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(data, tuple):
            return
        kind, value = data
        if kind == "bookmark" and value:
            self.add_tab(url=QUrl(value), focus=True)
        elif kind == "download" and value and os.path.exists(value):
            QDesktopServices.openUrl(QUrl.fromLocalFile(value))

    def _on_side_footer_action(self) -> None:
        if self._sidebar_tab == "bookmarks":
            item = self.side_list.currentItem()
            if item is not None:
                data = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(data, tuple) and data[0] == "bookmark":
                    if self.incognito:
                        self.show_toast("Bookmarks cannot be changed in Incognito")
                        return
                    if not self.settings_manager.remove_bookmark(data[1]):
                        self.show_toast(self.settings_manager.last_error or "Could not save settings")
                    self._populate_sidebar()
                    self._update_bookmark_star()
        elif self._sidebar_tab == "downloads":
            dl_dir = os.path.expanduser("~/Downloads")
            os.makedirs(dl_dir, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(dl_dir))
        else:
            host = self._current_site_host()
            site = site_key(host) if host else ""
            if (
                host
                and not self.blocking_paused_for_current_site()
                and video_compat_paused(
                    host,
                    bool(self.settings_manager.get("video_compatibility_enabled")),
                    self.session_policy.video_force_blocking_sites,
                )
            ):
                self.session_policy.video_force_blocking_sites.add(site)
                self.show_toast(
                    f"Blocking trackers on {site} anyway — video may stop"
                )
                view = self.active_view()
                if view is not None:
                    view.reload()
                self._refresh_stats_ui()
                if self._sidebar_open and self._sidebar_tab == "privacy":
                    self._populate_sidebar()
            else:
                self.session_policy.video_force_blocking_sites.discard(site)
                self.toggle_blocking_for_current_site()

    # -- Split-Screen Study View, Tab Audio & Toast --------------------------

    def _build_split_panel(self) -> None:
        self.split_panel = QWidget()
        self.split_panel.setObjectName("SplitPanel")
        self.split_panel.setProperty("activePane", False)
        layout = QVBoxLayout(self.split_panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("SplitHeader")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(6, 4, 6, 4)
        h_layout.setSpacing(4)

        self.split_back_btn = QPushButton()
        self.split_back_btn.setObjectName("IconFlatBtn")
        self.split_back_btn.clicked.connect(lambda: self.split_view.back())
        h_layout.addWidget(self.split_back_btn)

        self.split_fwd_btn = QPushButton()
        self.split_fwd_btn.setObjectName("IconFlatBtn")
        self.split_fwd_btn.clicked.connect(lambda: self.split_view.forward())
        h_layout.addWidget(self.split_fwd_btn)

        self.split_reload_btn = QPushButton()
        self.split_reload_btn.setObjectName("IconFlatBtn")
        self.split_reload_btn.clicked.connect(lambda: self.split_view.reload())
        h_layout.addWidget(self.split_reload_btn)

        self.split_omnibox = QLineEdit()
        self.split_omnibox.setObjectName("SplitOmnibox")
        self.split_omnibox.setPlaceholderText("Split view: enter URL or search...")
        self.split_omnibox.returnPressed.connect(self._navigate_split_omnibox)
        h_layout.addWidget(self.split_omnibox, 1)

        self.split_close_btn = QPushButton()
        self.split_close_btn.setObjectName("IconFlatBtn")
        self.split_close_btn.setToolTip("Close Split View (Alt+S)")
        self.split_close_btn.clicked.connect(lambda: self.toggle_split_view(force=False))
        h_layout.addWidget(self.split_close_btn)

        layout.addWidget(header)

        self.split_view = BrowserView(self, self.profile)
        self.split_view.urlChanged.connect(self._on_split_url_changed)
        self.split_omnibox.installEventFilter(self)
        layout.addWidget(self.split_view, 1)

    def toggle_split_view(self, force: bool | None = None) -> None:
        show_now = (self.split_panel.isHidden()) if force is None else force
        if show_now:
            if not self.split_view.url().scheme():
                self._show_start_page(self.split_view)
            self.split_panel.show()
            self.workspace_splitter.setSizes([660, 660])
            self.split_action.setChecked(True)
            self._set_active_pane("split")
            self.split_omnibox.setFocus()
        else:
            self.split_panel.hide()
            self.split_action.setChecked(False)
            self._set_active_pane("main")

    def _on_split_url_changed(self, qurl: QUrl) -> None:
        if qurl.scheme().lower() in ("http", "https", "ftp", "file"):
            self.split_view._ark_start_page = False
        text = "" if qurl.scheme() == "arkbrowse" else qurl.toString()
        if not self.split_omnibox.hasFocus():
            self.split_omnibox.setText(text)
        if self._active_pane == "split":
            self._sync_omnibox_and_security(qurl)
            self._update_bookmark_star()
            self._update_zoom_badge(self.split_view)

    def _navigate_split_omnibox(self) -> None:
        self._set_active_pane("split")
        text = self.split_omnibox.text().strip()
        if not text:
            return
        url = build_navigation_url(text, self.settings_manager.get("default_search_engine"))
        target = self.prepare_http_navigation(url)
        if target is not None:
            self.split_view.setUrl(target)

    def _apply_tab_button_icons(self, view: BrowserView) -> None:
        theme_name = self.settings_manager.get("theme_name")
        palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["Obsidian Dark"])
        color = palette["text"]
        if hasattr(view, "_tab_close_btn"):
            view._tab_close_btn.setIcon(make_svg_icon("close", color, 12))
        if hasattr(view, "_tab_audio_btn"):
            muted = view.page().isAudioMuted()
            view._tab_audio_btn.setIcon(
                make_svg_icon("volume_off" if muted else "volume_on", BRAND_RED if muted else color, 12)
            )

    def _on_tab_audible_changed(self, view: BrowserView, audible: bool) -> None:
        if audible:
            self._audible_view_ids.add(id(view))
        else:
            # Was add-only: a tab that once played audio was exempt
            # from idle discard forever.
            self._audible_view_ids.discard(id(view))
        if hasattr(view, "_tab_audio_btn"):
            if audible or view.page().isAudioMuted():
                view._tab_audio_btn.show()
            else:
                view._tab_audio_btn.hide()

    def _toggle_mute_view(self, view: BrowserView) -> None:
        muted = not view.page().isAudioMuted()
        view.page().setAudioMuted(muted)
        self._apply_tab_button_icons(view)
        if hasattr(view, "_tab_audio_btn") and muted:
            view._tab_audio_btn.show()
        self.show_toast("Tab muted" if muted else "Tab unmuted")

    def _toggle_mute_current_tab(self) -> None:
        view = self.active_view()
        if view is not None:
            self._toggle_mute_view(view)

    def show_toast(self, message: str, duration_ms: int = 2200) -> None:
        self.toast_label.setText(message)
        self.toast_label.adjustSize()
        x = max(16, self.width() - self.toast_label.width() - 24)
        y = max(60, self.height() - self.toast_label.height() - 22)
        self.toast_label.move(x, y)
        self.toast_label.raise_()
        self.toast_label.show()
        self._toast_timer.start(duration_ms)

    # -- DevTools Split Pane (F12) -------------------------------------------

    def _build_devtools_panel(self) -> QWidget:
        """DevTools in a panel with OUR header + working close X.

        Owner report 2026-12-30: the X inside the Chromium DevTools
        frontend does nothing in QtWebEngine (the frontend asks the
        host to close the window; Qt provides no such host action).
        So arkBrowse provides its own header bar above DevTools with
        a real close button. F12 / Ctrl+Shift+I also toggle.
        """
        panel = QWidget()
        panel.setObjectName("DevToolsPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header = QHBoxLayout()
        header.setContentsMargins(12, 4, 6, 4)
        header.setSpacing(8)
        title = QLabel("Developer Tools")
        title.setObjectName("DevToolsTitle")
        header.addWidget(title)
        hint = QLabel("F12 to close")
        hint.setObjectName("HintLabel")
        header.addWidget(hint)
        header.addStretch(1)
        self.devtools_close_btn = QPushButton("✕")
        self.devtools_close_btn.setObjectName("DevToolsCloseBtn")
        self.devtools_close_btn.setFixedSize(30, 26)
        self.devtools_close_btn.setToolTip("Close Developer Tools (F12)")
        self.devtools_close_btn.clicked.connect(self.close_devtools)
        header.addWidget(self.devtools_close_btn)
        layout.addLayout(header)
        # DevTools page on THIS window's profile: an incognito target
        # must never inspect through the normal/default profile.
        self._devtools_view = QWebEngineView()
        self._devtools_view.setPage(QWebEnginePage(self.profile, self._devtools_view))
        layout.addWidget(self._devtools_view, 1)
        return panel

    def open_devtools(self, view: BrowserView | None = None) -> None:
        target = view or self.active_view()
        if target is None:
            return
        if self._devtools_panel is None:
            self._devtools_panel = self._build_devtools_panel()
            self.main_splitter.addWidget(self._devtools_panel)
            self.main_splitter.setSizes([540, 300])
        target.page().setDevToolsPage(self._devtools_view.page())
        self._devtools_target = target
        self._devtools_panel.show()
        self.devtools_action.setChecked(True)

    def close_devtools(self) -> None:
        """Single close path: header X, F12 toggle, tab close."""
        if self._devtools_target is not None:
            self._devtools_target.page().setDevToolsPage(None)
            self._devtools_target = None
        if self._devtools_panel is not None:
            self._devtools_panel.hide()
        if hasattr(self, "devtools_action"):
            self.devtools_action.setChecked(False)

    def toggle_devtools(self) -> None:
        if self._devtools_panel is not None and not self._devtools_panel.isHidden():
            self.close_devtools()
        else:
            self.open_devtools()

    # -- Toolbar & Shortcuts -------------------------------------------------

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Navigation")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(18, 18))
        self.addToolBar(toolbar)

        if self.incognito:
            badge = QLabel("Incognito")
            badge.setObjectName("IncognitoBadge")
            # Container: Qt toolbar clips border-radius on direct widgets.
            badge_wrap = QWidget()
            badge_layout = QHBoxLayout(badge_wrap)
            badge_layout.setContentsMargins(2, 2, 2, 2)
            badge_layout.addWidget(badge)
            toolbar.addWidget(badge_wrap)

        self.back_action = QAction(self)
        self.back_action.setToolTip("Back (Alt+Left)")
        self.back_action.triggered.connect(lambda: self.active_view() and self.active_view().back())
        toolbar.addAction(self.back_action)

        self.forward_action = QAction(self)
        self.forward_action.setToolTip("Forward (Alt+Right)")
        self.forward_action.triggered.connect(lambda: self.active_view() and self.active_view().forward())
        toolbar.addAction(self.forward_action)

        self.reload_action = QAction(self)
        self.reload_action.setToolTip("Reload (Ctrl+R)")
        self.reload_action.triggered.connect(self._reload_current)
        toolbar.addAction(self.reload_action)

        self.home_action = QAction(self)
        self.home_action.setToolTip("Home")
        self.home_action.triggered.connect(self._go_home)
        toolbar.addAction(self.home_action)

        self.security_icon = QLabel()
        self.security_icon.setObjectName("SecurityIcon")
        toolbar.addWidget(self.security_icon)

        self.omnibox = QLineEdit()
        self.omnibox.setObjectName("Omnibox")
        self.omnibox.setPlaceholderText("Search or enter a website address (Ctrl+L)")
        self.omnibox.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.omnibox.returnPressed.connect(self._navigate_from_omnibox)
        self.omnibox.textChanged.connect(self._on_omnibox_text_changed)
        self._omnibox_model = QStringListModel(self)
        completer = QCompleter(self._omnibox_model, self)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setMaxVisibleItems(8)
        completer.popup().setObjectName("OmniboxPopup")
        self.omnibox.setCompleter(completer)
        self._refresh_omnibox_suggestions()
        self.omnibox.installEventFilter(self)
        toolbar.addWidget(self.omnibox)

        self.zoom_badge = QLabel("100%")
        self.zoom_badge.setObjectName("ZoomBadge")
        self.zoom_badge_action = toolbar.addWidget(self.zoom_badge)
        self.zoom_badge_action.setVisible(False)

        self.bookmark_action = QAction(self)
        self.bookmark_action.setToolTip("Bookmark this page (Ctrl+D)")
        self.bookmark_action.triggered.connect(self._toggle_current_bookmark)
        toolbar.addAction(self.bookmark_action)

        self.shield_btn = QToolButton()
        self.shield_btn.setText(" 0")
        self.shield_btn.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.shield_btn.setObjectName("ShieldButton")
        self.shield_btn.setToolTip("Privacy Shield — blocked requests on this page; click for details")
        self.shield_btn.clicked.connect(lambda: self.toggle_sidebar(tab="privacy"))
        shield_wrap = QWidget()
        shield_layout = QHBoxLayout(shield_wrap)
        shield_layout.setContentsMargins(2, 2, 2, 2)
        shield_layout.addWidget(self.shield_btn)
        toolbar.addWidget(shield_wrap)

        self.cmd_action = QAction(self)
        self.cmd_action.setToolTip("Command Palette (Ctrl+K)")
        self.cmd_action.triggered.connect(self.open_command_palette)
        toolbar.addAction(self.cmd_action)

        self.reader_action = QAction(self)
        self.reader_action.setToolTip("Reader / Focus Mode (Alt+R)")
        self.reader_action.triggered.connect(lambda: self.active_view() and self.active_view().toggle_reader_mode())
        toolbar.addAction(self.reader_action)

        self.split_action = QAction(self)
        self.split_action.setCheckable(True)
        self.split_action.setToolTip("Split-Screen Study View (Alt+S)")
        self.split_action.triggered.connect(self.toggle_split_view)
        toolbar.addAction(self.split_action)

        self.screenshot_action = QAction(self)
        self.screenshot_action.setToolTip("Capture Screenshot (Ctrl+Shift+S)")
        self.screenshot_action.triggered.connect(lambda: self.active_view() and self.active_view().capture_screenshot())
        toolbar.addAction(self.screenshot_action)

        self.sidebar_action = QAction(self)
        self.sidebar_action.setCheckable(True)
        self.sidebar_action.setToolTip("Toggle Sidebar: Bookmarks, Downloads, Privacy (Ctrl+B)")
        self.sidebar_action.triggered.connect(lambda: self.toggle_sidebar())
        toolbar.addAction(self.sidebar_action)

        self.devtools_action = QAction(self)
        self.devtools_action.setCheckable(True)
        self.devtools_action.setToolTip("Developer Tools (F12)")
        self.devtools_action.triggered.connect(self.toggle_devtools)
        toolbar.addAction(self.devtools_action)

        self.new_window_action = QAction(self)
        self.new_window_action.setToolTip("New Window (Ctrl+N)")
        self.new_window_action.triggered.connect(self._open_new_window)
        toolbar.addAction(self.new_window_action)

        self.incognito_action = QAction(self)
        self.incognito_action.setToolTip("New Incognito Window (Ctrl+Shift+N)")
        self.incognito_action.triggered.connect(lambda: self._open_incognito_window())
        toolbar.addAction(self.incognito_action)

        self.settings_action = QAction(self)
        self.settings_action.setToolTip("Settings")
        self.settings_action.triggered.connect(self._open_settings)
        toolbar.addAction(self.settings_action)

        self._refresh_toolbar_icons()

    def _build_shortcuts(self) -> None:
        shortcuts = [
            (QKeySequence("Ctrl+T"), lambda: self.add_tab(focus=True)),
            (QKeySequence("Ctrl+Shift+T"), self._reopen_closed_tab),
            (QKeySequence("Ctrl+N"), self._open_new_window),
            (QKeySequence("Ctrl+W"), self._close_active),
            (QKeySequence("Ctrl+L"), self._focus_omnibox),
            (QKeySequence("Ctrl+K"), self.open_command_palette),
            (QKeySequence("Ctrl+Shift+P"), self.open_command_palette),
            (QKeySequence("Ctrl+B"), lambda: self.toggle_sidebar()),
            (QKeySequence("Ctrl+D"), self._toggle_current_bookmark),
            (QKeySequence("Ctrl+F"), self.show_find_bar),
            (QKeySequence("Escape"), self.hide_find_bar),
            (QKeySequence("F12"), self.toggle_devtools),
            (QKeySequence("Ctrl+Shift+I"), self.toggle_devtools),
            (QKeySequence("Alt+R"), lambda: self.active_view() and self.active_view().toggle_reader_mode()),
            (QKeySequence("Alt+S"), self.toggle_split_view),
            (QKeySequence("Ctrl+Shift+S"), lambda: self.active_view() and self.active_view().capture_screenshot()),
            (QKeySequence("Ctrl+M"), self._toggle_mute_current_tab),
            (QKeySequence("Ctrl+U"), lambda: self.active_view() and self.active_view()._view_source()),
            (QKeySequence("Ctrl+R"), self._reload_current),
            (QKeySequence("F5"), self._reload_current),
            (QKeySequence("Ctrl+Shift+N"), lambda: self._open_incognito_window()),
            (QKeySequence("Alt+Left"), lambda: self.active_view() and self.active_view().back()),
            (QKeySequence("Alt+Right"), lambda: self.active_view() and self.active_view().forward()),
            (QKeySequence("Ctrl+S"), lambda: self.active_view() and self.active_view().page().triggerAction(QWebEnginePage.WebAction.SavePage)),
            (QKeySequence("Ctrl+P"), lambda: self.active_view() and self.active_view()._print_page()),
            (QKeySequence("Ctrl++"), lambda: self._adjust_zoom(0.1)),
            (QKeySequence("Ctrl+="), lambda: self._adjust_zoom(0.1)),
            (QKeySequence("Ctrl+-"), lambda: self._adjust_zoom(-0.1)),
            (QKeySequence("Ctrl+0"), lambda: self._reset_zoom()),
            (QKeySequence("Ctrl+Tab"), lambda: self._cycle_tab(1)),
            (QKeySequence("Ctrl+Shift+Tab"), lambda: self._cycle_tab(-1)),
        ]
        for keyseq, handler in shortcuts:
            action = QAction(self)
            action.setShortcut(keyseq)
            action.triggered.connect(handler)
            self.addAction(action)

        for idx in range(1, 10):
            act = QAction(self)
            act.setShortcut(QKeySequence(f"Ctrl+{idx}"))
            act.triggered.connect(lambda _c=False, i=idx - 1: self._switch_to_tab_index(i))
            self.addAction(act)

    # -- Command Palette -----------------------------------------------------

    def open_command_palette(self) -> None:
        commands = [
            ("New Tab", "Ctrl+T", lambda: self.add_tab(focus=True)),
            ("Close Current Tab / Split Pane", "Ctrl+W", self._close_active),
            ("Reopen Closed Tab", "Ctrl+Shift+T", self._reopen_closed_tab),
            ("New Window", "Ctrl+N", self._open_new_window),
            ("New Incognito Window", "Ctrl+Shift+N", lambda: self._open_incognito_window()),
            ("Toggle Sidebar (Bookmarks / Downloads / Privacy)", "Ctrl+B", lambda: self.toggle_sidebar()),
            ("Toggle Developer Tools", "F12", self.toggle_devtools),
            ("Toggle Reader / Focus Mode", "Alt+R", lambda: self.active_view() and self.active_view().toggle_reader_mode()),
            ("Toggle Split-Screen Study View", "Alt+S", self.toggle_split_view),
            ("Capture Page Screenshot", "Ctrl+Shift+S", lambda: self.active_view() and self.active_view().capture_screenshot()),
            ("Mute / Unmute Current Tab", "Ctrl+M", self._toggle_mute_current_tab),
            ("Find in Page", "Ctrl+F", self.show_find_bar),
            ("Bookmark Current Page", "Ctrl+D", self._toggle_current_bookmark),
            ("Save Page As...", "Ctrl+S", lambda: self.active_view() and self.active_view().page().triggerAction(QWebEnginePage.WebAction.SavePage)),
            ("Print Page...", "Ctrl+P", lambda: self.active_view() and self.active_view()._print_page()),
            ("View Page Source", "Ctrl+U", lambda: self.active_view() and self.active_view()._view_source()),
            ("Zoom In", "Ctrl++", lambda: self._adjust_zoom(0.1)),
            ("Zoom Out", "Ctrl+-", lambda: self._adjust_zoom(-0.1)),
            ("Reset Zoom (100%)", "Ctrl+0", self._reset_zoom),
            ("Open Settings", "", self._open_settings),
            ("Open Diagnostics (video / captcha / speed)", "", self.open_diagnostics),
            ("Open Current Page in Default Browser", "", self.open_current_in_default_browser),
            (
                f"Toggle AdBlock ({'On' if self.settings_manager.get('adblock_enabled') else 'Off'})",
                "",
                self._toggle_adblock,
            ),
            (
                "Pause / Resume Blocking on This Site",
                "",
                self.toggle_blocking_for_current_site,
            ),
        ]
        for theme_name in THEME_PALETTES:
            commands.append((
                f"Theme: {theme_name}",
                "",
                lambda t=theme_name: self._quick_set_theme(t),
            ))
        for i in range(self.tabs.count()):
            commands.append((
                f"Switch to Tab {i + 1}: {self.tabs.tabText(i)}",
                "",
                lambda idx=i: self.tabs.setCurrentIndex(idx),
            ))
        for bm in self.settings_manager.get_bookmarks():
            commands.append((
                f"Bookmark: {bm.get('title')} ({bm.get('url')})",
                "",
                lambda u=bm.get("url"): self.add_tab(url=QUrl(u), focus=True),
            ))

        dlg = CommandPalette(commands, parent=self)
        center = self.geometry().center()
        dlg.move(center.x() - 260, self.geometry().top() + 86)
        dlg.exec()

    def _quick_set_theme(self, theme_name: str) -> None:
        if self.incognito:
            self.show_toast("Theme changes are not saved from incognito")
            return
        snapshot = self.settings_manager.snapshot()
        self.settings_manager.set("theme_name", theme_name)
        if not self.settings_manager.save():
            self.settings_manager.restore(snapshot)
            self.show_toast(self.settings_manager.last_error or "Could not save settings")
            return
        self._on_settings_applied()

    def _toggle_adblock(self) -> None:
        if self.incognito:
            self.show_toast("Blocking changes are not saved from incognito")
            return
        snapshot = self.settings_manager.snapshot()
        current = bool(self.settings_manager.get("adblock_enabled"))
        self.settings_manager.set("adblock_enabled", not current)
        if not self.settings_manager.save():
            self.settings_manager.restore(snapshot)
            self.show_toast(self.settings_manager.last_error or "Could not save settings")
            return
        self._refresh_stats_ui()

    # -- Tab management ------------------------------------------------------

    def current_view(self) -> BrowserView | None:
        return self.tabs.currentWidget()

    def active_view(self) -> BrowserView | None:
        """The pane shortcuts/toolbar act on: split when focused, else tab."""
        if (
            self._active_pane == "split"
            and hasattr(self, "split_panel")
            and not self.split_panel.isHidden()
        ):
            return self.split_view
        return self.current_view()

    def _set_active_pane(self, pane: str) -> None:
        if pane == "split" and (
            not hasattr(self, "split_panel") or self.split_panel.isHidden()
        ):
            pane = "main"
        changed = pane != self._active_pane
        self._active_pane = pane
        if hasattr(self, "split_panel"):
            self.split_panel.setProperty("activePane", pane == "split")
            self.split_panel.style().unpolish(self.split_panel)
            self.split_panel.style().polish(self.split_panel)
        if hasattr(self, "tabs"):
            self.tabs.setProperty("activePane", pane == "main")
            self.tabs.style().unpolish(self.tabs)
            self.tabs.style().polish(self.tabs)
        if changed:
            view = self.active_view()
            if view is not None and hasattr(self, "omnibox"):
                self._sync_omnibox_and_security(view.url(), force=True)
                self._update_bookmark_star()
                self._update_zoom_badge(view)
                self._update_reload_action(view)

    def _note_view_focused(self, view: BrowserView) -> None:
        if hasattr(self, "split_view") and view is self.split_view:
            self._set_active_pane("split")
        elif self.tabs.indexOf(view) != -1:
            self._set_active_pane("main")

    def _close_active(self) -> None:
        """Ctrl+W: close the focused pane, never the wrong tab."""
        if self._active_pane == "split" and not self.split_panel.isHidden():
            self.toggle_split_view(force=False)
            self.show_toast("Split view closed")
            return
        self.close_tab(self.tabs.currentIndex())

    def add_tab(self, url: QUrl | None = None, focus: bool = False) -> BrowserView:
        view = BrowserView(self, self.profile)
        index = self.tabs.addTab(view, "New Tab")

        view.titleChanged.connect(lambda title, v=view: self._on_title_changed(v, title))
        view.iconChanged.connect(lambda icon, v=view: self._on_icon_changed(v, icon))
        view.urlChanged.connect(lambda qurl, v=view: self._on_url_changed(v, qurl))
        view.loadStarted.connect(lambda v=view: self._on_load_started(v))
        view.loadProgress.connect(lambda pct, v=view: self._on_load_progress(v, pct))
        view.loadFinished.connect(lambda ok, v=view: self._on_load_finished(v, ok))

        # Custom crisp tab buttons (Audio Mute + Close X) so the X is always visible
        btn_box = QWidget()
        btn_layout = QHBoxLayout(btn_box)
        # Right inset keeps the X clear of the pill edge; vertical centring
        # comes from the layout alignment below.
        btn_layout.setContentsMargins(2, 0, 5, 0)
        btn_layout.setSpacing(3)
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        audio_btn = QPushButton()
        audio_btn.setObjectName("TabAudioBtn")
        audio_btn.setFixedSize(20, 20)
        audio_btn.setIconSize(QSize(12, 12))
        audio_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        audio_btn.setToolTip("Mute / Unmute tab (Ctrl+M)")
        audio_btn.hide()
        audio_btn.clicked.connect(lambda _c=False, v=view: self._toggle_mute_view(v))
        btn_layout.addWidget(audio_btn)

        close_btn = QPushButton()
        close_btn.setObjectName("TabCloseBtn")
        # 22x22 circular hit target: easy to hit, hard to hit by accident
        # when aiming for the tab title.
        close_btn.setFixedSize(22, 22)
        close_btn.setIconSize(QSize(12, 12))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        close_btn.setToolTip("Close tab (Ctrl+W) · Reopen with Ctrl+Shift+T")
        close_btn.installEventFilter(self)
        close_btn.clicked.connect(lambda _c=False, v=view: self.close_tab(self.tabs.indexOf(v)))
        btn_layout.addWidget(close_btn)

        view._tab_audio_btn = audio_btn
        view._tab_close_btn = close_btn
        self._apply_tab_button_icons(view)
        self.tabs.tabBar().setTabButton(index, QTabBar.ButtonPosition.RightSide, btn_box)

        page = view.page()
        if hasattr(page, "recentlyAudibleChanged"):
            page.recentlyAudibleChanged.connect(
                lambda audible, v=view: self._on_tab_audible_changed(v, audible)
            )

        if url is None or not url.toString():
            self._show_start_page(view)
        else:
            view._ark_start_page = False
            view.setUrl(url)

        if focus:
            self.tabs.setCurrentIndex(index)
            self.omnibox.setFocus()
        return view

    def _show_start_page(self, view: BrowserView) -> None:
        theme_name = self.settings_manager.get("theme_name")
        palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["Obsidian Dark"])
        engine = self.settings_manager.get("default_search_engine")
        html = build_start_page_html(
            palette,
            engine,
            incognito=self.incognito,
            bookmarks=self.settings_manager.get_bookmarks(),
            blocked_count=self.session_policy.blocked_count,
            https_count=self.session_policy.https_upgraded_count,
        )
        view._ark_start_page = True
        view.setHtml(html, QUrl(NEW_TAB_URL))

    def close_tab(self, index: int) -> None:
        if index < 0:
            return
        widget = self.tabs.widget(index)
        if widget is not None:
            url_str = widget.url().toString()
            if url_str and not url_str.startswith("arkbrowse://"):
                self._closed_tabs.append(url_str)
                del self._closed_tabs[:-25]  # bounded reopen history
            self._tab_last_active.pop(id(widget), None)
            self._audible_view_ids.discard(id(widget))
            if widget is self._devtools_target:
                self.close_devtools()
        self.tabs.removeTab(index)
        if widget is not None:
            widget.deleteLater()
        if self.tabs.count() == 0:
            self.add_tab(focus=True)

    def _reopen_closed_tab(self) -> None:
        if self._closed_tabs:
            url_str = self._closed_tabs.pop()
            self.add_tab(url=QUrl(url_str), focus=True)

    def _cycle_tab(self, delta: int) -> None:
        count = self.tabs.count()
        if count > 1:
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + delta) % count)

    def _switch_to_tab_index(self, idx: int) -> None:
        if 0 <= idx < self.tabs.count():
            self.tabs.setCurrentIndex(idx)

    def _on_current_tab_changed(self, _index: int) -> None:
        self._active_pane = "main"
        if hasattr(self, "split_panel"):
            self.split_panel.setProperty("activePane", False)
        view = self.current_view()
        if view is not None:
            self._note_tab_active(view)
            self._sync_omnibox_and_security(view.url())
            self._update_reload_action(view)
            self._update_zoom_badge(view)
            self._update_bookmark_star()
            if self._devtools_panel is not None and self._devtools_panel.isVisible():
                view.page().setDevToolsPage(self._devtools_view.page())
                self._devtools_target = view

    # -- Per-tab signal handlers ---------------------------------------------

    def _on_title_changed(self, view: BrowserView, title: str) -> None:
        index = self.tabs.indexOf(view)
        if index != -1:
            display = title if title else "New Tab"
            self.tabs.setTabText(index, display[:24] + ("…" if len(display) > 24 else ""))
            self.tabs.setTabToolTip(index, title)

    def _on_icon_changed(self, view: BrowserView, icon) -> None:
        index = self.tabs.indexOf(view)
        if index != -1 and not icon.isNull():
            self.tabs.setTabIcon(index, icon)

    def _on_url_changed(self, view: BrowserView, qurl: QUrl) -> None:
        if qurl.scheme().lower() != "arkbrowse":
            # Internal-page flags must not outlive navigation away
            # (diagnostics allowances persisted for the tab's life).
            view._ark_start_page = False
            view._ark_diagnostics = False
        if qurl.scheme().lower() in ("http", "https", "ftp", "file"):
            self._note_tab_active(view)
            url_str = qurl.toString()
            if url_str and url_str not in self._session_history:
                self._session_history.insert(0, url_str)
                del self._session_history[200:]
                self._refresh_omnibox_suggestions()
        if view is self.current_view() and self._active_pane == "main":
            self._sync_omnibox_and_security(qurl)
            self._update_bookmark_star()
            self._refresh_stats_ui()

    def _tick_progress(self) -> None:
        # Ease toward the engine-reported target; never exceed it.
        diff = self._progress_target - self._progress_shown
        if abs(diff) < 0.6:
            self._progress_shown = float(self._progress_target)
            self._progress_timer.stop()
            if self._progress_target >= 100:
                QTimer.singleShot(140, self.load_progress.hide)
        else:
            self._progress_shown += diff * 0.22
        self.load_progress.setValue(int(self._progress_shown))

    def _set_progress_target(self, pct: int) -> None:
        self._progress_target = max(0, min(100, int(pct)))
        if self._progress_shown > self._progress_target:
            self._progress_shown = float(self._progress_target)
        self.load_progress.show()
        if not self._progress_timer.isActive():
            self._progress_timer.start()

    def _on_load_started(self, view: BrowserView) -> None:
        view.setProperty("ark_loading", True)
        if view is self.active_view():
            self.reload_action.setIcon(self._icon_stop)
            self.reload_action.setToolTip("Stop")
            self._progress_shown = 0.0
            self.load_progress.setValue(0)
            self._set_progress_target(4)

    def _on_load_progress(self, view: BrowserView, pct: int) -> None:
        if view is self.active_view():
            self._set_progress_target(max(4, pct))

    def _on_load_finished(self, view: BrowserView, _ok: bool) -> None:
        view.setProperty("ark_loading", False)
        self.diagnostic_logger.log(
            "load_finished", ok=bool(_ok), url=view.url().toString(),
            blocked_session=self.session_policy.blocked_count,
            allowed_media=getattr(self.session_policy, "allowed_media_count", 0),
            allowed_video_compat=getattr(self.session_policy, "allowed_video_compat_count", 0),
        )
        if view is self.active_view():
            self.reload_action.setIcon(self._icon_reload)
            self.reload_action.setToolTip("Reload (Ctrl+R)")
            self._set_progress_target(100)
            self._refresh_stats_ui()

    def _sync_omnibox_and_security(self, qurl: QUrl, force: bool = False) -> None:
        text = "" if qurl.scheme() == "arkbrowse" else qurl.toString()
        # Never clobber what the user is typing on a redirect/url change.
        user_editing = (
            self.omnibox.hasFocus()
            and self.omnibox.text() != self._omnibox_last_synced
        )
        if force or not user_editing:
            self.omnibox.setText(text)
            self._omnibox_last_synced = text
        self._update_security_icon(qurl)

    def _update_security_icon(self, qurl: QUrl) -> None:
        if qurl.scheme() == "arkbrowse":
            self.security_icon.clear()
            self.security_icon.setToolTip("")
        elif qurl.scheme() == "https":
            self.security_icon.setPixmap(self._icon_lock_closed.pixmap(17, 17))
            self.security_icon.setToolTip("Secure connection (HTTPS)")
        else:
            self.security_icon.setPixmap(self._icon_lock_open.pixmap(17, 17))
            self.security_icon.setToolTip("Not secure (HTTP)")

    def _update_bookmark_star(self) -> None:
        view = self.active_view()
        if view is None or not hasattr(self, "_icon_star"):
            return
        url_str = view.url().toString()
        is_bm = bool(url_str and self.settings_manager.is_bookmarked(url_str))
        self.bookmark_action.setIcon(self._icon_star_filled if is_bm else self._icon_star)

    def _toggle_current_bookmark(self) -> None:
        view = self.active_view()
        if view is None:
            return
        if self.incognito:
            self.show_toast("Bookmarks are not saved in Incognito")
            return
        url_str = view.url().toString()
        if not validate_stored_url(url_str):
            self.show_toast("This page cannot be bookmarked")
            return
        self.settings_manager.toggle_bookmark(view.title() or url_str, url_str)
        if self.settings_manager.last_error:
            self.show_toast(self.settings_manager.last_error)
        self._update_bookmark_star()
        if self._sidebar_open and self._sidebar_tab == "bookmarks":
            self._populate_sidebar()

    def _adjust_zoom(self, delta: float) -> None:
        view = self.active_view()
        if view is None:
            return
        new_zoom = max(0.3, min(3.0, round(view.zoomFactor() + delta, 2)))
        view.setZoomFactor(new_zoom)
        self._update_zoom_badge(view)

    def _reset_zoom(self) -> None:
        view = self.active_view()
        if view is None:
            return
        view.setZoomFactor(1.0)
        self._update_zoom_badge(view)

    def _update_zoom_badge(self, view: BrowserView) -> None:
        pct = round(view.zoomFactor() * 100)
        if pct == 100:
            self.zoom_badge_action.setVisible(False)
        else:
            self.zoom_badge.setText(f"{pct}%")
            self.zoom_badge_action.setVisible(True)

    def _refresh_stats_ui(self, force: bool = False) -> None:
        if not hasattr(self, "shield_btn"):
            return
        page_total = self._current_page_stats().total
        signature = (
            page_total,
            self.session_policy.blocked_count,
            self.session_policy.https_upgraded_count,
            self._current_site_host(),
            self.blocking_paused_for_current_site(),
            bool(self.settings_manager.get("adblock_enabled")),
            self.settings_manager.get("blocking_mode"),
            self._sidebar_open,
            self._sidebar_tab,
            bool(self.settings_manager.get("video_compatibility_enabled")),
            tuple(sorted(self.session_policy.video_force_blocking_sites)),
        )
        if not force and signature == getattr(self, "_stats_signature", None):
            return
        self._stats_signature = signature
        self.shield_btn.setText(f" {page_total}")
        self.shield_btn.setToolTip(
            f"Privacy Shield — {page_total} blocked on this page, "
            f"{self.session_policy.blocked_count} this session. "
            "Click for details and per-site pause."
        )
        # Live start-page pills (ints only into JS, no injection surface).
        blocked = int(self.session_policy.blocked_count)
        https = int(self.session_policy.https_upgraded_count)
        script = (
            "var b=document.getElementById('ark-pill-blocked');"
            f"if(b)b.textContent='{blocked} blocked requests';"
            "var h=document.getElementById('ark-pill-https');"
            f"if(h)h.textContent='{https} HTTPS upgrades';"
        )
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if view is not None and getattr(view, "_ark_start_page", False):
                view.page().runJavaScript(script)
        if self._sidebar_open and self._sidebar_tab == "privacy":
            self._populate_sidebar()

    # -- Navigation actions --------------------------------------------------

    def _navigate_from_omnibox(self) -> None:
        text = self.omnibox.text().strip()
        if not text:
            return
        view = self.active_view() or self.add_tab(focus=True)
        if text in (NEW_TAB_URL, "arkbrowse:newtab"):
            self._show_start_page(view)
            return
        if text in ("arkbrowse://diagnostics", "arkbrowse:diagnostics"):
            self.open_diagnostics()
            return
        url = build_navigation_url(text, self.settings_manager.get("default_search_engine"))
        target = self.prepare_http_navigation(url)
        if target is not None:
            view.setUrl(target)

    def _reload_current(self) -> None:
        view = self.active_view()
        if view is None:
            return
        if bool(view.property("ark_loading")):
            view.stop()
        else:
            view.reload()

    def _go_home(self) -> None:
        view = self.active_view() or self.add_tab(focus=True)
        homepage = self.settings_manager.get("homepage_url")
        if homepage in (NEW_TAB_URL, "arkbrowse:newtab", "", None) or not validate_stored_url(
            homepage, allow_new_tab=True
        ):
            self._show_start_page(view)
        else:
            target = self.prepare_http_navigation(QUrl(homepage))
            if target is not None:
                view.setUrl(target)

    def _focus_omnibox(self) -> None:
        if self._active_pane == "split" and not self.split_panel.isHidden():
            self.split_omnibox.setFocus()
            self.split_omnibox.selectAll()
            return
        self.omnibox.setFocus()
        self.omnibox.selectAll()

    # -- Settings / theming --------------------------------------------------

    def apply_theme(self) -> None:
        theme_name = self.settings_manager.get("theme_name")
        palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["Obsidian Dark"])
        self.setStyleSheet(build_stylesheet(palette, incognito=self.incognito))
        self._refresh_toolbar_icons()
        apply_windows_titlebar_theme(self, dark=True)  # all themes are dark

        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            # Only start pages refresh; an open diagnostics tab must
            # not be clobbered by a theme change.
            if view is not None and getattr(view, "_ark_start_page", False):
                self._show_start_page(view)
        if hasattr(self, "split_view") and getattr(
            self.split_view, "_ark_start_page", False
        ):
            self._show_start_page(self.split_view)

    def _refresh_toolbar_icons(self) -> None:
        theme_name = self.settings_manager.get("theme_name")
        palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["Obsidian Dark"])
        color = palette["text"]
        accent = palette["accent"]

        self._icon_reload = make_svg_icon("reload", color)
        self._icon_stop = make_svg_icon("stop", color)
        self._icon_home = make_svg_icon("home", color)
        self._icon_lock_closed = make_svg_icon("lock_closed", palette.get("success", accent))
        self._icon_lock_open = make_svg_icon("lock_open", palette.get("danger", color))
        self._icon_window = make_svg_icon("window", color)
        self._icon_star = make_svg_icon("star", color)
        self._icon_star_filled = make_svg_icon("star_filled", BRAND_RED)

        self.back_action.setIcon(make_svg_icon("back", color))
        self.forward_action.setIcon(make_svg_icon("forward", color))
        self.reload_action.setIcon(self._icon_reload)
        self.home_action.setIcon(self._icon_home)
        self.new_window_action.setIcon(self._icon_window)
        self.incognito_action.setIcon(make_svg_icon("incognito", color))
        self.settings_action.setIcon(make_svg_icon("settings", color))
        self.sidebar_action.setIcon(make_svg_icon("sidebar", color))
        self.devtools_action.setIcon(make_svg_icon("devtools", color))
        self.cmd_action.setIcon(make_svg_icon("command", color))
        self.shield_btn.setIcon(make_svg_icon("shield", BRAND_RED, 16))
        # Direct stylesheet: object-name QSS radius does not render on
        # this toolbar button under Qt; direct style does (verified).
        self.shield_btn.setStyleSheet(
            f"QToolButton {{ background-color: {palette['elevated']};"
            f" border: 1px solid {palette['border']}; border-radius: 14px;"
            f" padding: 4px 11px; font-size: 9pt; font-weight: 600;"
            f" color: {palette['text']}; }}"
            f"QToolButton:hover {{ border-color: {BRAND_RED};"
            f" background-color: {palette.get('hover', palette['elevated'])}; }}"
        )
        self.find_prev_btn.setIcon(make_svg_icon("up", color, 16))
        self.find_next_btn.setIcon(make_svg_icon("down", color, 16))
        self.find_close_btn.setIcon(make_svg_icon("close", color, 16))
        self.sb_close_btn.setIcon(make_svg_icon("close", color, 16))
        self.new_tab_btn.setIcon(make_svg_icon("plus", color, 16))
        self.reader_action.setIcon(make_svg_icon("reader", color))
        self.split_action.setIcon(make_svg_icon("split", color))
        self.screenshot_action.setIcon(make_svg_icon("camera", color))
        self.split_back_btn.setIcon(make_svg_icon("back", color, 15))
        self.split_fwd_btn.setIcon(make_svg_icon("forward", color, 15))
        self.split_reload_btn.setIcon(make_svg_icon("reload", color, 15))
        self.split_close_btn.setIcon(make_svg_icon("close", color, 15))

        for i in range(self.tabs.count()):
            v = self.tabs.widget(i)
            if v is not None:
                self._apply_tab_button_icons(v)

        self._update_bookmark_star()

        view = self.active_view()
        if view is not None:
            self._update_security_icon(view.url())
            self._update_reload_action(view)

    def _update_reload_action(self, view: BrowserView | None = None) -> None:
        view = view or self.active_view()
        if view is not None and bool(view.property("ark_loading")):
            self.reload_action.setIcon(self._icon_stop)
            self.reload_action.setToolTip("Stop")
        else:
            self.reload_action.setIcon(self._icon_reload)
            self.reload_action.setToolTip("Reload (Ctrl+R)")

    # -- Phase 3: suggestions, preconnect, diagnostics, idle tabs -------
    def _refresh_omnibox_suggestions(self) -> None:
        if not hasattr(self, "_omnibox_model"):
            return
        suggestions: list[str] = []
        for bm in self.settings_manager.get_bookmarks():
            url = bm.get("url", "")
            if url and url not in suggestions:
                suggestions.append(url)
        for url in self._session_history:
            if url not in suggestions:
                suggestions.append(url)
        self._omnibox_model.setStringList(suggestions[:300])

    def _on_omnibox_text_changed(self, text: str) -> None:
        """Preconnect only to what the user is typing (intent), never
        to page links. Warming DNS/TLS for the typed host or the
        search engine makes Enter feel instant."""
        text = text.strip()
        if len(text) < 4 or " " in text:
            return
        # Debounce: remember intent, warm once typing pauses.
        self._preconnect_pending = text
        self._preconnect_timer.start()
        return

    def _do_preconnect(self) -> None:
        text = self._preconnect_pending.strip()
        if len(text) < 4 or " " in text:
            return
        candidate = build_navigation_url(
            text, self.settings_manager.get("default_search_engine")
        )
        host = candidate.host().lower()
        if not host or host in self._preconnected_hosts:
            return
        view = self.active_view()
        if view is None or not getattr(view, "_ark_start_page", False):
            # Injecting a preconnect <link> into a web page leaks the
            # typed destination to that page's scripts (MutationObserver).
            # Only our own start page may receive it.
            return
        self._preconnected_hosts.add(host)
        origin = f"{candidate.scheme()}://{host}"
        view.page().runJavaScript(
            "var l=document.createElement('link');l.rel='preconnect';"
            f"l.href={origin!r};document.head.appendChild(l);"
        )

    def open_diagnostics(self) -> None:
        """Open diagnostics; never let it take the app down.

        Owner crash report 2026-12-30 (Windows): clicking diagnostics
        exited arkBrowse. The Settings route now defers past the
        modal dialog, Widevine probing is button-initiated, and any
        Python-side failure here is caught, logged and toasted.
        """
        try:
            theme_name = self.settings_manager.get("theme_name")
            palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["Obsidian Dark"])
            extra = {
                "remember_me_active_this_session": self._active_remember_me,
                "hardware_video_active_this_session": self._active_hardware_video,
                "blocked_session_total": self.session_policy.blocked_count,
                "allowed_media_requests": getattr(self.session_policy, "allowed_media_count", 0),
                "allowed_service_worker_requests": getattr(self.session_policy, "allowed_service_worker_count", 0),
                "allowed_never_block_requests": getattr(self.session_policy, "allowed_never_block_count", 0),
                "allowed_video_compat_requests": getattr(self.session_policy, "allowed_video_compat_count", 0),
                "allowed_video_pause_requests": getattr(self.session_policy, "allowed_video_pause_count", 0),
                "video_compatibility_enabled": bool(self.settings_manager.get("video_compatibility_enabled")),
                "diagnostic_log_path": self.diagnostic_logger.path if self.diagnostic_logger.enabled else "(logging off)",
                "diagnostic_log_tail": "(excluded: log lines name visited hosts; share the log file only if you choose)",
            }
            info = collect_diagnostics(
                self.settings_manager, incognito=self.incognito, extra=extra
            )
            view = self.add_tab(focus=True)
            view._ark_start_page = False
            view._ark_diagnostics = True
            view.setHtml(
                build_diagnostics_html(info, palette), QUrl("arkbrowse://diagnostics")
            )
            self.diagnostic_logger.log("diagnostics_opened")
        except Exception as exc:  # diagnostics must never crash the app
            self.diagnostic_logger.log("diagnostics_failed", error=str(exc))
            self.show_toast(f"Diagnostics could not open: {exc}")

    def open_current_in_default_browser(self) -> None:
        """Legitimate handoff when a site restricts embedded clients."""
        view = self.active_view()
        url = view.url() if view is not None else QUrl()
        if url.scheme().lower() in ("http", "https") and url.host():
            QDesktopServices.openUrl(url)
            self.show_toast("Opened in your default browser")
        else:
            self.show_toast("Only web pages can open in the default browser")

    def clear_browsing_data(self) -> bool:
        """Clear cookies/cache/history/permissions. True on success."""
        ok = True
        try:
            self.profile.cookieStore().deleteAllCookies()
        except Exception:
            ok = False
        try:
            self.profile.clearHttpCache()
        except Exception:
            ok = False
        self._session_history.clear()
        self._closed_tabs.clear()
        self.session_policy.permission_decisions.clear()
        self._refresh_omnibox_suggestions()
        self.show_toast(
            "Cookies and cache cleared" if ok
            else "Some data could not be cleared"
        )
        return ok

    def _note_tab_active(self, view) -> None:
        import time as _time

        self._tab_last_active[id(view)] = _time.monotonic()

    def _discard_idle_tabs(self, idle_after_seconds: float = 900.0) -> int:
        """Discard background tabs idle >15 min (never current,
        audible, split, start-page or loading tabs). Returns count."""
        import time as _time

        now = _time.monotonic()
        discarded = 0
        current = self.current_view()
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if view is None or view is current:
                continue
            if getattr(view, "_ark_start_page", False):
                continue
            if bool(view.property("ark_loading")):
                continue
            last = self._tab_last_active.get(id(view))
            if last is None:
                self._tab_last_active[id(view)] = now
                continue
            if now - last < idle_after_seconds:
                continue
            if id(view) in self._audible_view_ids:
                continue
            if is_video_site(view.url().host()):
                continue
            try:
                if view.page().recentlyAudible():
                    continue
                view.page().setLifecycleState(
                    QWebEnginePage.LifecycleState.LifecycleStateDiscarded
                )
                discarded += 1
            except Exception:
                continue
        return discarded

    def _open_settings(self) -> None:
        dialog = SettingsDialog(
            self.settings_manager, on_apply=self._on_settings_applied, parent=self,
            on_clear_data=self.clear_browsing_data, on_diagnostics=self.open_diagnostics,
            active_state={
                "remember_me_active": self._active_remember_me,
                "hardware_video_active": self._active_hardware_video,
            },
            incognito=self.incognito,
        )
        dialog.exec()

    def _on_settings_applied(self) -> None:
        app = QApplication.instance()
        for widget in app.topLevelWidgets():
            if isinstance(widget, BrowserWindow):
                apply_profile_settings(widget.profile, widget.settings_manager, incognito=widget.incognito)
                widget.apply_theme()

    def _open_incognito_window(self, url: QUrl | None = None) -> None:
        window = BrowserWindow(self.settings_manager, incognito=True, initial_url=url)
        app = QApplication.instance()
        app.arkbrowse_windows.append(window)
        window.show()

    def _open_new_window(self) -> None:
        if self.incognito:
            # A normal window must get the shared normal profile/policy,
            # never this incognito window's profile or session policy.
            window = BrowserWindow(self.settings_manager, incognito=False)
        else:
            window = BrowserWindow(
                self.settings_manager,
                incognito=False,
                profile=self.profile,
                session_policy=self.session_policy,
            )
        app = QApplication.instance()
        app.arkbrowse_windows.append(window)
        window.show()

    def prepare_http_navigation(
        self, url: QUrl, form_submitted: bool = False
    ) -> QUrl | None:
        """Gate a main-frame http:// navigation.

        Local/LAN hosts and session-approved hosts pass. Otherwise the
        user chooses HTTPS (GET only, standard port only — upgrading a
        form submission would drop its data, and upgrading a custom
        port usually breaks the service), continue over HTTP for this
        session, or cancel.
        """
        if (
            url.scheme().lower() != "http"
            or not url.host()
            or is_local_or_lan_host(url.host())
            or self.session_policy.allows_http(url)
        ):
            return url

        can_upgrade = not form_submitted and url.port() in (-1, 80)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Insecure HTTP connection")
        box.setText("This website is using an unencrypted HTTP connection.")

        if self.settings_manager.get("force_https_enabled") and can_upgrade:
            box.setInformativeText(
                "HTTPS is safer. Use HTTPS if the site supports it, or continue "
                "over HTTP only if you trust this site."
            )
            use_https = box.addButton("Use HTTPS", QMessageBox.ButtonRole.AcceptRole)
            continue_http = box.addButton("Continue over HTTP", QMessageBox.ButtonRole.DestructiveRole)
            box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(use_https)
            box.exec()
            if box.clickedButton() is use_https:
                upgraded = QUrl(url)
                upgraded.setScheme("https")
                if upgraded.port() == 80:
                    upgraded.setPort(-1)
                self.session_policy.record_https_upgrade()
                return upgraded
            if box.clickedButton() is continue_http:
                self.session_policy.allow_http(url)
                return url
            return None

        if form_submitted:
            box.setInformativeText(
                "You are about to submit a form over HTTP, so the data would "
                "be sent unencrypted. arkBrowse will not silently re-send it "
                "over HTTPS because that would lose the form data. Continue "
                "only if you trust this site."
            )
        elif url.port() not in (-1, 80):
            box.setInformativeText(
                f"This site uses custom port {url.port()}, so arkBrowse will "
                "not guess an HTTPS address for it. Continue over HTTP only "
                "if you trust this site."
            )
        else:
            box.setInformativeText(
                "This connection is not secure. Continue only if you understand "
                "that traffic can be intercepted."
            )
        continue_http = box.addButton("Continue over HTTP", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(box.buttons()[-1])
        box.exec()
        if box.clickedButton() is continue_http:
            self.session_policy.allow_http(url)
            return url
        return None

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # Title-bar theming must run after the native window exists;
        # applying it before show left a white bar on Windows.
        apply_windows_titlebar_theme(self, dark=True)  # all themes are dark

    def closeEvent(self, event) -> None:  # noqa: N802
        self._stats_timer.stop()
        self.close_devtools()
        if self._devtools_panel is not None:
            self._devtools_panel.deleteLater()
            self._devtools_panel = None
            self._devtools_view = None
        if hasattr(self, "split_view") and self.split_view is not None:
            sp_page = self.split_view.page()
            if sp_page is not None:
                sp_page.deleteLater()
            self.split_view.deleteLater()
        while self.tabs.count():
            view = self.tabs.widget(0)
            self.tabs.removeTab(0)
            if view is not None:
                page = view.page()
                if page is not None:
                    page.deleteLater()
                view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        app = QApplication.instance()
        if app is not None and hasattr(app, "arkbrowse_windows") and self in app.arkbrowse_windows:
            app.arkbrowse_windows.remove(self)
        if self.incognito and app is not None:
            # Incognito download records die with the last incognito
            # window; they must not survive into the next one.
            if not any(getattr(w, "incognito", False) for w in getattr(app, "arkbrowse_windows", [])):
                downloads_list(True).clear()

        super().closeEvent(event)
