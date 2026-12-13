from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Self

import requests
from configuration import AppPaths, ConfigManager
from enums import BackgroundType
from packaging.version import Version
from PySide6 import QtCore, QtGui, QtWidgets
from wallpaper import WindowsWallpaper

if TYPE_CHECKING:
    from collections.abc import Callable

    from soundwall import PauseStateManager

# VERSION = Version("5.0b2")
VERSION = Version("5.0b2")


class GitHubLink:
    BASE = "https://github.com/jac0-b/Soundwall"
    RELEASES = f"{BASE}/releases"
    LATEST_RELEASE = f"{BASE}/releases/latest"
    ISSUES = f"{BASE}/issues"
    WIKI_API_KEYS = f"{BASE}/wiki/Getting-API-Keys"
    LATEST_RELEASE_API = "https://api.github.com/repos/jac0-b/Soundwall/releases/latest"


class LinkLabel(QtWidgets.QLabel):
    def __init__(
        self,
        url: str,
        text: str,
        *args,  # noqa: ANN002
        **kwargs,  # noqa: ANN003
    ) -> None:
        super().__init__(f'<a href="{url}">{text}</a>', *args, **kwargs)
        self.setOpenExternalLinks(True)


def link_opener(url: str) -> Callable:
    return lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(url))


def suggest_update() -> Version | None:
    if not ConfigManager.settings["updates"]["check_for_updates"]:
        return None

    try:
        response = requests.get(GitHubLink.LATEST_RELEASE_API, timeout=1)
        latest_version: Version = Version(response.json()["tag_name"])
    except:  # noqa: E722
        return None

    # Only suggest updating to a pre-releases if the currently installed
    # version is also a pre-release
    if latest_version > VERSION and (
        not latest_version.is_prerelease or VERSION.is_prerelease
    ):
        return latest_version

    return None


class SystemTrayIcon(QtWidgets.QSystemTrayIcon):
    def __init__(
        self,
        icon: QtGui.QIcon,
        parent: QtWidgets.QWidget,
        signal: QtCore.Signal,
        pause_state_manager: PauseStateManager,
    ) -> None:
        super().__init__(icon, parent)
        self.setToolTip("Soundwall")
        self.context_menu = QtWidgets.QMenu(parent)
        self.signal = signal
        self.pause_state_manager = pause_state_manager

        if (
            QtWidgets.QApplication.styleHints().colorScheme()
            == QtCore.Qt.ColorScheme.Dark
        ):
            self.icon_color = "white"
        else:
            self.icon_color = "black"

        default_wallpaper_item = self.context_menu.addAction(
            self.get_icon("wallpaper.png"),
            "Set Default Wallpaper",
        )
        default_wallpaper_item.triggered.connect(self.set_default_wallpaper)

        self.context_menu.addSeparator()

        about_item = self.context_menu.addAction(
            self.get_icon("info.png"),
            "About",
        )
        about_item.triggered.connect(link_opener(GitHubLink.BASE))

        self.context_menu.addSeparator()

        settings_item = self.context_menu.addAction(
            self.get_icon("settings.png"),
            "Settings",
        )
        settings_item.triggered.connect(self.settings)
        self.settings_window = SettingsWindow(self)
        ConfigManager.init_widgets()

        self.messageClicked.connect(link_opener(GitHubLink.RELEASES))

        suggested_update = suggest_update()
        if suggested_update is not None:
            self.context_menu.addSeparator()

            release_item = self.context_menu.addAction(
                self.get_icon("update.png"),
                f"Update avaliable (v{suggested_update})",
            )
            release_item.triggered.connect(link_opener(GitHubLink.LATEST_RELEASE))

            self.showMessage("New update", f"Update v{suggested_update} available")

        self.context_menu.addSeparator()

        self.pause_item = self.context_menu.addAction(
            self.get_icon("pause.png"),
            "Pause",
        )
        self.pause_item.triggered.connect(self.toggle_pause)

        restart_item = self.context_menu.addAction(
            self.get_icon("restart.png"),
            "Restart",
        )
        restart_item.triggered.connect(self.exit(1))

        exit_item = self.context_menu.addAction(
            self.get_icon("close.png"),
            "Quit",
        )
        exit_item.triggered.connect(self.exit(0))

        self.setContextMenu(self.context_menu)
        self.activated.connect(self.clicked)

    def get_icon(self, name: str) -> QtGui.QIcon:
        assets_path: Path = AppPaths.PROJECT_ROOT / "assets" / "icons" / self.icon_color
        abs_path: Path = (assets_path / name).absolute()
        return QtGui.QIcon(str(abs_path))

    def clicked(self, reason: QtWidgets.QSystemTrayIcon.ActivationReason) -> None:
        # self.Trigger is left click
        if reason == self.ActivationReason.DoubleClick:
            self.toggle_pause()

    def settings(self) -> None:
        self.settings_window.show()
        self.settings_window.activateWindow()

    def toggle_pause(self) -> None:
        self.pause_state_manager.toggle_pause()

    @QtCore.Slot(str)
    def pause_state(self, state: str) -> None:
        options = {
            "disabled": {"text": "Continue", "icon": "play", "enabled": True},
            "enabled": {"text": "Pause", "icon": "pause", "enabled": True},
            "battery_saver": {
                "text": "Battery Saving",
                "icon": "battery_saver",
                "enabled": False,
            },
        }[state]

        icon_path = AppPaths.PROJECT_ROOT / "assets" / "icons"

        self.pause_item.setText(options["text"])
        self.pause_item.setIcon(
            QtGui.QIcon(
                str(
                    (icon_path / self.icon_color / f"{options['icon']}.png").absolute(),
                ),
            ),
        )
        self.pause_item.setEnabled(options["enabled"])

        self.setIcon(
            QtGui.QIcon(str((icon_path / f"{state}.png").absolute())),
        )

    def set_default_wallpaper(self) -> None:
        WindowsWallpaper.cache_current()
        self.showMessage("Saved", "Wallpaper saved as default")

    def exit(self, exit_code: int) -> Callable:
        def exit_function() -> None:
            try:
                WindowsWallpaper.set_default_wallpaper()
            except Exception as e:
                print(f"Error setting default wallpaper: {e}")
            # Use longer delay to ensure context menu closes before app exits
            QtCore.QTimer.singleShot(
                100,
                lambda: QtWidgets.QApplication.exit(exit_code),
            )

        return exit_function


