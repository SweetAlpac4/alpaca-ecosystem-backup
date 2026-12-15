//! Hand-pixelled Mayrell. Two square pixels share one terminal cell. Unpainted
//! halves keep the terminal background, even in tmux without image passthrough.
use ratatui::{buffer::Buffer, layout::Rect, style::Color};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Pose {
    Idle,
    Sleep,
    Thinking,
    Searching,
    Editing,
    Running,
    Testing,
    Approval,
    Error,
    Done,
    Tired,
    Disconnected,
}

fn ink(pixel: u8) -> Color {
    let rgb = match pixel {
        b'o' => 0x47304f, // plum outline and leafy green fleece
        b'd' => 0x165457,
        b't' => 0x208766,
        b'g' => 0x35b767,
        b'n' => 0x53cd6f,
        b'l' => 0x7ddb58,
        b'y' => 0xc1f473,
        b'w' => 0xfffcf4, // ears, face and blush
        b'c' => 0xfff1d5,
        b's' => 0xf9c493,
        b'p' => 0xff908d,
        b'x' => 0x3c213b, // eyes and muzzle
        b'm' => 0x89405e,
        b'e' => 0xd76980,
        b'h' => 0xfff7ad, // flowers and gold trim
        b'a' => 0xffbf39,
        b'f' => 0xfe7440,
        b'r' => 0xcd3a48,
        b'b' => 0xaf4a24,
        b'u' => 0x314269, // accessories
        b'i' => 0x5186b6,
        b'k' => 0x90dfe8,
        b'q' => 0x887196,
        b'j' => 0xa4d69b,
        b'v' => 0xceb2eb,
        b'z' => 0x29233e,
        b'.' | 0 => return Color::Reset,
        _ => unreachable!("unknown sprite colour"),
    };
    Color::Rgb((rgb >> 16) as u8, (rgb >> 8) as u8, rgb as u8)
}

#[derive(Default)]
struct Sprite([[u8; 30]; 28]);

impl Sprite {
    fn stamp(&mut self, x: usize, y: usize, rows: &[&str]) {
        for (dy, row) in rows.iter().enumerate() {
            for (dx, value) in row.bytes().enumerate() {
                if value != b'.' {
                    self.0[y + dy][x + dx] = value;
                }
            }
        }
    }

