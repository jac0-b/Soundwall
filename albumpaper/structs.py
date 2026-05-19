from dataclasses import dataclass

from misc import Color
from PIL import Image


class PythonImageBuffer:
    def __init__(self, image: Image.Image) -> None:
        self.size = image.size
        self.buffer = image.tobytes()


@dataclass(frozen=True)
class AlbumArtPanel:
    pass


@dataclass(kw_only=True)
class TrackDetailsPanel:
    track_name: str
    artist_names: list[str]
    color: Color


@dataclass(kw_only=True)
class SpotifyCodePanel:
    image: PythonImageBuffer

type Panel = AlbumArtPanel | TrackDetailsPanel | SpotifyCodePanel

@dataclass(kw_only=True)
class ForegroundConfig:
    size: int
    drop_shadow: bool
    rounded_corners: bool
    panels: list[Panel]


type BackgroundConfig = (
    SolidColor
    | LinearGradient
    | RadialGradient
    | ColoredNoise
    | Lowpoly
    | Voronoi
    | Pointillist
    | Shapes
    | AlbumArtPanel
    | DefaultWallpaper
)


@dataclass(kw_only=True)
class GenerationConfig:
    project_root: str
    artwork: PythonImageBuffer
    background: BackgroundConfig
    foreground: ForegroundConfig
    display_geometry: tuple[int, int]
    available_geometry: tuple[int, int, int, int]


@dataclass(kw_only=True)
class SolidColor:
    color: Color


@dataclass(kw_only=True)
class LinearGradient:
    color1: Color
    color2: Color


@dataclass(kw_only=True)
class RadialGradient:
    color1: Color
    color2: Color


@dataclass(kw_only=True)
class ColoredNoise:
    color1: Color
    color2: Color
    n_colors: int
    blur_radius: int | None


@dataclass(kw_only=True)
class Lowpoly:
    n_samples: int


@dataclass(kw_only=True)
class Voronoi:
    n_samples: int


@dataclass(kw_only=True)
class Pointillist:
    n_samples: int


@dataclass(kw_only=True)
class Shapes:
    n_samples: int


@dataclass(kw_only=True)
class AlbumArt:
    blur_radius: int | None


@dataclass(kw_only=True)
class DefaultWallpaper:
    blur_radius: int | None
