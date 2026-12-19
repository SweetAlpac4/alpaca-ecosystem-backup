use crate::ffi::*;
use std::ptr::null_mut;

const INK: u32 = 0x462936;
pub const FUR: u32 = 0xffc481;
const STRIPE: u32 = 0xe78a51;
const CREAM: u32 = 0xffedcd;
const PINK: u32 = 0xff9196;
const WHITE: u32 = 0xfff8eb;
type Rect = (f64, f64, f64, f64);

unsafe fn blocks(cr: Ptr, rgb: u32, rects: &[Rect]) {
    cairo_set_source_rgb(
        cr,
        (rgb >> 16) as f64 / 255.,
        ((rgb >> 8) & 255) as f64 / 255.,
        (rgb & 255) as f64 / 255.,
    );
    for &(x, y, w, h) in rects {
        cairo_rectangle(cr, x, y, w, h);
    }
    cairo_fill(cr);
}

unsafe fn sprite(cr: Ptr, x: f64, y: f64, pixels: &[&str], palette: &[(u8, u32)]) {
    for (row, line) in pixels.iter().enumerate() {
        for (column, code) in line.bytes().enumerate() {
            if code != b'.' {
                let color = palette.iter().find(|pair| pair.0 == code).unwrap().1;
                blocks(cr, color, &[(x + column as f64, y + row as f64, 1., 1.)]);
            }
        }
    }
}

unsafe fn pixel_box(cr: Ptr, x: f64, y: f64, w: f64, h: f64, color: u32, corner: f64) {
    blocks(
        cr,
        color,
        &[
            (x + corner, y, w - 2. * corner, h),
            (x, y + corner, w, h - 2. * corner),
        ],
    );
}

// One drawing unit is four logical pixels. Input and paint use identical spans.
fn silhouette(w: f64, h: f64, mut emit: impl FnMut(Rect)) {
    for rect in [
        (0., 22., 2., 1.),
        (w - 2., 22., 2., 1.),
        (1., 27., 1., 1.),
        (w - 2., 27., 1., 1.),
    ] {
        emit(rect)
    }
    let ears = [
        (0., 12., 16.),
        (1., 10., 19.),
        (3., 9., 22.),
        (5., 8., 25.),
        (7., 8., 28.),
        (9., 7., 31.),
        (11., 0., 0.),
    ];
    for pair in ears.windows(2) {
        let (y, left, right) = pair[0];
        for x in [left, w - right] {
            emit((x, y, right - left, pair[1].0 - y))
        }
    }
    let sides = [
        (11., 7.),
        (14., 6.),
        (16., 4.),
        (18., 3.),
        (21., 2.),
        (h - 8., 3.),
        (h - 6., 4.),
        (h - 5., 6.),
        (h - 4., 8.),
        (h - 3., 12.),
    ];
    for pair in sides.windows(2) {
        let (y, left) = pair[0];
        emit((left, y, w - 2. * left, pair[1].0 - y));
    }
    for x in [13., w - 27.] {
        emit((x, h - 3., 14., 2.));
        emit((x + 2., h - 1., 10., 1.));
    }
}

pub unsafe extern "C" fn resize(widget: Ptr, w: i32, h: i32, _: Ptr) {
    let region = cairo_region_create();
    let px = |v: f64| (v * 4.).round_ties_even() as i32;
    silhouette(w as f64 / 4., h as f64 / 4., |(x, y, w, h)| {
        cairo_region_union_rectangle(region, &Rectangle(px(x), px(y), px(w), px(h)));
    });
    gdk_surface_set_input_region(
        gtk_native_get_surface(gtk_widget_get_native(widget)),
        region,
    );
    cairo_region_destroy(region);
}