    fn portrait(&mut self, pose: Pose, tick: usize) {
        let bob = [0, 1, 1, 0][tick % 4];
        let sway = [0, 0, 1, 1, 2, 2, 1, 1][tick % 8];
        self.stamp(
            0,
            0,
            &[
                "......oo.............oo......",
                ".....owco...........ocwo.....",
                ".....owpco.ooooooo.ocpwo.....",
                ".....ocpsooyyyyyyyoospco.....",
                "......osslylylllylylsso......",
                ".....oatglyyllnllyylgtao.....",
                "....oaafogggggggggggofaao....",
                "...ofahafogttgggttgofahafo...",
                "...orafrotccctttccctorfaro...",
                "...otrrtgccwwcccwwccgtrrto...",
                "...oyltccxxcccccccxxcctlyo...",
                "..olygcccxecccccccexcccgylo..",
                "..olngcccxxccxxxccxxcccgnlo..",
                "..onggcppmmcccxcccmmppcggno..",
                "..onggcssccccxcxccccsscggno..",
                "..ogggtscccccccccccccstgggo..",
                "..oggggtssssssssssssstggggo..",
                "..otgllggtttttttttttggllgto..",
                "...oggyngggggggggggggnyggo...",
                "...otggngggnlgnglngggnggto...",
                "....ogagtgnngggggnngtgago....",
                "....oahfttgttgggttgttfhao....",
                ".....oftggggtfaftggggtfo.....",
                "......ottggtfahaftggtto......",
                ".......odtttgfafgtttdo.......",
                ".......ocoodtttttdooco.......",
                ".......osso.ooooo.osso.......",
                "........oo.........oo........",
            ],
        );

        // Each eye has room for a three-pixel arc when the lids close.
        let lids: &[&str] = match pose {
            Pose::Sleep | Pose::Disconnected => {
                &["ccc.....ccc", "ccc.....ccc", "xcx.....xcx", "cxc.....cxc"]
            }
            Pose::Done => &["ccc.....ccc", "cxc.....cxc", "xcx.....xcx", "ccc.....ccc"],
            Pose::Tired => &["ccc.....ccc", "xxx.....xxx", "cmc.....cmc", "ccc.....ccc"],
            Pose::Error => &["ccc.....ccc", "xcc.....ccx", "cxx.....xxc", "xcc.....ccx"],
            _ if tick == 19 => &["ccc.....ccc", "ccc.....ccc", "xxx.....xxx", "ccc.....ccc"],
            _ => &[],
        };
        self.stamp(9, 10, lids);

        match pose {
            Pose::Idle => {
                let glint: &[&str] = match tick % 12 {
                    0 | 1 => &[".a", "aha", ".a"],
                    2 | 11 => &[".", ".a"],
                    _ => &[],
                };
                for x in [0, 26] {
                    self.stamp(x, 2, glint);
                }
            }
            Pose::Sleep => {
                self.stamp(
                    7,
                    18 + bob,
                    &[
                        ".ooooooooooooo",
                        "oikkkkkkkkkkkio",
                        "okkwkkwkkkkkkko",
                        "osckkwkkkkkkcso",
                        "oiskkkkkkkkksio",
                        ".oiiiiiiiiiiio",
                        "..ooooooooooo",
                    ],
                );
                self.stamp(26, bob, &["vvv", "..v", ".v", "v", "vvv"]);
            }
            Pose::Thinking => {
                self.stamp(
                    7,
                    18,
                    &[
                        "occcc.....cccco",
                        "ovcwwcc.ccwwcvo",
                        "ovvqqvvovvqqvvo",
                        "osvvvvvovvvvvso",
                        "ocsqvvvovvvqsco",
                        "oqqqqvvovvqqqqo",
                        ".oooqqqvqqqooo",
                        "....oooaooo",
                    ],
                );
                self.stamp(13 + sway, 17, &["c", "wc"]);
            }
            Pose::Searching => {
                self.stamp(
                    16,
                    7 + bob,
                    &[
                        "...oooo",
                        "..oaaaao",
                        ".oaw...ao",
                        "oaw.....ao",
                        "oa......ao",
                        "oa......ao",
                        ".oa....ao",
                        "..oaaaaouo",
                        "...oooooio",
                        "........oia",
                        ".........ois",
                        "..........ocso",
                        "...........oo",
                    ],
                );
            }
            Pose::Editing => {
                self.stamp(
                    7,
                    18,
                    &[
                        ".ooooooooooooo",
                        ".oikkkkkkkkkio",
                        ".oikkkkwkkkkio",
                        ".oikkkwcwkkkio",
                        ".oikkkkwkkkkio",
                        ".oiiiiiiiiiiio",
                        "owwwwwcccwwwwwo",
                        ".oqqqqqqqqqqqo",
                    ],
                );
                self.stamp(6, 21 + bob, &["sc", "os"]);
                self.stamp(21, 22 - bob, &["cs", "so"]);
            }
            Pose::Running => {
                self.stamp(
                    17,
                    17,
                    &[
                        ".oooooooooo",
                        "oiiiiiiiiiio",
                        "oizjzzzzzzio",
                        "oizzjzzzzzio",
                        "oizjzzzzzzio",
                        "oizzzzzzzzio",
                        "oiiiiiiiiiko",
                        ".ooooqqoooo",
                        "...oiiiio",
                    ],
                );
                self.stamp(22 + sway, 21, &["kk"]);
            }
            Pose::Testing => {
                self.stamp(
                    18,
                    16,
                    &[
                        ".ooaaaaoo",
                        "obcaaaacbo",
                        "obccccccbo",
                        "obctccqqbo",
                        "obtgccccbo",
                        "obccccqqbo",
                        "obccccccbo",
                        "obbaaaabbo",
                    ],
                );
                self.stamp(22 - sway, 19 + sway, &["..fr", ".ao", "a"]);
            }
            Pose::Approval => {
                self.stamp(
                    21,
                    7 - bob,
                    &[
                        ".aaaaaaa",
                        "accccccca",
                        "accxxxcca",
                        "acxcccxca",
                        "accccxcca",
                        "acccxccca",
                        "accccccca",
                        "acccxccca",
                        ".aaaaaaa",
                        "....b",
                        "....b",
                        "...scs",
                        "...oso",
                    ],
                );
            }
            Pose::Error => {
                self.stamp(13, 12, &["ccc", "cxc", "xrx", "cxc"]);
                self.stamp(26, bob, &[".rr", ".ff", ".ff", ".f", "..", ".a"]);
            }
            Pose::Done => {
                self.stamp(12, 13, &["ccxcc", "xrrrx", "cxxxc"]);
                let bloom = &[".fr", "fahf", ".rf"];
                let bud = &[".a", ".fr", ".tt"];
                self.stamp(0, 22, if tick % 8 == 1 { bud } else { bloom });
                self.stamp(25, 22, if tick % 8 == 2 { bud } else { bloom });
                self.stamp(1 + bob, 2, &[".c", "chc", ".c"]);
                self.stamp(26 + sway, 1 + tick % 6, &[".f", "f"]);
            }
            Pose::Tired => {
                self.stamp(12, 14, &["cxxxc"]);
                self.stamp(24, 10 + sway, &[".k", "kwk", "iki", ".i"]);
            }
            Pose::Disconnected => {
                self.stamp(12, 14, &["ccccc"]);
                self.stamp(
                    22,
                    17,
                    &[".qqqq", "q....q", "q....q", "q...iii", "q...iii", "q...w.w"],
                );
                self.stamp(26, 23 + bob, &["r.r", ".f"]);
            }
        }
    }

