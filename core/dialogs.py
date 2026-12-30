"""Dialog windows for arkBrowse."""

from __future__ import annotations

import os

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPainter, QPainterPath, QPixmap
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


class SettingsDialog(QDialog):
    def __init__(self, settings_manager: SettingsManager, on_apply, parent=None, on_clear_data=None, on_diagnostics=None):
        super().__init__(parent)
        self.settings_manager = settings_manager
        self.on_apply = on_apply
        self._on_clear_data = on_clear_data
        self._on_diagnostics = on_diagnostics

        self.setWindowTitle(f"{APP_NAME} Settings")
        self.setMinimumSize(500, 560)
        self.resize(540, 700)
        icon_path = resource_path("icon_512.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        theme_name = settings_manager.get("theme_name")
        apply_windows_titlebar_theme(self, dark=(theme_name != "Classic Light"))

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
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(14)

        # Appearance
        card, card_layout = _card("Appearance")
        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.theme_combo = QComboBox()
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
        self.search_combo = QComboBox()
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
        self.blocking_mode_combo = QComboBox()
        self.blocking_mode_combo.addItem("Standard — ads and trackers", "standard")
        self.blocking_mode_combo.addItem(
            "Strict — also social widgets, chat and consent tools", "strict"
        )
        current_mode = settings_manager.get("blocking_mode") or "standard"
        self.blocking_mode_combo.setCurrentIndex(1 if current_mode == "strict" else 0)
        mode_form.addRow("Blocking mode", self.blocking_mode_combo)
        card_layout.addLayout(mode_form)
        allowlist_label = QLabel(
            "Sites where blocking is paused (remembered). "
            "Pause a site from the Privacy Shield panel."
        )
        allowlist_label.setWordWrap(True)
        allowlist_label.setObjectName("HintLabel")
        card_layout.addWidget(allowlist_label)
        self.allowlist_widget = QListWidget()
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
        self.javascript_check = QCheckBox("Allow JavaScript (required by most modern sites)")
        self.javascript_check.setChecked(bool(settings_manager.get("javascript_enabled")))
        card_layout.addWidget(self.javascript_check)
        self.autoplay_check = QCheckBox("Require a click before media can autoplay")
        self.autoplay_check.setChecked(
            bool(settings_manager.get("autoplay_requires_user_gesture"))
        )
        card_layout.addWidget(self.autoplay_check)
        self.remember_check = QCheckBox(
            "Remember me — keep cookies and cache between restarts "
            "(faster, fewer captchas; normal windows only, restart to apply)"
        )
        self.remember_check.setChecked(
            bool(settings_manager.get("remember_me_enabled"))
        )
        card_layout.addWidget(self.remember_check)
        self.hardware_video_check = QCheckBox(
            "Hardware video acceleration (restart arkBrowse to apply; "
            "turn off if videos stop or stutter)"
        )
        self.hardware_video_check.setChecked(
            bool(settings_manager.get("hardware_video_acceleration"))
        )
        card_layout.addWidget(self.hardware_video_check)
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

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        save_btn.setObjectName("PrimaryButton")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    def _remove_allowlisted_site(self) -> None:
        row = self.allowlist_widget.currentRow()
        if row >= 0:
            self.allowlist_widget.takeItem(row)

    def _clear_data(self) -> None:
        if callable(self._on_clear_data):
            self._on_clear_data()
            QMessageBox.information(
                self, "Cleared", "Cookies and cache were cleared."
            )

    def _open_diagnostics(self) -> None:
        if callable(self._on_diagnostics):
            self.reject()
            self._on_diagnostics()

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
        if not self.settings_manager.save():
            QMessageBox.critical(
                self,
                "Settings not saved",
                self.settings_manager.last_error
                or "arkBrowse could not save your settings.",
            )
            return

        self.on_apply()
        self.accept()