unsafe fn side(cr: Ptr, middle: f64, bottom: f64) {
    blocks(
        cr,
        FUR,
        &[
            (12.0, 1.0, 4.0, 1.0),
            (11.0, 2.0, 8.0, 2.0),
            (10.0, 4.0, 12.0, 2.0),
            (9.0, 6.0, 16.0, 2.0),
            (9.0, 8.0, 19.0, 2.0),
            (8.0, 10.0, 23.0, 2.0),
            (8.0, 12.0, middle - 8.0, 3.0),
            (7.0, 15.0, middle - 7.0, 2.0),
            (5.0, 17.0, middle - 5.0, 2.0),
            (4.0, 19.0, middle - 4.0, 3.0),
            (3.0, 22.0, middle - 3.0, bottom - 31.0),
        ],
    );
    blocks(
        cr,
        CREAM,
        &[
            (12.0, 1.0, 4.0, 1.0),
            (11.0, 2.0, 2.0, 2.0),
            (10.0, 4.0, 2.0, 2.0),
            (9.0, 6.0, 2.0, 4.0),
            (8.0, 10.0, 1.0, 4.0),
            (31.0, 12.0, middle - 31.0, 1.0),
        ],
    );
    blocks(
        cr,
        0xc86a53,
        &[
            (13.0, 5.0, 3.0, 2.0),
            (12.0, 7.0, 7.0, 2.0),
            (11.0, 9.0, 11.0, 5.0),
            (10.0, 12.0, 15.0, 3.0),
        ],
    );
    blocks(
        cr,
        PINK,
        &[
            (13.0, 7.0, 3.0, 2.0),
            (12.0, 9.0, 7.0, 2.0),
            (11.0, 11.0, 11.0, 4.0),
        ],
    );
    blocks(
        cr,
        0xffb3a2,
        &[(13.0, 10.0, 2.0, 2.0), (12.0, 12.0, 6.0, 2.0)],
    );
    blocks(
        cr,
        FUR,
        &[
            (10.0, 14.0, 6.0, 2.0),
            (14.0, 13.0, 3.0, 2.0),
            (20.0, 14.0, 6.0, 2.0),
        ],
    );
    blocks(
        cr,
        STRIPE,
        &[
            (middle - 10.0, 12.0, 4.0, 2.0),
            (middle - 9.0, 14.0, 2.0, 1.0),
            (middle - 2.0, 12.0, 2.0, 3.0),
            (middle - 1.0, 15.0, 1.0, 1.0),
            (4.0, 20.0, 8.0, 2.0),
            (12.0, 20.0, 3.0, 1.0),
            (3.0, 24.0, 7.0, 2.0),
            (10.0, 24.0, 2.0, 1.0),
        ],
    );
    blocks(
        cr,
        CREAM,
        &[
            (middle - 6.0, 21.0, 6.0, 1.0),
            (middle - 8.0, 22.0, 8.0, 1.0),
            (middle - 10.0, 23.0, 10.0, 4.0),
            (middle - 9.0, 27.0, 9.0, 2.0),
        ],
    );
    sprite(
        cr,
        middle - 16.0,
        17.0,
        &[".###.", "##w##", "#ww##", "#####", "###b#", ".###."],
        &[(b'#', INK), (b'w', WHITE), (b'b', 0x93535a)],
    );
    blocks(cr, 0xf38a78, &[(middle - 23.0, 23.0, 8.0, 2.0)]);
    blocks(
        cr,
        0xffb8a0,
        &[
            (middle - 22.0, 23.0, 2.0, 1.0),
            (middle - 19.0, 23.0, 1.0, 1.0),
        ],
    );
    blocks(
        cr,
        INK,
        &[
            (middle - 5.0, 24.0, 1.0, 1.0),
            (middle - 4.0, 25.0, 3.0, 1.0),
            (middle - 1.0, 24.0, 1.0, 1.0),
            (middle - 2.0, 22.0, 2.0, 1.0),
            (middle - 1.0, 23.0, 1.0, 1.0),
            (middle - 2.0, 26.0, 1.0, 1.0),
            (middle - 1.0, 27.0, 1.0, 1.0),
        ],
    );
    blocks(cr, PINK, &[(middle - 1.0, 25.0, 1.0, 2.0)]);
    blocks(
        cr,
        INK,
        &[
            (0.0, 22.0, 6.0, 1.0),
            (6.0, 23.0, 9.0, 1.0),
            (1.0, 27.0, 6.0, 1.0),
            (7.0, 26.0, 8.0, 1.0),
        ],
    );
    blocks(
        cr,
        STRIPE,
        &[
            (3.0, 30.0, 2.0, bottom - 39.0),
            (4.0, bottom - 9.0, middle - 4.0, 2.0),
            (5.0, bottom - 7.0, middle - 5.0, 1.0),
            (7.0, bottom - 6.0, middle - 7.0, 1.0),
            (9.0, bottom - 5.0, middle - 9.0, 1.0),
        ],
    );
    blocks(cr, FUR, &[(5.0, bottom - 9.0, middle - 5.0, 2.0)]);
    for y in [37., ((bottom + 24.) / 2.).floor(), bottom - 18.] {
        blocks(
            cr,
            0xcb7052,
            &[(3.0, y, 3.0, 2.0), (3.0, y + 2.0, 2.0, 1.0)],
        );
    }
    pixel_box(cr, 13.0, bottom - 8.0, 14.0, 8.0, INK, 2.0);
    pixel_box(cr, 14.0, bottom - 7.0, 12.0, 6.0, CREAM, 1.0);
    blocks(
        cr,
        0xdc9271,
        &[
            (17.0, bottom - 3.0, 1.0, 2.0),
            (22.0, bottom - 3.0, 1.0, 2.0),
        ],
    );
}

