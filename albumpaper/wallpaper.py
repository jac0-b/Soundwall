from __future__ import annotations

import ctypes
import glob
import os
import random
import shutil
from typing import TYPE_CHECKING

import albumpaper_rs
import enums
import imagegen
import typedefs
from configuration import (
    AppPaths,
    ConfigManager,
)
from misc import timer
from PIL import Image
from typedefs import (
    Color,
    GenerateNew,
    SetDefault,
    SetPrevious,
    Unchanged,
    WallpaperAction,
)

if TYPE_CHECKING:
    from PySide6 import QtGui

    from albumpaper import LastfmTrack, SpotifyTrack

type Track = SpotifyTrack | LastfmTrack


class GenerateWallpaper:
    def __init__(self, primary_screen: QtGui.QScreen) -> None:
        self.artwork_size = ConfigManager.settings["foreground"]["size"]

        self.blur_strength = ConfigManager.background["global"]["blur_strength"]

        self.display_geometry = (
            primary_screen.size().width(),
            primary_screen.size().height(),
            0,
            0,
        )
        self.available_geometry = (
            primary_screen.availableGeometry().width(),
            primary_screen.availableGeometry().height(),
            primary_screen.availableGeometry().left(),
            primary_screen.availableGeometry().top(),
        )

        self.n_samples = {
            1: 1000,
            2: 2000,
            3: 4000,
            4: 8000,
            5: 16_000,
            6: 32_000,
        }[ConfigManager.background["global"]["detail_level"]]

        self.drop_shadow = ConfigManager.settings["foreground"]["drop_shadow"]
        self.rounded_corners = ConfigManager.settings["foreground"]["rounded_corners"]

    @staticmethod
    def color_difference(c1: Color, c2: Color) -> float:
        """
        Input: RGB named tuples
        Output: An aproximation of perceived color difference of two colors
        https://www.compuphase.com/cmetric.htm
        """
        r = (c1[0] + c2[0]) / 2
        delta_r = c1[0] - c2[0]
        delta_g = c1[1] - c2[1]
        delta_b = c1[2] - c2[2]
        return (
            (2 + r / 256) * delta_r**2
            + 4 * delta_g**2
            + (2 + (255 - r) / 256) * delta_b**2
        ) ** 0.5

    @staticmethod
    def color_luminosity(color: Color) -> float:
        min_rgb = min(color) / 255
        max_rgb = max(color) / 255
        return (max_rgb + min_rgb) / 2

    def color_saturation(
        self,
        color: Color,
    ) -> int:  # https://medium.com/@donatbalipapp/colours-maths-90346fb5abda
        """
        Input: RGB named tuple
        Output: Saturation of the color 0-1
        """
        min_rgb = min(color) / 255
        max_rgb = max(color) / 255
        luminosity = self.color_luminosity(color)
        if luminosity == 1:
            return 0

        denom = 1 - abs(2 * luminosity - 1)
        if denom == 0:
            return 0

        return (max_rgb - min_rgb) / (1 - abs(2 * luminosity - 1))

    def gradient_colors(
        self,
        image: Image.Image,
    ) -> tuple[Color, Color]:
        """
        Determine best colours for the gradient
        Firstly get the 7 most dominant colours and pick the most saturated
        Pair the most saturated colour with the colour that has the largest
        perceived difference.
        """
        dominant_colors = imagegen.dominant_colors(image)

        saturations = [
            {"color": color, "saturation": self.color_saturation(color)}
            for color in dominant_colors[:7]
        ]
        sorted_saturations = sorted(
            saturations,
            key=lambda x: x["saturation"],
            reverse=True,
        )
        # e.g.
        # [
        #      {"color":(255,0,0),"saturation":0.75},
        #      {"color":(255,255,255),"saturation":0},
        #      ...
        # ]
        most_saturated = sorted_saturations[0]["color"]

        color_differences = [
            {
                "color pair": (most_saturated, saturation_dict["color"]),
                "difference": self.color_difference(
                    most_saturated,
                    saturation_dict["color"],
                ),
            }
            for saturation_dict in sorted_saturations[1:]
        ]
        sorted_color_differences = sorted(
            color_differences,
            key=lambda x: x["difference"],
            reverse=True,
        )

        return sorted_color_differences[0]["color pair"]

    def generate_background(self, track: Track) -> None:
        backgrounds = [
            (enums.BackgroundType.SOLID_COLOR, self.solidcolor_background),
            (enums.BackgroundType.LINEAR_GRADIENT, self.lineargradient_background),
            (enums.BackgroundType.RADIAL_GRADIENT, self.radialgradient_background),
            (enums.BackgroundType.COLORED_NOISE, self.colorednoise_background),
            (enums.BackgroundType.LOWPOLY, self.lowpoly_background),
            (enums.BackgroundType.VORONOI, self.voronoi_background),
            (enums.BackgroundType.POINTILLIST, self.pointillist_background),
            (enums.BackgroundType.SHAPES, self.shapes_background),
            (enums.BackgroundType.ALBUM_ART, self.albumart_background),
            (
                enums.BackgroundType.DEFAULT_WALLPAPER,
                self.defaultwallpaper_background,
            ),
        ]
        # Pick a random enabled background
        background_config: typedefs.BackgroundConfig = random.choice(
            [bg[1] for bg in backgrounds if ConfigManager.background[bg[0]]["enabled"]],
        )(track)

        generation_config = typedefs.GenerationConfig(
            project_root=str(AppPaths.PROJECT_ROOT.absolute()),
            artwork=typedefs.PythonImageBuffer(track.artwork),
            background=background_config,
            foreground=typedefs.ForegroundConfig(
                size=self.artwork_size,
                drop_shadow=self.drop_shadow,
                rounded_corners=self.rounded_corners,
                panels=self.get_panels(track),
            ),
            display_geometry=self.display_geometry[:2],
            available_geometry=self.available_geometry,
        )

        with timer(label=background_config.__class__.__name__):
            albumpaper_rs.generate_save_wallpaper(generation_config)

    def get_panels(self, track: Track) -> list[typedefs.Panel]:
        panels: list[typedefs.Panel] = []
        for panel_name in ConfigManager.settings["foreground"]["selected_panels"]:
            if panel_name == "Album Art":
                panels.append(typedefs.AlbumArtPanel())

            elif panel_name == "Track Details":
                panels.append(
                    typedefs.TrackDetailsPanel(
                        track_name=track.track_name,
                        artist_names=track.artist_names,
                        color=track.dominant_colors[0],
                        text_scale=ConfigManager.settings["foreground"]["text_scale"],
                    ),
                )

            elif (
                panel_name == "Spotify Code"
                and (
                    spotify_code_image := track.spotify_code_image(
                        ConfigManager.settings["foreground"]["size"],
                    )
                )
                is not None
            ):
                panels.append(
                    typedefs.SpotifyCodePanel(
                        image=typedefs.PythonImageBuffer(
                            spotify_code_image,
                        ),
                    ),
                )

        return panels

    def solidcolor_background(self, track: Track) -> typedefs.BackgroundConfig:
        return typedefs.SolidColor(
            color=track.dominant_colors[0],
        )

    def lineargradient_background(self, track: Track) -> typedefs.BackgroundConfig:
        from_color, to_color = self.gradient_colors(track.artwork)
        return typedefs.LinearGradient(
            color1=from_color,
            color2=to_color,
        )

    def radialgradient_background(self, track: Track) -> typedefs.BackgroundConfig:
        from_color, to_color = self.gradient_colors(track.artwork)
        return typedefs.RadialGradient(
            color1=from_color,
            color2=to_color,
        )

    def colorednoise_background(self, track: Track) -> typedefs.BackgroundConfig:
        blur_radius = (
            self.blur_strength
            if ConfigManager.background[enums.BackgroundType.COLORED_NOISE]["blur"]
            else None
        )
        color1, color2 = self.gradient_colors(track.artwork)

        return typedefs.ColoredNoise(
            color1=color1,
            color2=color2,
            n_colors=ConfigManager.background[enums.BackgroundType.COLORED_NOISE][
                "no_colors"
            ],
            blur_radius=blur_radius,
        )

    def lowpoly_background(self, _track: Track) -> typedefs.BackgroundConfig:
        return typedefs.Lowpoly(
            n_samples=self.n_samples,
        )

    def voronoi_background(self, _track: Track) -> typedefs.BackgroundConfig:
        return typedefs.Voronoi(
            n_samples=self.n_samples,
        )

    def pointillist_background(self, _track: Track) -> typedefs.BackgroundConfig:
        return typedefs.Pointillist(
            n_samples=self.n_samples,
        )

    def shapes_background(self, _track: Track) -> typedefs.BackgroundConfig:
        return typedefs.Shapes(
            n_samples=self.n_samples,
        )

    def albumart_background(self, _track: Track) -> typedefs.BackgroundConfig:
        blur_radius = (
            self.blur_strength
            if ConfigManager.background[enums.BackgroundType.ALBUM_ART]["blur"]
            else None
        )

        return typedefs.AlbumArt(
            blur_radius=blur_radius,
        )

    def defaultwallpaper_background(self, _track: Track) -> typedefs.BackgroundConfig:
        blur_radius = (
            self.blur_strength
            if ConfigManager.background[enums.BackgroundType.DEFAULT_WALLPAPER][
                "blur"
            ]
            else None
        )

        return typedefs.DefaultWallpaper(
            blur_radius=blur_radius,
        )

    def generate(self, wallaper_action: WallpaperAction) -> None:
        match wallaper_action:
            case GenerateNew(track):
                print("========== Generating new image ==========")
                self.generate_background(track)
                WindowsWallpaper.set_generated_wallpaper()
            case SetPrevious():
                WindowsWallpaper.set_generated_wallpaper()
            case SetDefault():
                WindowsWallpaper.set_default_wallpaper()
            case Unchanged():
                return


