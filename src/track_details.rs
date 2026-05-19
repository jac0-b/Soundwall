use crate::Color;
use ab_glyph::{Font, FontRef, PxScale, ScaleFont};
use image::{Rgba, RgbaImage};
use imageproc::drawing::draw_text_mut;

pub fn track_details(
    track_name: String,
    artist_names: Vec<String>,
    color: Color,
    text_scale: f64,
    width: u32,
) -> RgbaImage {
    let height = width / 4;

    let mut colored_box =
        RgbaImage::from_pixel(width, height, Rgba([color[0], color[1], color[2], 255]));

    let poppins_reg =
        FontRef::try_from_slice(include_bytes!("../font/Poppins/Poppins-Regular.ttf")).unwrap();
    let poppins_bold =
        FontRef::try_from_slice(include_bytes!("../font/Poppins/Poppins-Bold.ttf")).unwrap();

    let title_text_size = (width as f32 * 45.0 / 600.0) * text_scale as f32;
    let artist_text_size = title_text_size * 3.5 / 4.0;
    let padding = (width as f32 * 30.0 / 600.0) as i32;
    let [r, g, b] = text_color(color);

    let max_width = width as f32 - 2.0 * padding as f32;

    draw_text_mut(
        &mut colored_box,
        Rgba([r, g, b, 255]),
        padding,
        (height / 2) as i32 - title_text_size as i32,
        title_text_size,
        &poppins_bold,
        &truncate_with_ellipsis(&poppins_bold, &track_name, title_text_size, max_width),
    );

    draw_text_mut(
        &mut colored_box,
        Rgba([r, g, b, 255]),
        padding,
        (height / 2) as i32,
        artist_text_size,
        &poppins_reg,
        &truncate_with_ellipsis(
            &poppins_reg,
            &artist_names.join(", "),
            artist_text_size,
            max_width,
        ),
    );

    colored_box
}

fn truncate_with_ellipsis(font: &FontRef, text: &str, scale: f32, max_width: f32) -> String {
    let scale: PxScale = scale.into();
    let scaled = font.as_scaled(scale);

    let ellipsis_width: f32 = "..."
        .chars()
        .map(|c| scaled.h_advance(scaled.glyph_id(c)))
        .sum();

    let mut width = 0.0_f32;

    for (i, ch) in text.char_indices() {
        width += scaled.h_advance(scaled.glyph_id(ch));

        if width > max_width - ellipsis_width {
            return format!("{}...", &text[..i].trim_end());
        }
    }

    text.to_string()
}

pub fn text_color(color: Color) -> Color {
    let srgb_to_lin = |color_channel: f32| {
        let normalised_cc = color_channel / 255.0;
        if normalised_cc <= 0.04045 {
            normalised_cc / 12.92
        } else {
            ((normalised_cc + 0.055) / 1.055).powf(2.4)
        }
    };

    let luminance =
        |sr, sg, sb| 0.2126 * srgb_to_lin(sr) + 0.7152 * srgb_to_lin(sg) + 0.0722 * srgb_to_lin(sb);

    let perceived_lightness = |luminance: f32| {
        if luminance <= 0.008856 {
            luminance * 903.3
        } else {
            luminance.powf(1.0 / 3.0) * 116.0 - 16.0
        }
    };

    let [sr, sg, sb] = [color[0] as f32, color[1] as f32, color[2] as f32];

    let y = luminance(sr, sg, sb);
    let l_star = perceived_lightness(y);

    if l_star < 50.0 {
        [255, 255, 255]
    } else {
        [0, 0, 0]
    }
}