class SettingsWindow(QtWidgets.QWidget):
    def __init__(self, tray_icon: QtWidgets.QSystemTrayIcon) -> None:
        super().__init__()
        self.tray_icon = tray_icon
        self.setWindowTitle("Settings")
        # self.setFixedSize(570, 0)

        if (
            QtWidgets.QApplication.styleHints().colorScheme()
            == QtCore.Qt.ColorScheme.Dark
        ):
            settings_icon_path = str(
                (
                    AppPaths.PROJECT_ROOT
                    / "assets"
                    / "icons"
                    / "white"
                    / "settings.png"
                ).absolute(),
            )
        else:
            settings_icon_path = str(
                (
                    AppPaths.PROJECT_ROOT
                    / "assets"
                    / "icons"
                    / "black"
                    / "settings.png"
                ).absolute(),
            )

        if Path(settings_icon_path).exists():
            self.my_icon = QtGui.QIcon(settings_icon_path)
            self.setWindowIcon(self.my_icon)

        self.main_layout = QtWidgets.QGridLayout()

        self.main_layout.setContentsMargins(0, 0, 0, 0)

        self.setMaximumWidth(900)

        sidebar = Sidebar(self)

        save_button_layout = QtWidgets.QVBoxLayout()
        save_button = QtWidgets.QPushButton("Save")
        save_button.clicked.connect(self.save)
        save_button.setFixedHeight(40)
        save_button_layout.addWidget(save_button)
        save_button_layout.setContentsMargins(5, 0, 5, 5)

        general_settings = GeneralSettings(self)
        wallpaper_settings = WallpaperSettings(self)
        service_settings = ServiceSettings(self)

        self.main_layout.addWidget(sidebar, 0, 0, 2, 1)
        self.settings_pages = QtWidgets.QStackedWidget()
        self.main_layout.addWidget(self.settings_pages, 0, 1, 1, 1)
        self.main_layout.addLayout(save_button_layout, 1, 1, 1, 1)

        self.main_layout.setColumnStretch(0, 1)
        self.main_layout.setColumnStretch(1, 3)

        self.settings_pages.addWidget(general_settings)
        self.settings_pages.addWidget(wallpaper_settings)
        self.settings_pages.addWidget(service_settings)

        self.setLayout(self.main_layout)

    def save(self, _: bool) -> None:  # noqa: FBT001
        err_message = ConfigManager.validate_service()
        print(err_message)
        if err_message:
            self.tray_icon.showMessage(err_message, "")
        elif not ConfigManager.validate_background_enabled():
            self.tray_icon.showMessage(
                "No Background Selected",
                "Select at least one background",
            )
        else:
            ConfigManager.save_widget_state()
            # Use longer delay to ensure close event completes before app exits
            QtCore.QTimer.singleShot(100, lambda: QtWidgets.QApplication.exit(1))
            self.close()

    def openEvent(self, _event: QtCore.QEvent) -> None:
        if ConfigManager.validate_service():
            self.settings_pages.setCurrentIndex(2)


