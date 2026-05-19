import enum


class BackgroundType(enum.StrEnum):
    SOLID_COLOR = "solidcolor"
    LINEAR_GRADIENT = "lineargradient"
    RADIAL_GRADIENT = "radialgradient"
    COLORED_NOISE = "colorednoise"
    LOWPOLY = "lowpoly"
    VORONOI = "voronoi"
    POINTILLIST = "pointillist"
    SHAPES = "shapes"
    ALBUM_ART = "albumart"
    DEFAULT_WALLPAPER = "defaultwallpaper"
