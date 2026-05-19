use crate::{Color, Rect, Size};
use image::{DynamicImage, RgbImage, RgbaImage};
use ordered_float::OrderedFloat;
use pyo3::prelude::*;

#[derive(FromPyObject, Hash, PartialEq, Eq, Clone)]
pub struct PythonImageBuffer {
    pub size: Size,
    pub buffer: Vec<u8>,
}

impl PythonImageBuffer {
    pub fn to_image(&self) -> RgbaImage {
        DynamicImage::from(
            RgbImage::from_raw(self.size[0], self.size[1], self.buffer.clone()).unwrap(),
        )
        .to_rgba8()
    }
}

#[derive(Hash, PartialEq, Eq, Clone)]
pub enum Panel {
    AlbumArtPanel,
    TrackDetailsPanel {
        track_name: String,
        artist_names: Vec<String>,
        color: Color,
        text_scale: OrderedFloat<f64>,
    },
    SpotifyCodePanel {
        image: PythonImageBuffer,
    },
}

impl<'a, 'py> FromPyObject<'a, 'py> for Panel {
    type Error = PyErr;

    fn extract(ob: Borrowed<'a, 'py, PyAny>) -> PyResult<Self> {
        let class_name: Bound<'_, pyo3::types::PyString> = ob.get_type().qualname()?;
        match class_name.to_str()? {
            "AlbumArtPanel" => Ok(Panel::AlbumArtPanel),
            "TrackDetailsPanel" => Ok(Panel::TrackDetailsPanel {
                track_name: ob.getattr("track_name")?.extract()?,
                artist_names: ob.getattr("artist_names")?.extract()?,
                color: ob.getattr("color")?.extract()?,
                text_scale: ob.getattr("text_scale")?.extract::<f64>().map(OrderedFloat)?
            }),
            "SpotifyCodePanel" => Ok(Panel::SpotifyCodePanel {
                image: ob.getattr("image")?.extract()?,
            }),
            other => Err(PyErr::new::<pyo3::exceptions::PyTypeError, _>(format!(
                "Unknown Panel type: '{other}'"
            ))),
        }
    }
}

// Can't derive FromPyObject as varient fields aren't unique.
#[derive(Hash, PartialEq, Eq, Clone)]
pub enum BackgroundConfig {
    SolidColor {
        color: Color,
    },
    LinearGradient {
        color1: Color,
        color2: Color,
    },
    RadialGradient {
        color1: Color,
        color2: Color,
    },
    ColoredNoise {
        color1: Color,
        color2: Color,
        n_colors: u16,
        blur_radius: Option<u32>,
    },
    Lowpoly {
        n_samples: u32,
    },
    Voronoi {
        n_samples: u32,
    },
    Pointillist {
        n_samples: u32,
    },
    Shapes {
        n_samples: u32,
    },
    AlbumArt {
        blur_radius: Option<u32>,
    },
    DefaultWallpaper {
        blur_radius: Option<u32>,
    },
}

impl<'a, 'py> FromPyObject<'a, 'py> for BackgroundConfig {
    type Error = PyErr;

    fn extract(ob: Borrowed<'a, 'py, PyAny>) -> PyResult<Self> {
        macro_rules! background_variant {
            ($variant:ident { $( $field:ident ),* }) => {
                Ok(BackgroundConfig::$variant {
                    $( $field: ob.getattr(stringify!($field))?.extract()?, )*
                })
            };
        }

        let class_name: Bound<'_, pyo3::types::PyString> = ob.get_type().qualname()?;
        match class_name.to_str()? {
            "SolidColor" => background_variant!(SolidColor { color }),
            "LinearGradient" => background_variant!(LinearGradient { color1, color2 }),
            "RadialGradient" => background_variant!(RadialGradient { color1, color2 }),
            "ColoredNoise" => background_variant!(ColoredNoise {
                color1,
                color2,
                n_colors,
                blur_radius
            }),
            "Lowpoly" => background_variant!(Lowpoly { n_samples }),
            "Voronoi" => background_variant!(Voronoi { n_samples }),
            "Pointillist" => background_variant!(Pointillist { n_samples }),
            "Shapes" => background_variant!(Shapes { n_samples }),
            "AlbumArt" => background_variant!(AlbumArt { blur_radius }),
            "DefaultWallpaper" => background_variant!(DefaultWallpaper { blur_radius }),
            other => Err(PyErr::new::<pyo3::exceptions::PyTypeError, _>(format!(
                "Unknown BackgroundConfig type: '{other}'"
            ))),
        }
    }
}

#[derive(FromPyObject, Hash, PartialEq, Eq, Clone)]
pub struct ForegroundConfig {
    pub size: u32,
    pub drop_shadow: bool,
    pub rounded_corners: bool,
    pub panels: Vec<Panel>,
}

#[derive(FromPyObject, Hash, PartialEq, Eq, Clone)]
pub struct GenerationConfig {
    pub project_root: String,
    pub artwork: PythonImageBuffer,
    pub background: BackgroundConfig,
    pub foreground: ForegroundConfig,
    pub display_geometry: Size,
    pub available_geometry: Rect,
}