    fn companion(&mut self, pose: Pose, tick: usize) {
        let bob = (tick / 2) % 2;
        self.stamp(
            0,
            0,
            &[
                "...oo.....oo...",
                "...wsooooosw...",
                "..oaglylylgao..",
                "..fhfgggggfhf..",
                ".orltcctcctlro.",
                ".olgcxcccxcglo.",
                "oygccxcccxccgyo",
                "olgcpccxccpcglo",
                "oggtsscccsstggo",
                "otlnggtttggnlto",
                ".ogagggngggago.",
                "..oftgtatgtfo..",
                "...odtttttdo...",
                "....coooooc....",
            ],
        );

        match pose {
            Pose::Sleep | Pose::Disconnected => self.stamp(4, 5, &["ccc.ccc", "xxc.cxx"]),
            Pose::Done => self.stamp(4, 5, &["cxc.cxc", "xcx.xcx", "pccxccp", "..xrx"]),
            Pose::Tired => self.stamp(4, 5, &["xxx.xxx", "cmc.cmc"]),
            Pose::Error => self.stamp(4, 5, &["xc...cx", "cx...xc"]),
            _ if tick == 19 => self.stamp(4, 5, &["ccc.ccc", "xxc.cxx"]),
            _ => {}
        }
        match pose {
            Pose::Idle if tick % 12 < 2 => self.stamp(3, 3, &["w.......w"]),
            Pose::Idle => {}
            Pose::Sleep => {
                self.stamp(13, bob, &["kkk", ".k", "kkk"]);
                self.stamp(3, 9, &[".iiiiiii", "ikwwkkkki", "sikkkkkis", ".iiiiiii"]);
            }
            Pose::Thinking => {
                self.stamp(3, 9, &["cwcc.ccwc", "qvvvovvvq", "csvvovvsc", ".qqqoqqq"]);
                self.stamp(6 + bob, 9, &["w"]);
            }
            Pose::Searching => self.stamp(
                7 + bob,
                3,
                &[
                    "..aaa", ".aw..a", "a.....a", "a.....a", ".a...a", "..aaau", "......i",
                    ".......s",
                ],
            ),
            Pose::Editing => {
                self.stamp(3, 9, &[".ikkkkki", ".ikkwkki", ".iiiiiii", "wwwwwwwww"]);
                self.stamp(3, 10 + bob, &["s.......s"]);
            }
            Pose::Running => {
                self.stamp(
                    9,
                    9,
                    &["iiiiiii", "izjzzzi", "izzjzzi", "izjzzzi", "iiiiiii"],
                );
                self.stamp(13 + bob, 12, &["k"]);
            }
            Pose::Testing => {
                self.stamp(10, 8, &["baaaab", "bccccb", "bgtcqb", "bccccb", "baaaab"]);
                self.stamp(10 + bob, 11, &["tf"]);
            }
            Pose::Approval => self.stamp(
                11,
                2 + bob,
                &[
                    "aaaaa", "axxxa", "aaaxa", "aaxaa", "aaaaa", "aaxaa", "aaaaa", "..b", "..s",
                ],
            ),
            Pose::Error => self.stamp(14, bob, &["ff", "ff", ".", "a"]),
            Pose::Done => self.stamp(0, 9 + bob, &[".r", "fhf", ".r"]),
            Pose::Tired => self.stamp(13, 6 + bob, &["k", "ki"]),
            Pose::Disconnected => self.stamp(12, 9, &["ttt", "t.rf", "t", "p"]),
        }
    }

