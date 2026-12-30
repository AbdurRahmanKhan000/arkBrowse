"""Dialog windows for arkBrowse."""

from __future__ import annotations

import os

from PyQt6.QtCore import QCoreApplication, QEvent, QPointF, Qt, QTimer
from PyQt6.QtGui import QIcon, QPainter, QPainterPath, QPixmap, QWheelEvent
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .config import (
    APP_NAME,
    APP_VERSION,
    NEW_TAB_URL,
    SEARCH_ENGINES,
    THEME_PALETTES,
    resource_path,
)
from .settings import SettingsManager
from .styles import apply_windows_titlebar_theme
from .urltools import classify_omnibox_text, validate_stored_url


def _card(title: str) -> tuple[QFrame, QVBoxLayout]:
    """macOS-Settings-like grouped card with a quiet section label."""
    frame = QFrame()
    frame.setObjectName("SettingsCard")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 14, 18, 16)
    layout.setSpacing(10)
    label = QLabel(title)
    label.setObjectName("SectionTitle")
    layout.addWidget(label)
    return frame, layout


def _forward_wheel_to_scroll_area(widget, event) -> None:
    """Send a wheel event to the enclosing scroll area's viewport.

    Owner report 2026-12-30: scrolling Settings with the cursor over
    a card changed the option under the cursor instead of scrolling.
    Explicit forwarding (not just ignore()) so it works regardless
    of Qt's propagation path; keyboard control is unaffected.
    """
    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, QScrollArea):
            viewport = parent.viewport()
            # Rebuild the event in viewport coordinates: forwarding
            # the original (widget-local position) is dropped by
            # some scroll-area children.
            forwarded = QWheelEvent(
                QPointF(viewport.rect().center()),
                event.globalPosition(),
                event.pixelDelta(),
                event.angleDelta(),
                event.buttons(),
                event.modifiers(),
                event.phase(),
                event.inverted(),
            )
            QCoreApplication.sendEvent(viewport, forwarded)
            event.accept()
            return
        parent = parent.parentWidget()
    event.ignore()


class _WheelSafeComboBox(QComboBox):
    """Combo that never changes value on mouse wheel."""

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt API)
        _forward_wheel_to_scroll_area(self, event)