class GeneralSettings(QtWidgets.QWidget):
    def __init__(self, parent: Self | None = None) -> None:
        super().__init__(parent)

        self.info_panel = QtWidgets.QWidget()
        self.info_panel.setLayout(QtWidgets.QVBoxLayout())
        self.info_panel.layout().setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)

        ap_label = QtWidgets.QLabel("Soundwall")
        ap_label.setStyleSheet("font-size: 36px;")

        links: str = f"""<a href="{GitHubLink.BASE}">GitHub</a><br>
                <a href="{GitHubLink.BASE}/releases">Releases</a><br>
                <a href="{GitHubLink.BASE}/issues">Report a bug</a><br>
                <a href="https://www.buymeacoffee.com/jac0b">Support Soundwall</a>"""

        suggested_update = suggest_update()
        if suggested_update is not None:
            links += f"""<br><b><a href = "{GitHubLink.BASE}/releases">
                            Update avaliable ({suggested_update})</a></b>"""

        links_label = QtWidgets.QLabel(links)
        links_label.setOpenExternalLinks(True)

        self.info_panel.layout().addWidget(ap_label)
        self.info_panel.layout().addWidget(links_label)

        self.default_wallpaper_layout = QtWidgets.QVBoxLayout()
        self.default_wallpaper_layout.addWidget(DefaultWallpaperPreview(self))
        self.default_wallpaper_widget = DefaultWallpaperGroupBox()
        self.default_wallpaper_widget.setLayout(self.default_wallpaper_layout)
        self.default_wallpaper_widget.setTitle("Default Wallpaper")

        cache_size_label = QtWidgets.QLabel("Cache Size (MB)")
        cache_size_label.setToolTip(
            "Larger cache size may lower wallpaper generation time",
        )

        self.cache_size_spinbox = ConfigManager.register(
            ("settings", "cache", "size"),
            QtWidgets.QSpinBox(minimum=3, maximum=100),
        )

        self.check_updates_checkbox = ConfigManager.register(
            ("settings", "updates", "check_for_updates"),
            QtWidgets.QCheckBox(),
        )

        self.battery_saver_checkbox = ConfigManager.register(
            ("settings", "power", "disable_on_battery_saver"),
            QtWidgets.QCheckBox(),
        )

        self.run_at_startup_checkbox = ConfigManager.register(
            ("settings", "miscellaneous", "run_at_startup"),
            QtWidgets.QCheckBox(),
        )

        # layout
        self.setLayout(QtWidgets.QGridLayout())
        self.layout().setAlignment(
            QtCore.Qt.AlignmentFlag.AlignTop,
        )
        # info panel
        self.layout().addWidget(self.info_panel, 0, 0, 1, 2)
        # settings
        self.layout().addWidget(self.default_wallpaper_widget, 1, 0, 1, 2)
        self.layout().addWidget(cache_size_label, 2, 0)
        self.layout().addWidget(self.cache_size_spinbox, 2, 1)
        self.layout().addWidget(QtWidgets.QLabel("Check for updates"), 3, 0)
        self.layout().addWidget(self.check_updates_checkbox, 3, 1)
        self.layout().addWidget(QtWidgets.QLabel("Pause on Battery Saver"), 4, 0)
        self.layout().addWidget(self.battery_saver_checkbox, 4, 1)
        self.layout().addWidget(QtWidgets.QLabel("Run at Startup"), 5, 0)
        self.layout().addWidget(self.run_at_startup_checkbox, 5, 1)


class DefaultWallpaperGroupBox(QtWidgets.QGroupBox):
    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        # Account for the groupbox title bar and margins
        margins = self.contentsMargins()
        inner_width = width - margins.left() - margins.right()

        child = self.layout().itemAt(0).widget()
        inner_height = child.heightForWidth(inner_width) if child else 0

        return inner_height + margins.top() + margins.bottom()

    def sizeHint(self) -> QtCore.QSize:
        w = super().sizeHint().width()
        return QtCore.QSize(w, self.heightForWidth(w))

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        if event.size().width() != event.oldSize().width():
            self.updateGeometry()
        super().resizeEvent(event)