    fn tiny(&mut self, pose: Pose, tick: usize) {
        let bob = (tick / 2) % 2;
        self.stamp(
            0,
            0,
            &[
                "..c...c..",
                ".oglylgo.",
                ".afgcgfa.",
                "lgxcccxgl",
                "ggxcxcxgg",
                ".gpscspg.",
                ".atgagta.",
                "..sooos..",
            ],
        );

        if matches!(
            pose,
            Pose::Sleep | Pose::Disconnected | Pose::Done | Pose::Tired
        ) || tick == 19
        {
            self.stamp(2, 3, &["c...c", "xxcxx"]);
        }
        match pose {
            Pose::Idle if tick % 12 < 2 => self.stamp(1, 2, &["h.....h"]),
            Pose::Idle => {}
            Pose::Sleep => self.stamp(8, bob, &["kk", "k"]),
            Pose::Thinking => self.stamp(2, 6, &["cw.wc", "vqoqv"]),
            Pose::Searching => self.stamp(5, 2, &[".aa", "a..a", "a..a", ".aau", "....i"]),
            Pose::Editing => self.stamp(2 + bob, 6, &["kckk", "iiii"]),
            Pose::Running => self.stamp(
                6,
                5,
                &["iiii", "ijzi", if bob == 0 { "izji" } else { "izzi" }],
            ),
            Pose::Testing => self.stamp(6 + bob, 5, &["cac", "cgc", "cct"]),
            Pose::Approval => self.stamp(7, bob, &["aaa", "..a", ".a", "...", ".a"]),
            Pose::Error => self.stamp(9, bob, &["f", "f", ".", "a"]),
            Pose::Done => self.stamp(0, 4 + bob, &[".f", "fhf", ".f"]),
            Pose::Tired => self.stamp(8, 4 + bob, &["k", "i"]),
            Pose::Disconnected => self.stamp(0, 5 + bob, &["rf", "t"]),
        }
    }
}

/// Paint at native pixel sizes. Call with a constant frame index to freeze animation.
pub fn draw(buf: &mut Buffer, area: Rect, pose: Pose, frame: u64) {
    if area.is_empty() {
        return;
    }
    let mut sprite = Sprite::default();
    let tick = (frame % 24) as usize;
    let (width, height) = if area.width >= 30 && area.height >= 14 {
        sprite.portrait(pose, tick);
        (30, 14)
    } else if area.width >= 16 && area.height >= 7 {
        sprite.companion(pose, tick);
        (16, 7)
    } else if area.width >= 10 && area.height >= 4 {
        sprite.tiny(pose, tick);
        (10, 4)
    } else {
        let face = match pose {
            Pose::Done => "(^u^)",
            Pose::Error | Pose::Approval => "(o?o)",
            Pose::Disconnected | Pose::Tired => "(u.u)",
            Pose::Sleep => "(-.-)",
            _ => "(o.o)",
        };
        let label = if area.width >= 5 { face } else { "*" };
        let x = area.x + (area.width - label.len() as u16) / 2;
        for (dx, ch) in label.chars().enumerate() {
            if let Some(cell) = buf.cell_mut((x + dx as u16, area.y + area.height / 2)) {
                cell.set_char(ch).set_fg(ink(b'j'));
            }
        }
        return;
    };

    let left = area.x + (area.width - width) / 2;
    let top = area.y + (area.height - height) / 2;
    for y in 0..height {
        for x in 0..width {
            let a = sprite.0[usize::from(2 * y)][usize::from(x)];
            let b = sprite.0[usize::from(2 * y + 1)][usize::from(x)];
            let (glyph, fg, bg) = match (a, b) {
                (0, 0) => continue,
                (0, bottom) => ('▄', bottom, 0),
                (top, bottom) if top == bottom => ('█', top, 0),
                _ => ('▀', a, b),
            };
            if let Some(cell) = buf.cell_mut((left + x, top + y)) {
                cell.set_char(glyph).set_fg(ink(fg)).set_bg(ink(bg));
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn all_frames_stay_inside_the_tile() {
        let poses = [
            Pose::Idle,
            Pose::Sleep,
            Pose::Thinking,
            Pose::Searching,
            Pose::Editing,
            Pose::Running,
            Pose::Testing,
            Pose::Approval,
            Pose::Error,
            Pose::Done,
            Pose::Tired,
            Pose::Disconnected,
        ];
        for (w, h) in [(30, 14), (16, 7), (10, 4), (9, 2), (1, 1), (0, 0)] {
            let tile = Rect::new(2, 1, w, h);
            let blank = Buffer::empty(Rect::new(0, 0, w + 4, h + 2));
            for pose in poses {
                for tick in 0..24 {
                    let mut buf = blank.clone();
                    draw(&mut buf, tile, pose, tick);
                    assert_eq!(buf == blank, tile.is_empty());
                    for (x, y, _) in blank.diff(&buf) {
                        assert!(tile.contains((x, y).into()));
                    }
                }
            }
        }
    }
}