class _WheelSafeListWidget(QListWidget):
    """List that forwards wheel to the Settings page scroll.

    Wheel events land on the list's viewport child, not the list
    itself, so filter the viewport too.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.viewport().installEventFilter(self)

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt API)
        _forward_wheel_to_scroll_area(self, event)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 (Qt API)
        if obj is self.viewport() and event.type() == QEvent.Type.Wheel:
            _forward_wheel_to_scroll_area(self, event)
            return True
        return super().eventFilter(obj, event)


class SettingsDialog(QDialog):
    def __init__(self, settings_manager: SettingsManager, on_apply, parent=None, on_clear_data=None, on_diagnostics=None, active_state=None, incognito=False):
        super().__init__(parent)
        self.settings_manager = settings_manager
        self.on_apply = on_apply
        self._on_clear_data = on_clear_data
        self._on_diagnostics = on_diagnostics
        # What this running process actually applied at startup, so
        # restart-only settings can say "saved, restart to apply"
        # instead of looking already active.
        self.active_state = dict(active_state or {})
        self.incognito = incognito
        self._initial_remember = bool(settings_manager.get("remember_me_enabled"))
        self._initial_hardware = bool(settings_manager.get("hardware_video_acceleration"))

        self.setWindowTitle(f"{APP_NAME} Settings")
        self.setMinimumSize(560, 560)
        self.resize(620, 720)
        icon_path = resource_path("icon_512.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        apply_windows_titlebar_theme(self, dark=True)  # all themes are dark

        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 20, 22, 18)
        outer.setSpacing(14)

        # Header: red shield logo + title, like an Apple settings sheet.
        header = QHBoxLayout()
        header.setSpacing(14)
        logo = QLabel()
        logo.setObjectName("SettingsLogo")
        if os.path.exists(icon_path):
            pixmap = QPixmap(icon_path).scaled(
                52, 52,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            rounded = QPixmap(pixmap.size())
            rounded.fill(Qt.GlobalColor.transparent)
            painter = QPainter(rounded)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, 52, 52, 13, 13)
            painter.setClipPath(path)
            painter.drawPixmap(0, 0, pixmap)
            painter.end()
            logo.setPixmap(rounded)
        logo.setFixedSize(52, 52)
        header.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel(f"{APP_NAME} Settings")
        title.setObjectName("SettingsTitle")
        subtitle = QLabel("Privacy-first browsing, memory-only by design")
        subtitle.setObjectName("SettingsSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        outer.addLayout(header)

        scroll = QScrollArea()
        scroll.setObjectName("SettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        # Owner screenshot 2026-12-30: long checkbox labels were
        # clipped at the right edge. No horizontal scrolling; labels
        # are short with wrapped hints below them instead.
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(14)

        # Appearance
        card, card_layout = _card("Appearance")
        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.theme_combo = _WheelSafeComboBox()
        self.theme_combo.addItems(list(THEME_PALETTES.keys()))
        self.theme_combo.setCurrentText(settings_manager.get("theme_name"))
        form.addRow("Colour theme", self.theme_combo)
        card_layout.addLayout(form)
        layout.addWidget(card)

        # Browsing
        card, card_layout = _card("Browsing")
        form2 = QFormLayout()
        form2.setSpacing(10)
        self.startpage_check = QCheckBox("Use the arkBrowse start page as my homepage")
        homepage_is_startpage = settings_manager.get("homepage_url") in (NEW_TAB_URL, "arkbrowse:newtab", "")
        self.startpage_check.setChecked(homepage_is_startpage)
        form2.addRow("", self.startpage_check)
        self.homepage_edit = QLineEdit(
            "" if homepage_is_startpage else settings_manager.get("homepage_url")
        )
        self.homepage_edit.setPlaceholderText("https://example.com")
        self.homepage_edit.setEnabled(not homepage_is_startpage)
        self.startpage_check.toggled.connect(lambda checked: self.homepage_edit.setEnabled(not checked))
        form2.addRow("Custom homepage", self.homepage_edit)
        self.search_combo = _WheelSafeComboBox()
        self.search_combo.addItems(list(SEARCH_ENGINES.keys()))
        self.search_combo.setCurrentText(settings_manager.get("default_search_engine"))
        form2.addRow("Search engine", self.search_combo)
        card_layout.addLayout(form2)
        layout.addWidget(card)

        # Security & privacy / blocking
        card, card_layout = _card("Security & Privacy")
        self.adblock_check = QCheckBox("Block ads && known trackers")
        self.adblock_check.setChecked(bool(settings_manager.get("adblock_enabled")))
        card_layout.addWidget(self.adblock_check)
        mode_form = QFormLayout()
        mode_form.setSpacing(10)
        self.blocking_mode_combo = _WheelSafeComboBox()
        self.blocking_mode_combo.addItem("Standard — ads and trackers", "standard")
        self.blocking_mode_combo.addItem(
            "Strict — also social widgets, chat and consent tools", "strict"
        )
        current_mode = settings_manager.get("blocking_mode") or "standard"
        self.blocking_mode_combo.setCurrentIndex(1 if current_mode == "strict" else 0)
        mode_form.addRow("Blocking mode", self.blocking_mode_combo)
        card_layout.addLayout(mode_form)
        self.strict_warning_label = QLabel(
            "Strict can break video sites and chat/consent tools. "
            "Standard is recommended for everyday browsing."
        )
        self.strict_warning_label.setWordWrap(True)
        self.strict_warning_label.setObjectName("HintLabel")
        self.strict_warning_label.setVisible(current_mode == "strict")
        self.blocking_mode_combo.currentIndexChanged.connect(
            lambda _i: self.strict_warning_label.setVisible(
                self.blocking_mode_combo.currentData() == "strict"
            )
        )
        card_layout.addWidget(self.strict_warning_label)
        self.video_compat_check = QCheckBox("Video compatibility (recommended)")
        self.video_compat_check.setChecked(
            bool(settings_manager.get("video_compatibility_enabled"))
        )
        card_layout.addWidget(self.video_compat_check)
        video_hint = QLabel(
            "On recognised video sites (YouTube and similar), blocking "
            "pauses automatically so playback does not stop. The "
            "Privacy Shield shows this honestly and lets you block "
            "trackers there anyway with one tap."
        )
        video_hint.setWordWrap(True)
        video_hint.setObjectName("HintLabel")
        card_layout.addWidget(video_hint)
        allowlist_label = QLabel(
            "Sites where blocking is paused (remembered). "
            "Pause a site from the Privacy Shield panel."
        )
        allowlist_label.setWordWrap(True)
        allowlist_label.setObjectName("HintLabel")
        card_layout.addWidget(allowlist_label)
        self.allowlist_widget = _WheelSafeListWidget()
        self.allowlist_widget.setObjectName("AllowlistWidget")
        self.allowlist_widget.setMaximumHeight(96)
        for site in settings_manager.blocking_allowlist():
            self.allowlist_widget.addItem(site)
        card_layout.addWidget(self.allowlist_widget)
        allowlist_row = QHBoxLayout()
        self.allowlist_remove_btn = QPushButton("Remove selected site")
        self.allowlist_remove_btn.clicked.connect(self._remove_allowlisted_site)
        allowlist_row.addWidget(self.allowlist_remove_btn)
        allowlist_row.addStretch(1)
        card_layout.addLayout(allowlist_row)
        self.https_check = QCheckBox("Force-upgrade http:// links to https://")
        self.https_check.setChecked(bool(settings_manager.get("force_https_enabled")))
        card_layout.addWidget(self.https_check)
        layout.addWidget(card)

        # Privacy & compatibility
        card, card_layout = _card("Privacy & Compatibility")
        self.javascript_check = QCheckBox("Allow JavaScript")
        self.javascript_check.setChecked(bool(settings_manager.get("javascript_enabled")))
        card_layout.addWidget(self.javascript_check)
        self.autoplay_check = QCheckBox("Require a click before media can autoplay")
        self.autoplay_check.setChecked(
            bool(settings_manager.get("autoplay_requires_user_gesture"))
        )
        card_layout.addWidget(self.autoplay_check)
        self.remember_check = QCheckBox("Remember me")
        remember_hint = QLabel(
            "Keep cookies and cache between restarts (faster, fewer "
            "captchas). Normal windows only; restart arkBrowse to apply."
        )
        remember_hint.setWordWrap(True)
        remember_hint.setObjectName("HintLabel")
        self.remember_check.setChecked(
            bool(settings_manager.get("remember_me_enabled"))
        )
        card_layout.addWidget(self.remember_check)
        card_layout.addWidget(remember_hint)
        self.hardware_video_check = QCheckBox("Hardware video acceleration")
        hardware_hint = QLabel(
            "Restart arkBrowse to apply. Turn off if videos stop or stutter."
        )
        hardware_hint.setWordWrap(True)
        hardware_hint.setObjectName("HintLabel")
        self.hardware_video_check.setChecked(
            bool(settings_manager.get("hardware_video_acceleration"))
        )
        card_layout.addWidget(self.hardware_video_check)
        card_layout.addWidget(hardware_hint)
        self.diagnostic_logging_check = QCheckBox("Diagnostic log (for troubleshooting)")
        self.diagnostic_logging_check.setChecked(
            bool(settings_manager.get("diagnostic_logging_enabled"))
        )
        card_layout.addWidget(self.diagnostic_logging_check)
        logging_hint = QLabel(
            "Off by default. When on, sanitised load/console/media events "
            "are appended to diagnostics.log beside your settings. "
            "No page content, cookies or full URLs; never uploaded."
        )
        logging_hint.setWordWrap(True)
        logging_hint.setObjectName("HintLabel")
        card_layout.addWidget(logging_hint)
        self.restart_status_label = QLabel(self._restart_status_text())
        self.restart_status_label.setWordWrap(True)
        self.restart_status_label.setObjectName("HintLabel")
        card_layout.addWidget(self.restart_status_label)
        action_row = QHBoxLayout()
        self.clear_data_btn = QPushButton("Clear cookies and cache")
        self.clear_data_btn.clicked.connect(self._clear_data)
        action_row.addWidget(self.clear_data_btn)
        self.diagnostics_btn = QPushButton("Open diagnostics")
        self.diagnostics_btn.clicked.connect(self._open_diagnostics)
        action_row.addWidget(self.diagnostics_btn)
        action_row.addStretch(1)
        card_layout.addLayout(action_row)
        privacy_note = QLabel(
            "With Remember me off, history, cookies, cache and form "
            "data are memory-only and discarded when arkBrowse closes. "
            "With it on, cookies/cache are kept in your arkBrowse "
            "profile folder so sites load faster and challenge you "
            "less. Incognito is always memory-only. Downloads are "
            "saved where you choose."
        )
        privacy_note.setWordWrap(True)
        privacy_note.setObjectName("HintLabel")
        card_layout.addWidget(privacy_note)
        layout.addWidget(card)

        # About
        card, card_layout = _card("About")
        about = QLabel(
            f"{APP_NAME} {APP_VERSION} — the first project of the "
            "ARK Ecosystem.\nFast, privacy-first browsing with "
            "memory-only profiles, HTTPS warnings and tracker blocking."
        )
        about.setObjectName("AboutLabel")
        about.setWordWrap(True)
        card_layout.addWidget(about)
        layout.addWidget(card)
        layout.addStretch(1)

        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        if self.incognito:
            # Persisted-state controls are read-only from incognito:
            # the remembered allowlist and Remember-me belong to
            # normal windows.
            self.allowlist_remove_btn.setEnabled(False)
            self.remember_check.setEnabled(False)
            self.allowlist_widget.setEnabled(False)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        save_btn.setObjectName("PrimaryButton")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    def _restart_status_text(self) -> str:
        saved_remember = bool(self.settings_manager.get("remember_me_enabled"))
        saved_hardware = bool(self.settings_manager.get("hardware_video_acceleration"))
        active_remember = self.active_state.get("remember_me_active", saved_remember)
        active_hardware = self.active_state.get("hardware_video_active", saved_hardware)
        pending = []
        if bool(active_remember) != saved_remember:
            pending.append("Remember me")
        if bool(active_hardware) != saved_hardware:
            pending.append("Hardware video acceleration")
        if pending:
            return (
                "Saved but not active yet: " + ", ".join(pending)
                + ". Restart arkBrowse to apply."
            )
        return "Restart-only settings shown above match this running session."

    def _remove_allowlisted_site(self) -> None:
        row = self.allowlist_widget.currentRow()
        if row >= 0:
            self.allowlist_widget.takeItem(row)

    def _clear_data(self) -> None:
        if callable(self._on_clear_data):
            if self._on_clear_data():
                QMessageBox.information(
                    self, "Cleared", "Cookies and cache were cleared."
                )
            else:
                QMessageBox.warning(
                    self, "Not fully cleared",
                    "Some cookies or cache could not be cleared.",
                )

    def _open_diagnostics(self) -> None:
        # Owner crash report 2026-12-30: clicking this exited the app
        # on Windows. Never create a WebEngine tab from inside the
        # modal dialog's button handler: close the dialog first and
        # defer to the next event-loop turn, after exec() unwinds.
        if callable(self._on_diagnostics):
            callback = self._on_diagnostics
            self.reject()
            QTimer.singleShot(0, callback)

    def _save(self) -> None:
        if self.startpage_check.isChecked():
            homepage = NEW_TAB_URL
        else:
            homepage = self.homepage_edit.text().strip()
            if not homepage:
                homepage = NEW_TAB_URL
            else:
                classified = classify_omnibox_text(homepage)
                if classified is None or not validate_stored_url(classified):
                    QMessageBox.warning(
                        self,
                        "Invalid homepage",
                        "Enter a valid http:// or https:// address, "
                        "for example https://example.com or http://localhost:8000.",
                    )
                    return
                homepage = classified

        # Stage-then-save with rollback: mutating the shared manager
        # first made changes live before save, and a failed save (or
        # Cancel after it) never rolled them back.
        snapshot = self.settings_manager.snapshot()
        self.settings_manager.set("theme_name", self.theme_combo.currentText())
        self.settings_manager.set("homepage_url", homepage)
        self.settings_manager.set("default_search_engine", self.search_combo.currentText())
        self.settings_manager.set("adblock_enabled", self.adblock_check.isChecked())
        self.settings_manager.set(
            "blocking_mode", self.blocking_mode_combo.currentData()
        )
        self.settings_manager.set(
            "blocking_allowlist",
            sorted(
                self.allowlist_widget.item(i).text()
                for i in range(self.allowlist_widget.count())
            ),
        )
        self.settings_manager.set(
            "video_compatibility_enabled", self.video_compat_check.isChecked()
        )
        self.settings_manager.set("force_https_enabled", self.https_check.isChecked())
        self.settings_manager.set("javascript_enabled", self.javascript_check.isChecked())
        self.settings_manager.set(
            "autoplay_requires_user_gesture", self.autoplay_check.isChecked()
        )
        self.settings_manager.set(
            "remember_me_enabled", self.remember_check.isChecked()
        )
        self.settings_manager.set(
            "hardware_video_acceleration",
            self.hardware_video_check.isChecked(),
        )
        self.settings_manager.set(
            "diagnostic_logging_enabled",
            self.diagnostic_logging_check.isChecked(),
        )
        if not self.settings_manager.save():
            self.settings_manager.restore(snapshot)
            QMessageBox.critical(
                self,
                "Settings not saved",
                self.settings_manager.last_error
                or "arkBrowse could not save your settings.",
            )
            return

        restart_needed = (
            self.remember_check.isChecked() != self._initial_remember
            or self.hardware_video_check.isChecked() != self._initial_hardware
        )
        self.on_apply()
        self.accept()
        if restart_needed:
            QMessageBox.information(
                self.parent(),
                "Restart arkBrowse",
                "Remember me / hardware video acceleration were saved. "
                "Restart arkBrowse for them to take effect.",
            )