unsafe fn frame(cr: Ptr, width: f64, height: f64, panel_color: u32) {
    cairo_scale(cr, 4., 4.);
    let (width, height) = (width / 4., height / 4.);
    silhouette(width, height, |rect| blocks(cr, INK, &[rect]));
    for flipped in [false, true] {
        cairo_save(cr);
        if flipped {
            cairo_translate(cr, width, 0.);
            cairo_scale(cr, -1., 1.);
        }
        side(cr, width / 2., height);
        cairo_restore(cr);
    }
    pixel_box(cr, 6.0, 29.0, width - 12.0, height - 37.0, INK, 2.0);
    pixel_box(cr, 7.0, 30.0, width - 14.0, height - 39.0, CREAM, 1.0);
    pixel_box(cr, 8.0, 31.0, width - 16.0, height - 41.0, panel_color, 1.0);
    for x in [19., width - 31.] {
        sprite(
            cr,
            x,
            26.0,
            &[
                "...######...",
                ".##cccccc##.",
                "#ccwwwwwwcc#",
                "#cwwwwwwwwc#",
                "#cwwwwwwwwc#",
                "#ccwswwswcc#",
                ".#ccsccscc#.",
                "..########..",
            ],
            &[(b'#', INK), (b'c', CREAM), (b'w', WHITE), (b's', 0xdb9575)],
        );
    }
}

unsafe fn kitten(cr: Ptr, w: i32, h: i32, coat: u32) {
    let scale = (w / 13).min(h / 10);
    if scale < 1 {
        return;
    }
    cairo_translate(
        cr,
        ((w - 13 * scale) / 2) as f64,
        ((h - 10 * scale) / 2) as f64,
    );
    cairo_scale(cr, scale as f64, scale as f64);
    sprite(
        cr,
        0.0,
        0.0,
        &[
            ".##.......##.",
            ".#f##...##f#.",
            ".#pf#####fp#.",
            ".#ffffsffff#.",
            "#fffffsfffff#",
            "#ff#fffff#ff#",
            "#ff#fwwwf#ff#",
            "#fppww#wwppf#",
            ".##wwwwwww##.",
            "...#######...",
        ],
        &[
            (b'#', INK),
            (b'f', coat),
            (b's', 0x98645d),
            (b'p', PINK),
            (b'w', CREAM),
        ],
    );
}

