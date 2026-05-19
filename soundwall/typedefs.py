from dataclasses import dataclass

import imagegen
import misc
import xxhash
from PIL import Image

type Color = tuple[int, int, int]


type Track = LastfmTrack | SpotifyTrack


class LastfmTrack:  # noqa: PLW1641
    def __init__(self, response: dict) -> None:
        recent_track = response["recenttracks"]["track"][0]

        self.track_name: str | None = recent_track.get("name")
        self.album_name: str | None = recent_track.get("album", {}).get("#text")
        self.artist_names: str | None = [recent_track.get("artist", {}).get("#text")]
        self.image_url: str = recent_track["image"][0]["#text"].replace(
            "/i/u/34s/",
            "/i/u/600x600/",
        )  # find 600px version

    @property
    def artwork(self) -> Image.Image | None:
        artwork = super().artwork

        missing_art_hash = 3202077406

        if (
            artwork is None
            or xxhash.xxh32(artwork.tobytes("raw")).intdigest() == missing_art_hash
        ):
            return None

        return artwork

    @property
    def dominant_colors(self) -> list[Color]:
        return imagegen.dominant_colors(self.artwork)

    @property
    def spotify_code_image(self) -> None:
        return None

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, LastfmTrack):
            return NotImplemented
        return (
            self.track_name == other.track_name and self.album_name == other.album_name
        )


class SpotifyTrack:  # noqa: PLW1641
    def __init__(self, response: dict) -> None:
        item = response["item"]

        self.track_name: str | None = item.get("name")
        self.track_id: str | None = item.get("id")
        self.album_name: str | None = item.get("album", {}).get("name")
        self.album_id: str | None = item.get("album", {}).get("id")
        self.artist_names: list[str] = [
            artist.get("name") for artist in item.get("artists", [])
        ]
        self.artist_ids: list[str] = [
            artist.get("id") for artist in item.get("artists", [])
        ]
        self.image_url: str = item.get("album", {}).get("images", [{}])[0].get("url")

    @property  # image cached via misc.download_image
    def artwork(self) -> Image.Image | None:
        return misc.download_image(self.image_url)

    @property
    def dominant_colors(self) -> list[Color]:
        return imagegen.dominant_colors(self.artwork)

    def spotify_code_url(self, width: int) -> str | None:
        dominant_color = self.dominant_colors[0]
        uri = f"spotify:track:{self.track_id}"

        Y = imagegen.luminance(*dominant_color)  # noqa: N806
        L_star = imagegen.perceived_lightness(Y)  # noqa: N806

        code_color = "white" if L_star < 50 else "black"  # noqa: PLR2004

        r, g, b = dominant_color

        min_width = 300
        if width < min_width:
            return None

        width = min(width, 2000)

        return f"https://scannables.scdn.co/uri/plain/png/{r:02x}{g:02x}{b:02x}/{code_color}/{width}/{uri}"

    def spotify_code_image(self, width: int) -> Image.Image | None:
        spotify_code_url = self.spotify_code_url(width)
        if spotify_code_url is None:
            return None
        return misc.download_image(self.spotify_code_url)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SpotifyTrack):
            return NotImplemented
        return self.track_id == other.track_id


type WallpaperAction = GenerateNew | SetDefault | Unchanged | SetPrevious


@dataclass
class GenerateNew:
    track: Track


@dataclass
class SetDefault:
    pass


@dataclass
class Unchanged:
    pass


@dataclass
class SetPrevious:
    pass


class PythonImageBuffer:
    def __init__(self, image: Image.Image) -> None:
        self.size = image.size
        self.buffer = image.tobytes()


type Panel = AlbumArtPanel | TrackDetailsPanel | SpotifyCodePanel

@dataclass(frozen=True)
class AlbumArtPanel:
    pass


@dataclass(kw_only=True)
class TrackDetailsPanel:
    track_name: str
    artist_names: list[str]
    color: Color
    text_scale: float


@dataclass(kw_only=True)
class SpotifyCodePanel:
    image: PythonImageBuffer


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