class WindowsWallpaper:
    @staticmethod
    def _set(*, is_default: bool) -> None:
        file_name = (
            AppPaths.DEFAULT_WALLPAPER if is_default else AppPaths.GENERATED_WALLPAPER
        )
        abs_path = os.path.abspath(file_name)  # noqa: PTH100
        ctypes.windll.user32.SystemParametersInfoW(20, 0, abs_path, 0)
        print("WALLPAPER SET: " + ("Default" if is_default else "Generated"))

    @staticmethod
    def set_default_wallpaper() -> None:
        WindowsWallpaper._set(is_default=True)

    @staticmethod
    def set_generated_wallpaper() -> None:
        WindowsWallpaper._set(is_default=False)

    @staticmethod
    def cache_current() -> None:
        r"""
        1. First look in %APPDATA%\Microsoft\Windows\Themes\CachedFiles
        and use most recent image (this will have the resolution of the desktop)
        2. If that fails look for %APPDATA%\Microsoft\Windows\Themes\TranscodedWallpaper
        (this will have the resolution of the original image)
        3. If that fails find the original path of the wallpaper and save that
        image instead https://stackoverflow.com/questions/44867820/
        4. Finally if all fail just save use a blank image as the dafault wallpaper
        """
        cached_folder = os.path.expandvars(
            r"%APPDATA%\Microsoft\Windows\Themes\CachedFiles\*",
        )
        list_of_files = glob.glob(cached_folder)  # noqa: PTH207
        if list_of_files:
            current_wallpaper = max(list_of_files, key=os.path.getctime)
        else:
            current_wallpaper = os.path.expandvars(
                r"%APPDATA%\Microsoft\Windows\Themes\TranscodedWallpaper",
            )
        try:
            shutil.copy(current_wallpaper, AppPaths.DEFAULT_WALLPAPER)
        except FileNotFoundError:
            ubuf = ctypes.create_unicode_buffer(200)
            ctypes.windll.user32.SystemParametersInfoW(0x0073, 200, ubuf, 0)
            try:
                shutil.copy(ubuf.value, AppPaths.DEFAULT_WALLPAPER)
            except FileNotFoundError:
                image = Image.new("RGB", (1, 1))
                image.save(AppPaths.DEFAULT_WALLPAPER, "JPEG", quality=100)