// The sleeping tabby sits on the memory module in the system inspector.
unsafe fn sleeping_cat(cr: Ptr, width: i32, height: i32) {
    let scale = (width / 56).min(height / 31).max(1);
    cairo_translate(
        cr,
        ((width - 56 * scale) / 2) as f64,
        ((height - 31 * scale) / 2) as f64,
    );
    cairo_scale(cr, scale as f64, scale as f64);
    sprite(
        cr,
        0.,
        0.,
        &[
            "...........................o........hh.hh...............",
            "...........................o.......hwhhhhh..............",
            ".........................ooWoo.....hhhhhhh..............",
            "...........................o...o....hhhhh...............",
            ".......##...............##.o.........hhh................",
            "..o....#f##...........##f#............h.................",
            "..o....#fff###########fff#..............................",
            "ooWoo..#fppff#fsfsf#ffppf##############.................",
            "..o....#fpppfffsfsfffpppf#fffssffssffff###........o.....",
            "..o...#fffpffffsfsffffpfff#fssffffssffffff##......o.....",
            "......#ffffffffsfsffffffff#ssffffffssfffffff#...ooWoo...",
            ".....#fffffffffffffffffffff#sffffffssffffffff#....o.....",
            ".....#fffffffffffffffffffff#ffffffffsfffffffff#...o.....",
            ".....#ff#fff#fffffff#fff#ff#ffffffffffffffffff#.........",
            ".....#fff###fffwwwfff###fff#fffffffffffffffffff#........",
            ".....#fpppfffwww#wwwfffpppf#fffffffffffffsssssff#.......",
            ".....#ffppffwwww#wwwwffppff#fffffffffffssssssfff#.....o.",
            "......#ffffwww##w##wwwffff#fffffffffffsss#########......",
            ".......#f#####wwwwwww#####fffffffffffff##fffffffff##....",
            "........#wwwww#wwwww#wwwww#fffffffffff#fffssfffssfff#...",
            "....#####wwwww#lllll#wwwww#ssssssssss#fffssfffssffff#...",
            "...#llll#swfwf#lllll#swfwf############fffssfffssffff#...",
            "...#ggggg#####ggggggg#####gggggggggggg##fff###fffff##...",
            "...#g#dddddd#g#dddddd#g#dddddd#g#dddddd####dddd####g#...",
            "...#g#vvvvvv#g#vvvvvv#g#vvvvvv#g#vvvvvv#g#vvvvvv#ggg#...",
            "...#g#vvvvvv#g#vvvvvv#g#vvvvvv#g#vvvvvv#g#vvvvvv#ggg#...",
            "...#g#vvvvvv#g#vvvvvv#g#vvvvvv#g#vvvvvv#g#vvvvvv#ggg#...",
            "...#g########g########g########g########g########ggg#...",
            "...#aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa#...",
            "...#y#y#y#y#y#y#y#y#y#y#y###y#y#y#y#y#y#y#y#y#y#y#y##...",
            "....################################################....",
        ],
        &[
            (b'#', INK),
            (b'f', FUR),
            (b's', STRIPE),
            (b'p', PINK),
            (b'w', CREAM),
            (b'W', WHITE),
            (b'h', 0xea6572),
            (b'o', 0xf5a33b),
            (b'g', 0x77c1ad),
            (b'l', 0xb3ead0),
            (b'a', 0x4c968d),
            (b'd', 0x867790),
            (b'v', 0x57465e),
            (b'y', 0xffc967),
        ],
    );
}

pub const PART_COLORS: [u32; 7] = [
    0xf27865, 0x4eafa0, 0xab8cda, 0xedaa49, 0x6a9cd2, 0xbd8988, 0xd9c6b5,
];

const RADIUS: f64 = 0.41;
const STROKE: f64 = 0.145;

// Clockwise from twelve o'clock. Painting and hit testing share the same gaps.
fn slices(fractions: [f64; 7]) -> impl Iterator<Item = (usize, f64, f64)> {
    let mut angle = 0.;
    fractions
        .into_iter()
        .enumerate()
        .filter_map(move |(i, share)| {
            if share <= 0. {
                return None;
            }
            let arc = share * std::f64::consts::TAU;
            let gap = if share < 1. {
                (arc * 0.12).min(0.017)
            } else {
                0.
            };
            let start = angle;
            angle += arc;
            Some((i, start + gap, angle - gap))
        })
}

pub fn ring_part(fractions: [f64; 7], w: i32, h: i32, x: f64, y: f64) -> Option<usize> {
    let dx = x - w as f64 * 0.5;
    let dy = y - h as f64 * 0.5;
    let size = w.min(h) as f64;
    if size <= 0. || (dx.hypot(dy) / size - RADIUS).abs() > STROKE * 0.5 {
        return None;
    }
    let angle = dx.atan2(-dy).rem_euclid(std::f64::consts::TAU);
    slices(fractions)
        .find(|&(_, from, to)| (from..to).contains(&angle))
        .map(|(i, ..)| i)
}