class DefaultWallpaperPreview(QtWidgets.QWidget):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)

        # Label lives directly on self, not inside the overlay
        self.label = QtWidgets.QLabel(self)

        self._original_pixmap = QtGui.QPixmap(AppPaths.DEFAULT_WALLPAPER)

        # Overlay is a sibling of label, both children of self
        self.overlay = QtWidgets.QWidget(self)
        self.overlay.setStyleSheet("background-color: rgba(0, 0, 0, 150);")
        self.overlay.hide()

        # Button lives inside the overlay only
        set_current_btn = QtWidgets.QPushButton("Set to Current")
        color = set_current_btn.palette().color(set_current_btn.backgroundRole())
        set_current_btn.setFixedWidth(100)
        set_current_btn.setStyleSheet(
            f"background-color: rgba({color.red()},{color.green()},{color.blue()},255);",
        )
        set_current_btn.clicked.connect(self.set_default_wallpaper)

        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Preferred,
        )

        overlay_layout = QtWidgets.QHBoxLayout(self.overlay)
        overlay_layout.setAlignment(QtCore.Qt.AlignCenter)
        overlay_layout.addWidget(set_current_btn)

    def enterEvent(self, _event: QtCore.QEvent) -> None:
        self.overlay.show()
        self.overlay.raise_()

    def leaveEvent(self, _event: QtCore.QEvent) -> None:
        self.overlay.hide()

    def showEvent(self, event: QtCore.QEvent) -> None:
        self.update_layout()
        super().showEvent(event)

    def set_default_wallpaper(self) -> None:
        WindowsWallpaper.cache_current()
        self._original_pixmap = QtGui.QPixmap(AppPaths.DEFAULT_WALLPAPER)
        self.resize_pixmap()

    def pixmap_rect(self) -> QtCore.QRect:
        if not hasattr(self, "pixmap") or self.pixmap.isNull():
            return QtCore.QRect()
        pw, ph = self.pixmap.width(), self.pixmap.height()
        return QtCore.QRect(
            (self.width() - pw) // 2,
            (self.height() - ph) // 2,
            pw,
            ph,
        )

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        if self._original_pixmap.isNull():
            return width * 9 // 16
        ratio = self._original_pixmap.height() / self._original_pixmap.width()
        return int(width * ratio)

    def sizeHint(self) -> QtCore.QSize:
        return QtCore.QSize(400, self.heightForWidth(400))

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        if event.size().width() != event.oldSize().width():
            self.updateGeometry()  # tells parent layout to re-query heightForWidth
        self.update_layout()
        super().resizeEvent(event)

    def update_layout(self) -> None:
        self.resize_pixmap()
        rect = self.pixmap_rect()
        self.label.setGeometry(rect)
        self.overlay.setGeometry(rect)
        self.overlay.raise_()

    def resize_pixmap(self) -> None:
        if self.width() == 0:
            return
        self.pixmap = self._original_pixmap.scaledToWidth(
            self.width(),
            QtCore.Qt.TransformationMode.SmoothTransformation,
        )
        self.label.setPixmap(self.pixmap)


class WallpaperSettings(QtWidgets.QWidget):
    def __init__(self, parent: Self | None = None) -> None:
        super().__init__(parent)

        layer_tabs = QtWidgets.QTabWidget()

        foreground_widget = QtWidgets.QWidget()
        foreground_layout = QtWidgets.QVBoxLayout()
        foreground_layout.setAlignment(QtCore.Qt.AlignTop)
        foreground_widget.setLayout(foreground_layout)
        foreground_layout.addWidget(ForegroundTab())

        layer_tabs.addTab(BackgroundTab(), "Background")
        layer_tabs.addTab(foreground_widget, "Foreground")

        self.main_layout = QtWidgets.QFormLayout()

        self.main_layout.addRow(layer_tabs)

        self.setLayout(self.main_layout)


