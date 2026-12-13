use image::{
    DynamicImage, ImageReader, Rgba, RgbaImage, imageops,
};
pub use py_objects::{BackgroundConfig, ForegroundConfig, GenerationConfig, Panel};
use pyo3::prelude::*;
use rand::{RngExt, rngs::SmallRng};
use std::path::PathBuf;

pub mod geometrize;
pub mod gradient;
pub mod misc;
pub mod noise;
pub mod py_objects;
pub mod track_details;

type Color = [u8; 3];
type Size = [u32; 2];
type Rect = [u32; 4];

const CORNER_RADIUS_FRACTION: f32 = 20.0 / 600.0;
const SPACING_DIVISOR: u32 = 100;

#[derive(Debug)]
pub struct AppPaths {
    default_wallpaper: PathBuf,
    generated_wallpaper: PathBuf,
    drop_shadow: PathBuf,
}

impl From<String> for AppPaths {
    fn from(python_root: String) -> Self {
        let root = PathBuf::from(python_root);
        let images_cache_dir = root.join("cache").join("images");
        AppPaths {
            default_wallpaper: images_cache_dir.join("default_wallpaper.jpg"),
            generated_wallpaper: images_cache_dir.join("generated_wallpaper.png"),
            drop_shadow: images_cache_dir.join("drop_shadow.png"),
        }
    }
}

#[pymodule]
fn soundwall_rs(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(generate_save_wallpaper, module)?)?;
    Ok(())
}

#[pyfunction]
pub fn generate_save_wallpaper(config: GenerationConfig) {
    let app_paths = AppPaths::from(config.project_root.clone());
    let image = generate_wallpaper(config, &app_paths);
    image.save(app_paths.generated_wallpaper).unwrap();
}

pub fn generate_wallpaper(config: GenerationConfig, app_paths: &AppPaths) -> RgbaImage {
    let artwork = config.artwork.to_image();
    let mut rng: SmallRng = rand::make_rng();

    let mut base = RgbaImage::new(config.display_geometry[0], config.display_geometry[1]);

    let background = generate_background(
        &artwork,
        config.background,
        config.display_geometry,
        config.foreground.size,
        &mut rng,
        app_paths,
    );

    // Background Paste
    let [x, y] = misc::center_position(
        config.display_geometry.clone(),
        background.dimensions().into(),
        [0, 0],
    );
    imageops::overlay(&mut base, &background, x, y);

    let foreground = generate_foreground(
        artwork,
        &config.foreground,
        &config.display_geometry,
        &config.available_geometry,
    );

    if config.foreground.drop_shadow {
        let drop_shadow_path = &app_paths.drop_shadow;
        let drop_shadow_image = ImageReader::open(drop_shadow_path)
            .ok()
            .and_then(|r| r.decode().ok())
            .map(|img| img.to_rgba8())
            .unwrap_or_else(|| {
                let shadow = misc::generate_drop_shadow(&foreground, &mut rng);
                shadow.save(drop_shadow_path).unwrap();
                shadow
            });
        imageops::overlay(&mut base, &drop_shadow_image, 0, 0);
    }

    imageops::overlay(&mut base, &foreground, 0, 0);

    base
}

fn generate_background(
    artwork: &RgbaImage,
    background_config: BackgroundConfig,
    display_geometry: Size,
    artwork_size: u32,
    rng: &mut SmallRng,
    app_paths: &AppPaths,
) -> RgbaImage {
    let [width, height] = display_geometry;
    let resized_artwork = || misc::fast_resize(artwork, width, height);

    let add_blur = |image, blur| {
        if let Some(radius) = blur {
            misc::add_blur(DynamicImage::from(image), radius).to_rgba8()
        } else {
            image
        }
    };

    let background = match background_config {
        BackgroundConfig::SolidColor { color } => {
            let [r, g, b] = color;
            RgbaImage::from_pixel(width, height, Rgba([r, g, b, 255]))
        }
        BackgroundConfig::LinearGradient { color1, color2 } => {
            DynamicImage::from(gradient::linear(display_geometry, color1, color2)).to_rgba8()
        }
        BackgroundConfig::RadialGradient { color1, color2 } => DynamicImage::from(
            gradient::radial(display_geometry, color1, color2, artwork_size),
        )
        .to_rgba8(),
        BackgroundConfig::ColoredNoise {
            color1,
            color2,
            n_colors,
            blur_radius,
        } => {
            let seed: u32 = rng.random();
            add_blur(
                DynamicImage::from(noise::colored(
                    display_geometry,
                    color1,
                    color2,
                    n_colors,
                    seed,
                ))
                .to_rgba8(),
                blur_radius,
            )
        }
        BackgroundConfig::Lowpoly { n_samples } => {
            geometrize::lowpoly(resized_artwork(), n_samples)
        }
        BackgroundConfig::Voronoi { n_samples } => {
            geometrize::voronoi(resized_artwork(), n_samples)
        }
        BackgroundConfig::Pointillist { n_samples } => {
            geometrize::pointillist(resized_artwork(), n_samples)
        }
        BackgroundConfig::Shapes { n_samples } => {
            geometrize::shapes(resized_artwork(), n_samples, rng)
        }
        BackgroundConfig::AlbumArt { blur_radius } => add_blur(resized_artwork(), blur_radius),
        BackgroundConfig::DefaultWallpaper { blur_radius } => {
            let default_wallpaper = ImageReader::open(&app_paths.default_wallpaper)
                .unwrap()
                .decode()
                .unwrap()
                .to_rgba8();
            let resized =
                misc::resize_default_wallpaper(default_wallpaper, display_geometry, app_paths);
            add_blur(resized, blur_radius)
        }
    };

    background
}

fn generate_foreground(
    artwork: RgbaImage,
    foreground_config: &ForegroundConfig,
    display_geometry: &Size,
    available_geometry: &Rect,
) -> RgbaImage {
    let ForegroundConfig {
        size: artwork_size,
        rounded_corners,
        panels,
        ..
    } = foreground_config;

    let apply_rounded_corners = |img: &mut RgbaImage| {
        if *rounded_corners {
            misc::round_corners(img, CORNER_RADIUS_FRACTION);
        }
    };

    let panel_images: Vec<_> = panels
        .into_iter()
        .map(|panel| {
            let mut curr_panel = match panel {
                Panel::AlbumArtPanel => misc::fast_resize(&artwork, *artwork_size, *artwork_size),
                Panel::TrackDetailsPanel {
                    track_name,
                    artist_names,
                    color,
                    text_scale
                } => track_details::track_details(
                    track_name.clone(),
                    artist_names.clone(),
                    *color,
                    text_scale.into_inner(),
                    *artwork_size,
                ),
                Panel::SpotifyCodePanel { image } => image.to_image(),
            };
            apply_rounded_corners(&mut curr_panel);
            curr_panel
        })
        .collect();

    let mut foreground_height = panel_images.iter().map(|image| image.height()).sum();

    let spacing = display_geometry[1] / SPACING_DIVISOR;
    foreground_height += panel_images.iter().count().saturating_sub(1) as u32 * spacing;
    let [w, h, off_x, off_y] = available_geometry;

    let [x, mut y] = misc::center_position(
        [*w, *h],
        [*artwork_size, foreground_height],
        [*off_x as i64, *off_y as i64],
    );

    // create transparent base
    let mut base = RgbaImage::from_pixel(display_geometry[0], display_geometry[1], Rgba([0; 4]));

    for panel_image in panel_images {
        imageops::overlay(&mut base, &panel_image, x, y);
        y += (panel_image.height() + spacing) as i64
    }

    base
}