unsafe fn ring(cr: Ptr, w: i32, h: i32, fractions: [f64; 7], hover: Option<usize>) {
    use std::f64::consts::FRAC_PI_2;

    let size = w.min(h) as f64;
    for (i, start, end) in slices(fractions) {
        let color = PART_COLORS[i];
        cairo_set_line_width(
            cr,
            size * if hover == Some(i) {
                STROKE + 0.026
            } else {
                STROKE
            },
        );
        cairo_set_source_rgb(
            cr,
            (color >> 16) as f64 / 255.,
            ((color >> 8) & 255) as f64 / 255.,
            (color & 255) as f64 / 255.,
        );
        cairo_arc(
            cr,
            w as f64 * 0.5,
            h as f64 * 0.5,
            size * RADIUS,
            start - FRAC_PI_2,
            end - FRAC_PI_2,
        );
        cairo_stroke(cr);
    }
}

#[cfg(test)]
mod ring_tests {
    use super::*;

    #[test]
    fn ring_hits_only_colored_arcs_including_thin_slices() {
        let parts = [0.25, 0., 0.0001, 0.25, 0.1, 0.2, 0.1999];
        let hit = |x, y| ring_part(parts, 300, 200, x, y);
        for (i, from, to) in slices(parts) {
            let mid = (from + to) / 2.;
            assert_eq!(hit(150. + 82. * mid.sin(), 100. - 82. * mid.cos()), Some(i));
        }
        assert_eq!(hit(150., 100.), None); // center
        assert_eq!(hit(150., 18.), None); // separator
        assert_eq!(hit(252., 100.), None); // outside
        assert_eq!(hit(208., 42.), Some(0));
        assert_eq!(hit(92., 42.), Some(6));
        assert_eq!(ring_part([0.; 7], 300, 200, 208., 42.), None);
    }
}

unsafe fn bow(cr: Ptr, w: i32, h: i32) {
    cairo_translate(cr, ((w - 54) / 2) as f64, ((h - 30) / 2) as f64);
    cairo_scale(cr, 2., 2.);
    for flipped in [false, true] {
        cairo_save(cr);
        if flipped {
            cairo_translate(cr, 27., 0.);
            cairo_scale(cr, -1., 1.);
        }
        sprite(
            cr,
            0.0,
            0.0,
            &[
                "..###......",
                ".#www##....",
                "#wppppp##..",
                "#wppppppp##",
                "#wpppppppp#",
                "#pppppppsss",
                "#pppssspppp",
                "#pppppppppp",
                "#pppppppppp",
                "#pppssspppp",
                "#sppppppsss",
                "#sppppppp##",
                "#sspppp##..",
                ".#sss##....",
                "..###......",
            ],
            &[
                (b'#', INK),
                (b'p', PINK),
                (b's', 0xce586a),
                (b'w', 0xffc6b9),
            ],
        );
        cairo_restore(cr);
    }
    pixel_box(cr, 8.0, 2.0, 11.0, 11.0, INK, 1.0);
    pixel_box(cr, 9.0, 3.0, 9.0, 9.0, PINK, 1.0);
}

unsafe fn meter(cr: Ptr, width: i32, height: i32, fraction: f64) {
    let step = (width + 3) as f64 / 20.;
    let h = height as f64;
    for cell in 0..20 {
        let i = cell as f64;
        let x = (i * step).round_ties_even();
        let size = ((i + 1.) * step).round_ties_even() - x - 3.;
        blocks(cr, 0x75505a, &[(x, 0., size, h)]);
        let filled = (size * (fraction * 20. - i).clamp(0., 1.)).round_ties_even();
        if filled > 0. {
            blocks(cr, 0xff927e, &[(x, 0., filled, h)]);
            blocks(cr, 0xffcb98, &[(x, 0., filled, 3.)]);
            blocks(cr, 0xdc6d71, &[(x, h - 3., filled, 3.)]);
        }
    }
}

unsafe fn cross(widget: Ptr, cr: Ptr, w: i32, h: i32) {
    let mut color = Rgba::default();
    gtk_widget_get_color(widget, &mut color);
    cairo_set_source_rgba(
        cr,
        color.r.into(),
        color.g.into(),
        color.b.into(),
        color.a.into(),
    );
    cairo_translate(cr, ((w - 14) / 2) as f64, ((h - 14) / 2) as f64);
    cairo_scale(cr, 2., 2.);
    for row in 0..7 {
        let y = row as f64;
        cairo_rectangle(cr, y, y, 1., 1.);
        cairo_rectangle(cr, 6. - y, y, 1., 1.);
    }
    cairo_fill(cr);
}