class BackgroundTab(QtWidgets.QWidget):
    def __init__(self) -> None:
        super().__init__()

        blur_group = self.init_blur_section()

        self.layout = QtWidgets.QVBoxLayout()
        self.setLayout(self.layout)
        self.layout.setAlignment(QtCore.Qt.AlignTop)
        # self.layout.setContentsMargins(0, 0, 0, 0)

        self.layout.addWidget(blur_group)

        self.selected_background_section()

    def init_blur_section(self) -> QtWidgets.QGroupBox:
        blur_group = QtWidgets.QGroupBox("Global")

        min_blur, max_blur = 1, 100

        blur_group.slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        blur_group.spin_box = ConfigManager.register(
            ("background", "global", "blur_strength"),
            QtWidgets.QSpinBox(),
        )

        label = QtWidgets.QLabel("Blur Strength")

        # Setting a step between QSlider values doesn't seem to work
        blur_group.slider.valueChanged.connect(blur_group.spin_box.setValue)
        blur_group.slider.setMinimum(min_blur)
        blur_group.slider.setMaximum(max_blur)

        blur_group.spin_box.valueChanged.connect(blur_group.slider.setValue)
        blur_group.spin_box.setMinimum(min_blur)
        blur_group.spin_box.setMaximum(max_blur)

        layout = QtWidgets.QGridLayout()
        layout.addWidget(label, 1, 0)
        layout.addWidget(blur_group.slider, 1, 1)
        layout.addWidget(blur_group.spin_box, 1, 2)
        layout.setAlignment(QtCore.Qt.AlignTop)

        blur_group.setLayout(layout)

        return blur_group

    def selected_background_section(self) -> None:
        self.selected_background_groupbox = QtWidgets.QGroupBox("Select Backgrounds")

        # solid color section

        solid_color_group = ConfigManager.register(
            ("background", BackgroundType.SOLID_COLOR, "enabled"),
            QtWidgets.QCheckBox("Solid Color"),
        )

        # gradient section

        linear_gradient_checkbox = ConfigManager.register(
            ("background", BackgroundType.LINEAR_GRADIENT, "enabled"),
            QtWidgets.QCheckBox("Linear Gradient"),
        )
        radial_gradient_checkbox = ConfigManager.register(
            ("background", BackgroundType.RADIAL_GRADIENT, "enabled"),
            QtWidgets.QCheckBox("Radial Gradient"),
        )

        gradient_color_groupbox = QtWidgets.QGroupBox("Gradient Color")
        gradient_color_groupbox.setLayout(QtWidgets.QVBoxLayout())

        gradient_color_groupbox.layout().addWidget(linear_gradient_checkbox)
        gradient_color_groupbox.layout().addWidget(radial_gradient_checkbox)

        # colored noise section

        colored_noise_groupbox = ConfigManager.register(
            ("background", BackgroundType.COLORED_NOISE, "enabled"),
            QtWidgets.QGroupBox("Colored Noise", checkable=True),
        )
        colored_noise_groupbox.setLayout(QtWidgets.QGridLayout())

        colored_noise_groupbox.slider = QtWidgets.QSlider(
            QtCore.Qt.Orientation.Horizontal,
        )
        colored_noise_groupbox.spin_box = ConfigManager.register(
            ("background", BackgroundType.COLORED_NOISE, "no_colors"),
            QtWidgets.QSpinBox(),
        )

        min_colors, max_colors = 2, 10

        colored_noise_groupbox.slider.valueChanged.connect(
            colored_noise_groupbox.spin_box.setValue,
        )
        colored_noise_groupbox.slider.setMinimum(min_colors)
        colored_noise_groupbox.slider.setMaximum(max_colors)

        colored_noise_groupbox.spin_box.valueChanged.connect(
            colored_noise_groupbox.slider.setValue,
        )
        colored_noise_groupbox.spin_box.setMinimum(min_colors)
        colored_noise_groupbox.spin_box.setMaximum(max_colors)

        colored_noise_blur_checkbox = ConfigManager.register(
            ("background", BackgroundType.COLORED_NOISE, "blur"),
            QtWidgets.QCheckBox("Blur"),
        )

        colored_noise_groupbox.layout().addWidget(colored_noise_blur_checkbox, 1, 0)
        colored_noise_groupbox.layout().addWidget(QtWidgets.QLabel("No. Colors"), 0, 0)
        colored_noise_groupbox.layout().addWidget(colored_noise_groupbox.slider, 0, 1)
        colored_noise_groupbox.layout().addWidget(colored_noise_groupbox.spin_box, 0, 2)

        # geometrize section

        geometry_groupbox = QtWidgets.QGroupBox("Geometry")
        geometry_groupbox.setLayout(QtWidgets.QGridLayout())

        geometry_groupbox.slider = QtWidgets.QSlider(
            QtCore.Qt.Orientation.Horizontal,
        )
        geometry_groupbox.spin_box = ConfigManager.register(
            ("background", "global", "detail_level"),
            QtWidgets.QSpinBox(),
        )

        min_detail_level, max_detail_level = 1, 6

        geometry_groupbox.slider.valueChanged.connect(
            geometry_groupbox.spin_box.setValue,
        )
        geometry_groupbox.slider.setMinimum(min_detail_level)
        geometry_groupbox.slider.setMaximum(max_detail_level)

        geometry_groupbox.spin_box.valueChanged.connect(
            geometry_groupbox.slider.setValue,
        )
        geometry_groupbox.spin_box.setMinimum(min_detail_level)
        geometry_groupbox.spin_box.setMaximum(max_detail_level)

        lowpoly_checkbox = ConfigManager.register(
            ("background", BackgroundType.LOWPOLY, "enabled"),
            QtWidgets.QCheckBox("Low Poly"),
        )

        pointillist_checkbox = ConfigManager.register(
            ("background", BackgroundType.POINTILLIST, "enabled"),
            QtWidgets.QCheckBox("Pointillist"),
        )

        shapes_checkbox = ConfigManager.register(
            ("background", BackgroundType.SHAPES, "enabled"),
            QtWidgets.QCheckBox("Shapes"),
        )

        geometry_groupbox.layout().addWidget(QtWidgets.QLabel("Detail Level"), 0, 0)
        geometry_groupbox.layout().addWidget(geometry_groupbox.slider, 0, 1)
        geometry_groupbox.layout().addWidget(geometry_groupbox.spin_box, 0, 2)
        geometry_groupbox.layout().addWidget(lowpoly_checkbox, 1, 0)
        geometry_groupbox.layout().addWidget(pointillist_checkbox, 2, 0)
        geometry_groupbox.layout().addWidget(shapes_checkbox, 3, 0)

        # album art section

        album_art_groupbox = ConfigManager.register(
            ("background", BackgroundType.ALBUM_ART, "enabled"),
            QtWidgets.QGroupBox("Album Art", checkable=True),
        )
        album_art_groupbox.setLayout(QtWidgets.QVBoxLayout())
        album_art_groupbox.layout().addWidget(
            ConfigManager.register(
                ("background", BackgroundType.ALBUM_ART, "blur"),
                QtWidgets.QCheckBox("Blur"),
            ),
        )

        wallpaper_groupbox = ConfigManager.register(
            ("background", BackgroundType.DEFAULT_WALLPAPER, "enabled"),
            QtWidgets.QGroupBox("Wallpaper", checkable=True),
        )
        wallpaper_groupbox.setLayout(QtWidgets.QVBoxLayout())
        wallpaper_groupbox.layout().addWidget(
            ConfigManager.register(
                ("background", BackgroundType.DEFAULT_WALLPAPER, "blur"),
                QtWidgets.QCheckBox("Blur"),
            ),
        )

        groupbox_layout = QtWidgets.QVBoxLayout()
        self.selected_background_groupbox.setLayout(groupbox_layout)

        groupbox_layout.addWidget(
            QtWidgets.QLabel("All enabled backgrounds will be selected randomly"),
        )
        groupbox_layout.addWidget(solid_color_group)
        groupbox_layout.addWidget(gradient_color_groupbox)
        groupbox_layout.addWidget(colored_noise_groupbox)
        groupbox_layout.addWidget(geometry_groupbox)
        groupbox_layout.addWidget(album_art_groupbox)
        groupbox_layout.addWidget(wallpaper_groupbox)

        self.layout.addWidget(self.selected_background_groupbox)


