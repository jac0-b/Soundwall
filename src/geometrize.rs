use image::{Rgba, RgbaImage, imageops, DynamicImage};
use geometrize::{Geometrize, Style};
use rand::{Rng, RngExt, seq::IteratorRandom};

pub fn lowpoly(image: RgbaImage, n_samples: u32) -> RgbaImage {
    Geometrize::new(&image.into())
    .with_num_samples(n_samples)
    .unwrap()
    .render(&Style::Lowpoly)
    .unwrap()
}

pub fn voronoi(image: RgbaImage, n_samples: u32) -> RgbaImage {
    let (sum, count) = image
        .pixels()
        .fold(([0u32; 4], 0u32), |(acc, n), p| {
            (
                [
                    acc[0] + p.0[0] as u32,
                    acc[1] + p.0[1] as u32,
                    acc[2] + p.0[2] as u32,
                    acc[3] + p.0[3] as u32,
                ],
                n + 1,
            )
        });
    let color = Rgba(sum.map(|c| (c / count) as u8));

    let mut canvas =
        RgbaImage::from_pixel(image.width(), image.height(), color);
    let voronoi = Geometrize::new(&DynamicImage::ImageRgba8(image))
        .with_num_samples(n_samples)
        .unwrap()
        .render(&Style::Voronoi)
        .unwrap();
    imageops::overlay(&mut canvas, &voronoi, 0, 0);
    canvas
}

pub fn pointillist(image: RgbaImage, n_samples: u32) -> RgbaImage {
    Geometrize::new(&image.into())
    .with_num_samples(n_samples)
    .unwrap()
    .render(&Style::pointillist(0.3))
    .unwrap()
}


pub fn shapes(image: RgbaImage, n_samples: u32, mut rng: &mut impl Rng) -> RgbaImage {
    let amount: usize = rng.random_range(1..=4);

    let all = vec![
        geometrize::shape::ShapeKind::polygon(3),
        geometrize::shape::ShapeKind::polygon(4),
        geometrize::shape::ShapeKind::polygon(5),
        geometrize::shape::ShapeKind::circle(),
    ];

    // avoid repeating pointillist style randomly
    let shapes = all
        .into_iter()
        .take(if amount == 1 { 3 } else { 4 })
        .sample(&mut rng, amount);

    geometrize::Geometrize::new(&image.into())
        .with_num_samples(n_samples)
        .unwrap()
        .render(&geometrize::Style::Custom { shapes, noise: 0.0 })
        .unwrap()
}