unsafe fn trend(cr: Ptr, width: i32, height: i32, values: &[(f64, f64)], color: u32) {
    let r = (color >> 16) as f64 / 255.;
    let g = ((color >> 8) & 255) as f64 / 255.;
    let b = (color & 255) as f64 / 255.;
    let mut points = values.iter().map(|&(time, value)| {
        (
            4. + time * (width - 8) as f64,
            5. + (1. - value) * (height - 10) as f64,
        )
    });
    let Some((first, y)) = points.next() else {
        return;
    };
    cairo_move_to(cr, first, y);
    let mut last = (first, y);
    for (x, y) in points {
        cairo_line_to(cr, x, y);
        last = (x, y);
    }
    cairo_set_source_rgb(cr, r, g, b);
    cairo_set_line_width(cr, 2.5);
    cairo_stroke_preserve(cr);
    cairo_line_to(cr, last.0, height as f64);
    cairo_line_to(cr, first, height as f64);
    cairo_set_source_rgba(cr, r, g, b, 0.14);
    cairo_fill(cr);
    cairo_arc(cr, last.0, last.1, 3., 0., std::f64::consts::TAU);
    cairo_set_source_rgb(cr, r, g, b);
    cairo_fill(cr);
}

pub enum Art {
    Frame(u32),
    Kitten(u32),
    SleepingCat,
    Ring([f64; 7], Option<usize>),
    Trend(Vec<(f64, f64)>, u32),
    Dismiss,
    Cross,
    Meter(f64),
}

// One surface per drawing area. GTK retains the node between snapshots.
// The cross follows CSS hover state, so paint just that glyph dynamically.
struct Cache {
    art: Art,
    size: (i32, i32),
    surface: Ptr,
}

impl Drop for Cache {
    fn drop(&mut self) {
        if !self.surface.is_null() {
            unsafe { cairo_surface_destroy(self.surface) }
        }
    }
}

unsafe extern "C" fn release(data: Ptr) {
    drop(Box::from_raw(data.cast::<Cache>()));
}

unsafe extern "C" fn draw(widget: Ptr, cr: Ptr, w: i32, h: i32, data: Ptr) {
    let cache = &mut *data.cast::<Cache>();
    if let Art::Ring(fractions, hover) = cache.art {
        return ring(cr, w, h, fractions, hover);
    }
    if let Art::Trend(ref points, color) = cache.art {
        return trend(cr, w, h, points, color);
    }
    cairo_set_antialias(cr, 1);
    match cache.art {
        Art::Meter(value) => return meter(cr, w, h, value),
        Art::Cross => return cross(widget, cr, w, h),
        _ => {}
    }
    if cache.size != (w, h) {
        if !cache.surface.is_null() {
            cairo_surface_destroy(cache.surface);
        }
        cache.size = (w, h);
        cache.surface = cairo_image_surface_create(0, w, h);
        let layer = cairo_create(cache.surface);
        cairo_set_antialias(layer, 1);
        match cache.art {
            Art::Frame(panel) => frame(layer, w as f64, h as f64, panel),
            Art::Kitten(coat) => kitten(layer, w, h, coat),
            Art::SleepingCat => sleeping_cat(layer, w, h),
            Art::Dismiss => bow(layer, w, h),
            _ => unreachable!(),
        }
        cairo_destroy(layer);
    }
    cairo_set_source_surface(cr, cache.surface, 0., 0.);
    cairo_paint(cr);
    if matches!(cache.art, Art::Dismiss) {
        cross(widget, cr, w, h);
    }
}

pub unsafe fn set(widget: Ptr, art: Art) {
    let data = Box::new(Cache {
        art,
        size: (-1, -1),
        surface: null_mut(),
    });
    gtk_drawing_area_set_draw_func(widget, draw, Box::into_raw(data).cast(), Some(release));
}

pub unsafe fn area(w: i32, h: i32, art: Art) -> Ptr {
    let widget = gtk_drawing_area_new();
    gtk_drawing_area_set_content_width(widget, w);
    gtk_drawing_area_set_content_height(widget, h);
    gtk_widget_set_can_target(widget, 0);
    set(widget, art);
    widget
}