class ForegroundTab(QtWidgets.QWidget):
    def __init__(self, parent: Self | None = None) -> None:
        super().__init__(parent)

        min_res, max_res = 300, 1950
        interval = 50

        self.slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.spin_box = ConfigManager.register(
            ("settings", "foreground", "size"),
            QtWidgets.QSpinBox(),
        )

        label = QtWidgets.QLabel("Size (px)")

        # Setting a step between QSlider values doesn't seem to work
        self.slider.valueChanged.connect(lambda x: self.spin_box.setValue(x * interval))
        self.slider.setMinimum(min_res // interval)
        self.slider.setMaximum(max_res // interval)

        self.spin_box.valueChanged.connect(
            lambda x: self.slider.setValue(x // interval),
        )
        self.spin_box.setMinimum(min_res)
        self.spin_box.setMaximum(max_res)
        self.spin_box.setSingleStep(interval)

        drop_shadow_checkbox = ConfigManager.register(
            ("settings", "foreground", "drop_shadow"),
            QtWidgets.QCheckBox("Drop Shadow"),
        )

        self.general_groupbox = QtWidgets.QGroupBox()
        self.general_groupbox.setLayout(QtWidgets.QGridLayout())
        self.general_groupbox.setTitle("General")

        self.general_groupbox.layout().addWidget(label, 1, 0)
        self.general_groupbox.layout().addWidget(self.slider, 1, 1)
        self.general_groupbox.layout().addWidget(self.spin_box, 1, 2)
        self.general_groupbox.layout().addWidget(drop_shadow_checkbox, 2, 0, 1, 3)
        self.general_groupbox.layout().setAlignment(QtCore.Qt.AlignTop)

        self.panels_groupbox = QtWidgets.QGroupBox()
        self.panels_groupbox.setLayout(QtWidgets.QVBoxLayout())
        self.panels_groupbox.layout().addWidget(PanelsList())
        self.panels_groupbox.setTitle("Order Panels")

        layout = QtWidgets.QVBoxLayout()
        layout.addWidget(self.general_groupbox)
        layout.addWidget(self.panels_groupbox)
        layout.setAlignment(QtCore.Qt.AlignTop)
        layout.setContentsMargins(0, 0, 0, 0)

        self.setLayout(layout)


# class PanelsList(QtWidgets.QListWidget):
#     def __init__(self, *args, **kwargs) -> None:  # noqa: ANN002, ANN003
#         super().__init__(*args, **kwargs)

#         ConfigManager.register(
#             ("settings", "foreground", "selected_panels"),
#             self,
#         )

#         self.setDragDropMode(
#             QtWidgets.QAbstractItemView.DragDropMode.DragDrop,
#         )
#         self.setDefaultDropAction(QtCore.Qt.DropAction.MoveAction)
#         self.setSizePolicy(
#             QtWidgets.QSizePolicy.Policy.Preferred,
#             QtWidgets.QSizePolicy.Policy.Fixed,
#         )
#         self.setFixedHeight(100)

#     def set(self, selected: list[str]) -> None:
#         panel_names = {"Album Art", "Track Details", "Spotify Code"}
#         for item_name in selected:
#             item = QtWidgets.QListWidgetItem(item_name)
#             item.setCheckState(QtCore.Qt.CheckState.Checked)
#             self.addItem(item)

#         for item_name in panel_names - set(selected):
#             item = QtWidgets.QListWidgetItem(item_name)
#             item.setCheckState(QtCore.Qt.CheckState.Unchecked)
#             self.addItem(item)

#     def get(self) -> list[str]:
#         return [
#             item.text()
#             for i in range(self.count())
#             if (item := self.item(i)).checkState() == QtCore.Qt.CheckState.Checked
#         ]


class PanelsList(QtWidgets.QListWidget):
    def __init__(self, *args, **kwargs) -> None:  # noqa: ANN002, ANN003
        super().__init__(*args, **kwargs)

        ConfigManager.register(
            ("settings", "foreground", "selected_panels"),
            self,
        )

        self.setDragDropMode(
            QtWidgets.QAbstractItemView.DragDropMode.InternalMove,
        )
        self.setDefaultDropAction(QtCore.Qt.DropAction.MoveAction)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        self.setFixedHeight(100)

        self.itemChanged.connect(self._on_item_changed)
        self.model().rowsMoved.connect(self._normalise)

    # --- helpers -------------------------------------------------------

    @staticmethod
    def _is_checked(item: QtWidgets.QListWidgetItem) -> bool:
        return item.checkState() == QtCore.Qt.CheckState.Checked

    def _apply_flags(self, item: QtWidgets.QListWidgetItem) -> None:
        flags = item.flags()
        if self._is_checked(item):
            flags |= QtCore.Qt.ItemFlag.ItemIsDragEnabled
        else:
            flags &= ~QtCore.Qt.ItemFlag.ItemIsDragEnabled
        # Always allow dropping *onto* nothing special; InternalMove handles
        # insertion between items. Items themselves shouldn't accept drops.
        flags &= ~QtCore.Qt.ItemFlag.ItemIsDropEnabled
        item.setFlags(flags)

    def _normalise(self, *_args) -> None:
        """Keep checked items first (preserving order), unchecked last."""
        items = [self.item(i) for i in range(self.count())]
        checked = [(i.text(), True) for i in items if self._is_checked(i)]
        unchecked = [(i.text(), False) for i in items if not self._is_checked(i)]

        self.blockSignals(True)
        self.model().blockSignals(True)
        self.clear()
        for name, is_checked in checked + sorted(unchecked):
            self._add(name, is_checked)
        self.model().blockSignals(False)
        self.blockSignals(False)

    def _add(self, name: str, checked: bool) -> None:
        item = QtWidgets.QListWidgetItem(name)
        item.setCheckState(
            QtCore.Qt.CheckState.Checked if checked else QtCore.Qt.CheckState.Unchecked,
        )
        self._apply_flags(item)
        self.addItem(item)

    def _on_item_changed(self, _item: QtWidgets.QListWidgetItem) -> None:
        # Defer so we don't rebuild the list while Qt is mid-signal
        QtCore.QTimer.singleShot(0, self._normalise)

    # --- config interface ----------------------------------------------

    def set(self, selected: list[str]) -> None:
        panel_names = {"Album Art", "Track Details", "Spotify Code"}

        self.blockSignals(True)
        self.clear()
        for item_name in selected:
            self._add(item_name, True)
        for item_name in sorted(panel_names - set(selected)):
            self._add(item_name, False)
        self.blockSignals(False)

    def get(self) -> list[str]:
        return [
            item.text()
            for i in range(self.count())
            if self._is_checked(item := self.item(i))
        ]


class ServiceSettings(QtWidgets.QWidget):
    def __init__(self, parent: Self | None = None) -> None:
        super().__init__(parent)

        self.main_layout = QtWidgets.QFormLayout()

        # https://stackoverflow.com/questions/11826036/pyside-show-hide-layouts

        self.api_keys_stacked = QtWidgets.QStackedWidget()

        self.service_combo = ConfigManager.register(
            ("settings", "service", "option"),
            QtWidgets.QComboBox(),
        )

        self.service_combo.addItems(["Spotify (recommended)", "Last.fm"])
        self.service_combo.currentIndexChanged.connect(
            self.api_keys_stacked.setCurrentIndex,
        )

        self.main_layout.addRow("Service", self.service_combo)
        self.main_layout.addRow(self.api_keys_stacked)

        # spotify section
        # API Keys
        spotify_api_link = LinkLabel(
            f"{GitHubLink.WIKI_API_KEYS}#spotify",
            "(Premium Only) How do I get Spotify API keys?",
        )

        lastfm_api_link = LinkLabel(
            f"{GitHubLink.WIKI_API_KEYS}#lastfm",
            "How do I get Last.fm API keys?",
        )
        lastfm_api_link.setOpenExternalLinks(True)

        secrets_group = QtWidgets.QGroupBox("Credentials")
        secrets_layout = QtWidgets.QFormLayout()
        secrets_group.setLayout(secrets_layout)

        self.spotify_client_id = ConfigManager.register(
            ("services", "spotify", "client_id"),
            QtWidgets.QLineEdit(),
        )
        self.spotify_client_secret = ConfigManager.register(
            ("services", "spotify", "client_secret"),
            QtWidgets.QLineEdit(),
        )
        self.spotify_client_id.setPlaceholderText("Client ID")
        self.spotify_client_secret.setPlaceholderText("Client Secret")
        self.spotify_client_id.setMaxLength(32)
        self.spotify_client_secret.setMaxLength(32)
        self.spotify_specific_device_checkbox = ConfigManager.register(
            ("settings", "service", "is_device_specific"),
            QtWidgets.QComboBox(),
        )
        self.spotify_specific_device_checkbox.addItems(
            ["All Devices", "Only this Device (Spotify Desktop)"],
        )

        widget = QtWidgets.QWidget()
        self.api_keys_stacked.addWidget(widget)
        layout = QtWidgets.QFormLayout()
        widget.setLayout(layout)
        secrets_layout.addRow("Client ID", self.spotify_client_id)
        secrets_layout.addRow("Client Secret", self.spotify_client_secret)
        secrets_layout.addRow(spotify_api_link)
        layout.addRow(secrets_group)
        layout.addRow("Sync from", self.spotify_specific_device_checkbox)

        # last.fm section
        # Username/API Keys
        secrets_group = QtWidgets.QGroupBox("Credentials")
        secrets_layout = QtWidgets.QFormLayout()
        secrets_group.setLayout(secrets_layout)

        self.lastfm_username = ConfigManager.register(
            ("services", "last.fm", "username"),
            QtWidgets.QLineEdit(),
        )
        self.lastfm_api_key = ConfigManager.register(
            ("services", "last.fm", "api_key"),
            QtWidgets.QLineEdit(),
        )
        self.lastfm_username.setPlaceholderText("Username")
        self.lastfm_api_key.setPlaceholderText("API Key")
        self.lastfm_api_key.setMaxLength(32)

        widget = QtWidgets.QWidget()
        self.api_keys_stacked.addWidget(widget)
        layout = QtWidgets.QFormLayout()
        widget.setLayout(layout)
        secrets_layout.addRow("Username", self.lastfm_username)
        secrets_layout.addRow("API Key", self.lastfm_api_key)
        secrets_layout.addRow(lastfm_api_link)

        layout.addRow(secrets_group)

        self.setLayout(self.main_layout)


class Sidebar(QtWidgets.QLabel):
    def __init__(self, parent: Self | None = None) -> None:
        super().__init__(parent)

        self.setStyleSheet("background-color: rgba(128, 128, 128, 30);")
        self.setMinimumWidth(145)
        self.setMaximumWidth(300)

        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().setAlignment(QtCore.Qt.AlignTop)
        self.layout().setContentsMargins(0, 0, 0, 0)

        sidebar_button_height = 45

        self.general_button = SidebarButton("General")
        self.general_button.setFixedHeight(sidebar_button_height)
        self.layout().addWidget(self.general_button)
        self.general_button.clicked.connect(
            lambda: parent.settings_pages.setCurrentIndex(0),
        )

        self.wallpaper_button = SidebarButton("Wallpaper")
        self.wallpaper_button.setFixedHeight(sidebar_button_height)
        self.layout().addWidget(self.wallpaper_button)
        self.wallpaper_button.clicked.connect(
            lambda: parent.settings_pages.setCurrentIndex(1),
        )

        self.service_button = SidebarButton("Service")
        self.service_button.setFixedHeight(sidebar_button_height)
        self.layout().addWidget(self.service_button)
        self.service_button.clicked.connect(
            lambda: parent.settings_pages.setCurrentIndex(2),
        )


class SidebarButton(QtWidgets.QPushButton):
    def __init__(self, text: str, parent: Self | None = None) -> None:
        super().__init__(text, parent)
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                padding: 8px;
                text-align: left;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 30);
            }
        """)
