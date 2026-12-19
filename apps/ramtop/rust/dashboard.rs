use crate::art::{self, area, Art};
use crate::ffi::*;
use crate::inspect::{amount, Aggregate, AppSample, History, Member, SystemSample, METRICS};
use crate::{connect, label, text, CENTER, END, START};
use std::ffi::{CStr, CString};
use std::ptr::null_mut;
use std::rc::Rc;

mod categories;
use categories::Categories;

const PARTS: [(&str, &CStr); 7] = [
    (
        "Anonim",
        c"Halaman tanpa berkas, seperti heap dan stack aplikasi.",
    ),
    (
        "Cache file ≈",
        c"Data berkas dalam RAM setelah dikurangi Shmem.",
    ),
    (
        "Memori bersama",
        c"Shmem mencakup tmpfs, memfd dan memori bersama lain.",
    ),
    (
        "Kernel",
        c"Subtotal komponen yang terukur. Buka Rincian kernel untuk melihat komponennya.",
    ),
    (
        "Buffers",
        c"RAM untuk menampung blok data perangkat penyimpanan.",
    ),
    (
        "Belum terhitung ≈",
        c"Sisa RAM terisi setelah dikurangi kategori yang terukur.",
    ),
    (
        "Bebas",
        c"RAM yang sedang kosong. RAM tersedia juga mencakup memori yang bisa dilepas.",
    ),
];

fn compact_amount(kib: Option<u64>) -> String {
    kib.map_or_else(|| "—".to_owned(), |n| amount(Some(n)))
}

fn fraction(part: Option<u64>, total: Option<u64>) -> Option<f64> {
    let total = total.filter(|&n| n > 0)?;
    Some(part.filter(|&n| n <= total)? as f64 / total as f64)
}

unsafe fn caption(value: &str, class: &CStr) -> Ptr {
    label(&CString::new(value).unwrap(), class, true)
}

unsafe fn right(value: &str, class: &CStr, width: i32) -> Ptr {
    let widget = caption(value, class);
    gtk_label_set_xalign(widget, 1.);
    gtk_widget_set_size_request(widget, width, -1);
    widget
}

unsafe fn row(parent: Ptr, spacing: i32, height: i32) -> Ptr {
    let row = gtk_box_new(0, spacing);
    gtk_widget_set_size_request(row, -1, height);
    gtk_box_append(parent, row);
    row
}

unsafe fn wrap(widget: Ptr) {
    gtk_label_set_wrap(widget, 1);
    gtk_label_set_wrap_mode(widget, 2);
}

unsafe fn note(parent: Ptr, message: &str) {
    let note = caption(message, c"muted");
    wrap(note);
    gtk_box_append(parent, note);
}

unsafe fn pair(parent: Ptr, name: &str, class: &CStr, value: Ptr) {
    let row = row(parent, 12, 28);
    let name = caption(name, class);
    gtk_widget_set_hexpand(name, 1);
    wrap(name);
    gtk_box_append(row, name);
    gtk_box_append(row, value);
}

unsafe fn measurements(parent: Ptr, values: &[(String, String)]) {
    for (name, value) in values {
        let number = caption(value, c"number");
        gtk_label_set_selectable(number, 1);
        pair(parent, name, c"", number);
    }
}

unsafe fn expander(parent: Ptr, title: &CStr) -> Ptr {
    let widget = gtk_expander_new(title.as_ptr());
    gtk_widget_add_css_class(widget, c"inspect-extra".as_ptr());
    connect(widget, c"notify::expanded", reveal as *const (), null_mut());
    gtk_box_append(parent, widget);
    widget
}

unsafe extern "C" fn reveal(widget: Ptr, _: Ptr, _: Ptr) {
    if gtk_expander_get_expanded(widget) != 0 {
        let viewport = gtk_widget_get_ancestor(widget, gtk_viewport_get_type());
        if !viewport.is_null() {
            gtk_viewport_scroll_to(viewport, gtk_expander_get_child(widget), null_mut());
        }
    }
}

unsafe fn set_meter(widget: Ptr, part: Option<u64>, total: Option<u64>) -> Option<f64> {
    let share = fraction(part, total);
    gtk_widget_set_visible(widget, share.is_some() as i32);
    if let Some(share) = share {
        art::set(widget, Art::Meter(share));
    }
    share
}

struct Overview {
    used: Ptr,
    total: Ptr,
    percent: Ptr,
    meter: Ptr,
    available: Ptr,
    free: Ptr,
}

impl Overview {
    unsafe fn new(parent: Ptr) -> Self {
        let hero = row(parent, 14, -1);
        gtk_widget_add_css_class(hero, c"memory-hero".as_ptr());
        let stats = gtk_box_new(1, 6);
        gtk_widget_set_tooltip_text(
            stats,
            c"RAM terpakai = total − estimasi RAM tersedia.".as_ptr(),
        );
        gtk_widget_set_valign(stats, CENTER);
        gtk_widget_set_hexpand(stats, 1);
        gtk_box_append(hero, stats);
        gtk_box_append(hero, area(168, 108, Art::SleepingCat));

        let percent = label(c"", c"hero-percent", false);
        let title = row(stats, 10, -1);
        let heading = label(c"RAM terpakai", c"heading", true);
        gtk_widget_set_hexpand(heading, 1);
        gtk_box_append(title, heading);
        gtk_box_append(title, percent);

        let usage = row(stats, 8, -1);
        let used = label(c"", c"hero-value", true);
        let total = label(c"", c"hero-total", true);
        gtk_widget_set_valign(total, END);
        gtk_box_append(usage, used);
        gtk_box_append(usage, total);
        let meter = area(0, 14, Art::Meter(0.));
        gtk_box_append(stats, meter);
        let foot = row(stats, 18, -1);
        let available = label(c"", c"hero-foot", true);
        let free = label(c"", c"hero-foot", true);
        gtk_box_append(foot, available);
        gtk_box_append(foot, free);
        Self {
            used,
            total,
            percent,
            meter,
            available,
            free,
        }
    }

    unsafe fn update(&self, sample: &SystemSample) {
        let share = set_meter(self.meter, sample.used, sample.total);
        text(
            self.percent,
            &share.map_or(String::new(), |f| format!("{:.0}%", f * 100.)),
        );
        text(self.used, &compact_amount(sample.used));
        text(self.total, &format!("/ {}", amount(sample.total)));
        text(
            self.available,
            &format!("Tersedia ≈ {}", compact_amount(sample.available)),
        );
        text(self.free, &format!("Bebas {}", compact_amount(sample.free)));
    }
}

unsafe fn swatch(class: &CStr) -> Ptr {
    let chip = gtk_box_new(0, 0);
    gtk_widget_set_size_request(chip, 12, 12);
    gtk_widget_set_valign(chip, CENTER);
    gtk_widget_add_css_class(chip, c"swatch".as_ptr());
    gtk_widget_add_css_class(chip, class.as_ptr());
    chip
}

struct Physical {
    ring: Ptr,
    occupied: Ptr,
    legend: [(Ptr, Ptr, Ptr); 7],
    warning: Ptr,
    kernel: Ptr,
}

impl Physical {
    unsafe fn new(parent: Ptr) -> Self {
        let chart = row(parent, 16, -1);
        let overlay = gtk_overlay_new();
        gtk_widget_set_valign(overlay, CENTER);
        let ring = gtk_drawing_area_new();
        gtk_widget_set_size_request(ring, 210, 210);
        gtk_overlay_set_child(overlay, ring);
        let center = gtk_box_new(1, 2);
        gtk_widget_set_can_target(center, 0);
        gtk_widget_set_valign(center, CENTER);
        gtk_widget_set_halign(center, CENTER);
        let occupied = label(c"", c"ring-value", false);
        gtk_box_append(center, occupied);
        gtk_box_append(center, label(c"Terisi", c"muted", false));
        gtk_overlay_add_overlay(overlay, center);
        gtk_box_append(chart, overlay);

        let list = gtk_box_new(1, 0);
        gtk_widget_set_hexpand(list, 1);
        gtk_box_append(chart, list);
        let legend = std::array::from_fn(|i| {
            let button = gtk_button_new();
            gtk_widget_add_css_class(button, c"part-link".as_ptr());
            gtk_widget_set_cursor_from_name(button, c"pointer".as_ptr());
            let line = gtk_box_new(0, 6);
            gtk_widget_set_size_request(line, -1, 31);
            gtk_button_set_child(button, line);
            gtk_box_append(list, button);
            let swatch = swatch(&CString::new(format!("part{i}")).unwrap());
            let (part, hint) = PARTS[i];
            let name = caption(part, c"");
            gtk_widget_set_tooltip_text(button, hint.as_ptr());
            wrap(name);
            gtk_widget_set_hexpand(name, 1);
            let value = right("", c"number", -1);
            let share = right("", c"share", 62);
            for child in [swatch, name, value, share, caption("›", c"chevron")] {
                gtk_box_append(line, child);
            }
            (button, value, share)
        });
        let warning = label(c"", c"notice", true);
        wrap(warning);
        gtk_box_append(parent, warning);
        let kernel = expander(parent, c"Rincian kernel");
        let guide = expander(parent, c"Cara membaca angka");
        let notes = gtk_box_new(1, 8);
        note(notes, "Terpakai = total − tersedia. Linux memperkirakan berapa banyak memori yang masih bisa dipakai, termasuk cache yang bisa dilepas.");
        note(notes, "Terisi = total − bebas. Diagram membagi seluruh RAM fisik dari /proc/meminfo. Tanda ≈ berarti estimasi.");
        note(notes, "Cache file sudah dikurangi Shmem. Memori bersama mencakup tmpfs dan memfd. Linux hanya melaporkan jumlah gabungannya.");
        note(notes, "Selisih yang belum terhitung bisa berasal dari alokasi driver, bagian kernel lain, atau perubahan saat pengukuran.");
        gtk_expander_set_child(guide, notes);
        Self {
            ring,
            occupied,
            legend,
            warning,
            kernel,
        }
    }

    unsafe fn update(&self, sample: &SystemSample) -> [f64; 7] {
        let shares = sample.parts.map(|part| fraction(part, sample.total));
        let complete = shares.iter().all(Option::is_some);
        let message = if sample.deficit.is_some() {
            "Jumlah kategori melebihi RAM terisi. Perbarui untuk memeriksa selisihnya."
        } else if !complete {
            "Diagram menunggu data RAM yang lengkap. Tanda — berarti data tidak tersedia."
        } else {
            ""
        };
        text(self.warning, message);
        gtk_widget_set_visible(self.warning, (!message.is_empty()) as i32);
        let arcs = if complete {
            shares.map(Option::unwrap)
        } else {
            [0.; 7]
        };
        art::set(self.ring, Art::Ring(arcs, None));
        text(self.occupied, &compact_amount(sample.occupied));

        for (i, &(_, value, percent)) in self.legend.iter().enumerate() {
            text(value, &part_amount(sample, i));
            let share = match shares[i] {
                Some(f) if f > 0. && f < 0.001 => "<0,1%".to_owned(),
                Some(f) => format!("{:.1}%", f * 100.).replace('.', ","),
                None => String::new(),
            };
            text(percent, &share);
        }
        let rows = gtk_box_new(1, 0);
        measurements(rows, &sample.kernel);
        note(rows, "Reclaimable mencakup bagian slab yang dapat dilepas. Unevictable dapat beririsan dengan kategori lain.");
        gtk_expander_set_child(self.kernel, rows);
        arcs
    }
}

fn part_amount(sample: &SystemSample, i: usize) -> String {
    match (i, sample.deficit) {
        (5, Some(n)) => format!("−{}", amount(Some(n))),
        _ => compact_amount(sample.parts[i]),
    }
}

struct ProcessBars {
    heading: Ptr,
    rows: [(Ptr, Ptr, Ptr); 9],
}

impl ProcessBars {
    unsafe fn new(parent: Ptr) -> Self {
        let list = gtk_box_new(1, 0);
        gtk_box_append(parent, list);
        let heading = label(c"Terbaca / terlihat", c"muted", false);
        pair(list, "Memori proses", c"heading", heading);
        let rows = std::array::from_fn(|i| {
            let line = row(list, 10, 26);
            let name = caption(METRICS[i], c"");
            gtk_widget_set_size_request(name, 110, -1);
            let bar = gtk_progress_bar_new();
            gtk_widget_add_css_class(bar, c"comparison".as_ptr());
            if i >= 6 {
                let class = [c"anon", c"file", c"shared"][i - 6];
                gtk_widget_add_css_class(bar, class.as_ptr());
            }
            gtk_widget_set_hexpand(bar, 1);
            gtk_widget_set_valign(bar, CENTER);
            let value = right("", c"number", 120);
            gtk_label_set_selectable(value, 1);
            let coverage = right("", c"share", 82);
            for child in [name, bar, value, coverage] {
                gtk_box_append(line, child);
            }
            (bar, value, coverage)
        });
        Self { heading, rows }
    }

    unsafe fn update(&self, data: &Aggregate, single: bool) {
        let largest = data.totals.iter().max().copied().unwrap_or(0);
        gtk_widget_set_visible(self.heading, (!single) as i32);
        for (i, (bar, value, coverage)) in self.rows.iter().copied().enumerate() {
            let number = compact_amount(data.value(i));
            let share = fraction(data.value(i), Some(largest)).unwrap_or(0.);
            gtk_progress_bar_set_fraction(bar, share);
            text(value, &number);
            gtk_widget_set_visible(coverage, (!single) as i32);
            text(
                coverage,
                &format!("{} / {}", data.coverage[i], data.processes),
            );
        }
    }
}

unsafe fn metric_guide(parent: Ptr) {
    let guide = expander(parent, c"Tentang metrik");
    let notes = gtk_box_new(1, 8);
    note(notes, "Setiap batang dibandingkan dengan nilai terbesar. RSS dan swap bisa menghitung halaman bersama berulang kali. PSS dan Swap PSS membaginya secara proporsional.");
    note(notes, "USS menjumlahkan halaman privat bersih dan kotor. RSS bersama = RSS − USS. PSS shmem mencakup tmpfs, memfd, dan memori bersama lain.");
    note(notes, "Cakupan bergantung pada izin /proc/PID/smaps_rollup. Tanda — berarti data tidak tersedia. RSS dan PSS biasa mengecualikan hugetlb.");
    note(
        notes,
        "Halaman proses juga bisa masuk hitungan cache file atau memori bersama di tab RAM fisik.",
    );
    gtk_expander_set_child(guide, notes);
}

struct Trend {
    plot: Ptr,
    range: Ptr,
}

impl Trend {
    unsafe fn new(parent: Ptr, name: &CStr, class: &CStr) -> Self {
        let line = row(parent, 12, 30);
        let chip = swatch(class);
        let title = label(name, c"", true);
        gtk_widget_set_size_request(title, 64, -1);
        let plot = gtk_drawing_area_new();
        gtk_widget_set_tooltip_text(
            plot,
            c"Rentang minimum hingga maksimum selama sesi".as_ptr(),
        );
        gtk_widget_set_hexpand(plot, 1);
        let range = right("", c"number", 206);
        for child in [chip, title, plot, range] {
            gtk_box_append(line, child);
        }
        Self { plot, range }
    }

    unsafe fn update(&self, history: &History, series: usize) {
        let points = &history.points;
        let Some(&(start, _, _)) = points.front() else {
            return;
        };
        let elapsed = points.back().unwrap().0.duration_since(start).as_secs_f64();
        let values = points.iter().map(|&(_, total, anon)| [total, anon][series]);
        let min = values.clone().min().unwrap();
        let max = values.clone().max().unwrap();
        let curve = points
            .iter()
            .zip(values)
            .map(|(&(time, _, _), value)| {
                let x = time.duration_since(start).as_secs_f64() / elapsed.max(1.);
                let y = if max == min {
                    0.5
                } else {
                    (value - min) as f64 / (max - min) as f64
                };
                (x, y)
            })
            .collect();
        art::set(self.plot, Art::Trend(curve, art::PART_COLORS[series]));
        let mut range = amount(Some(min));
        if max != min {
            range.push_str(&format!(" – {}", amount(Some(max))));
        }
        text(self.range, &range);
    }
}

pub struct AppPage {
    pub root: Ptr,
    chart: Ptr,
    duration: Ptr,
    trends: [Trend; 2],
    status: Ptr,
    metrics: Ptr,
    bars: ProcessBars,
    extra: Ptr,
    details: Ptr,
}

impl AppPage {
    pub unsafe fn new() -> Self {
        let root = gtk_box_new(1, 10);
        gtk_widget_set_margin_end(root, 10);
        gtk_widget_set_valign(root, START);
        let panel = gtk_box_new(1, 6);
        gtk_widget_add_css_class(panel, c"history-panel".as_ptr());
        gtk_box_append(root, panel);

        let chart = gtk_box_new(1, 6);
        let duration = label(c"", c"muted", false);
        pair(chart, "Riwayat PSS", c"heading", duration);
        let trends = [
            Trend::new(chart, c"Total", c"part0"),
            Trend::new(chart, c"Anonim", c"part1"),
        ];
        gtk_box_append(panel, chart);
        let status = label(c"", c"muted", true);
        wrap(status);
        gtk_label_set_selectable(status, 1);
        gtk_box_append(panel, status);

        let metrics = gtk_box_new(1, 10);
        gtk_box_append(root, metrics);
        let bars = ProcessBars::new(metrics);
        let extra = expander(metrics, c"Cgroup v2");
        let details = label(c"", c"report", true);
        wrap(details);
        gtk_label_set_selectable(details, 1);
        gtk_expander_set_child(extra, details);
        metric_guide(metrics);
        Self {
            root,
            chart,
            duration,
            trends,
            status,
            metrics,
            bars,
            extra,
            details,
        }
    }

    pub unsafe fn update(&self, sample: &AppSample, history: &History, member: Option<&Member>) {
        gtk_widget_set_visible(
            self.chart,
            (member.is_none() && !history.points.is_empty()) as i32,
        );
        gtk_widget_set_visible(self.metrics, (!sample.members.is_empty()) as i32);
        if sample.members.is_empty() {
            text(self.status, &sample.group_details);
            return;
        }
        if let Some(member) = member {
            text(self.status, &history.process(member));
            self.bars.update(&member.metrics(), true);
            gtk_expander_set_label(self.extra, c"Detail proses".as_ptr());
            text(self.details, member.details.trim_end());
            return;
        }
        if let (Some(first), Some(last)) = (history.points.front(), history.points.back()) {
            let seconds = last.0.duration_since(first.0).as_secs();
            let duration = match seconds {
                0 => "Sampel pertama".to_owned(),
                _ => format!(
                    "{} sampel · {} mnt {} dtk",
                    history.points.len(),
                    seconds / 60,
                    seconds % 60
                ),
            };
            text(self.duration, &duration);
            for (i, trend) in self.trends.iter().enumerate() {
                trend.update(history, i);
            }
        }
        text(self.status, &history.assessment());
        self.bars.update(&sample.aggregate, false);
        gtk_expander_set_label(self.extra, c"Cgroup v2".as_ptr());
        text(self.details, sample.group_details.trim_end());
    }
}

unsafe fn pressure_table(sample: &SystemSample) -> Ptr {
    let table = gtk_box_new(1, 0);
    let header = row(table, 4, 26);
    gtk_box_set_homogeneous(header, 1);
    for name in ["Stall", "10 dtk", "60 dtk", "300 dtk", "Total (µs)"] {
        let column = caption(name, c"muted");
        if name != "Stall" {
            gtk_label_set_xalign(column, 1.);
        }
        gtk_box_append(header, column);
    }
    for (i, name) in ["Sebagian", "Semua"].iter().enumerate() {
        let line = row(table, 4, 30);
        gtk_box_set_homogeneous(line, 1);
        gtk_box_append(line, caption(name, c""));
        for average in sample.psi[i] {
            let value =
                average.map_or_else(|| "—".into(), |p| format!("{p:.2}%").replace('.', ","));
            gtk_box_append(line, right(&value, c"number", -1));
        }
        let total = sample.psi_total[i].map_or_else(|| "—".into(), |v| v.to_string());
        gtk_box_append(line, right(&total, c"number", -1));
    }
    table
}

unsafe fn swap_page(sample: &SystemSample, expanded: i32) -> (Ptr, Ptr) {
    let page = gtk_box_new(1, 8);
    let usage = match sample.swap_total {
        Some(0) => "Nonaktif".to_owned(),
        _ => format!(
            "{} / {}",
            amount(sample.swap_used),
            amount(sample.swap_total)
        ),
    };
    pair(
        page,
        "Swap terpakai",
        c"heading",
        caption(&usage, c"number"),
    );
    let meter = area(0, 12, Art::Meter(0.));
    set_meter(meter, sample.swap_used, sample.swap_total);
    gtk_box_append(page, meter);
    pair(
        page,
        "Swap bebas",
        c"",
        caption(&amount(sample.swap_free), c"number"),
    );
    gtk_box_append(page, label(c"Tekanan memori (PSI)", c"heading", true));
    gtk_box_append(page, pressure_table(sample));
    note(page, "Persentase waktu saat sebagian atau semua tugas aktif menunggu memori. Total menunjukkan waktu tunggu kumulatif. Tanda — berarti data tidak tersedia.");
    let swap = expander(page, c"Rincian swap");
    let rows = gtk_box_new(1, 0);
    measurements(rows, &sample.swap);
    note(rows, "Cache swap juga berada di RAM. Untuk setiap perangkat, angka kiri menunjukkan pemakaian dan angka kanan menunjukkan kapasitas.");
    gtk_expander_set_child(swap, rows);
    gtk_expander_set_expanded(swap, expanded);
    (page, swap)
}

unsafe fn devices_page(sample: &SystemSample) -> Ptr {
    let page = gtk_box_new(1, 0);
    gtk_box_append(page, label(c"GPU dan buffer", c"heading", true));
    measurements(page, &sample.gpu);
    note(page, "DMA-BUF mencakup buffer lintas perangkat. Lokasi data di RAM atau GPU bergantung pada driver. Nilainya dapat beririsan dengan RAM terisi.");
    let tmpfs = label(c"Tmpfs", c"heading", true);
    gtk_widget_set_margin_top(tmpfs, 16);
    gtk_box_append(page, tmpfs);
    note(
        page,
        "Alokasi tiap filesystem yang terlihat, termasuk halaman yang mungkin masuk swap.",
    );
    if sample.tmpfs.is_empty() {
        note(page, "Tidak ada tmpfs yang terlihat.");
    }
    measurements(page, &sample.tmpfs);
    page
}

// The switcher, viewports and the chart stay mounted while a new F5 snapshot arrives.
pub struct Dashboard {
    pub root: Ptr,
    overview: Overview,
    categories: Rc<Categories>,
    processes: ProcessBars,
    swap: Ptr,
    swap_expander: Ptr,
    devices: Ptr,
}

impl Dashboard {
    pub unsafe fn new() -> Self {
        let root = gtk_stack_new();
        gtk_stack_set_transition_type(root, 1);
        gtk_stack_set_transition_duration(root, 160);
        gtk_widget_set_vexpand(root, 1);
        let main = gtk_box_new(1, 12);
        gtk_stack_add_child(root, main);
        let overview = Overview::new(main);
        let tabs = gtk_stack_switcher_new();
        gtk_widget_add_css_class(tabs, c"inspect-tabs".as_ptr());
        let stack = gtk_stack_new();
        gtk_stack_set_transition_type(stack, 1); // GTK_STACK_TRANSITION_TYPE_CROSSFADE
        gtk_stack_set_transition_duration(stack, 160);
        gtk_widget_set_vexpand(stack, 1);
        gtk_stack_switcher_set_stack(tabs, stack);
        gtk_box_append(main, tabs);
        gtk_box_append(main, stack);
        let [ram, processes, swap, devices] =
            [c"RAM fisik", c"Proses", c"Swap & PSI", c"Perangkat"].map(|name| {
                let scroll = gtk_scrolled_window_new();
                gtk_scrolled_window_set_policy(scroll, 2, 1);
                gtk_widget_set_size_request(scroll, -1, 150);
                let viewport = gtk_viewport_new(null_mut(), null_mut());
                gtk_widget_set_margin_end(viewport, 10);
                gtk_scrolled_window_set_child(scroll, viewport);
                gtk_stack_add_titled(stack, scroll, name.as_ptr(), name.as_ptr());
                viewport
            });
        let page = gtk_box_new(1, 10);
        gtk_widget_set_valign(page, START);
        gtk_viewport_set_child(ram, page);
        let categories = Categories::new(root, main, Physical::new(page));
        let page = gtk_box_new(1, 10);
        gtk_widget_set_valign(page, START);
        gtk_viewport_set_child(processes, page);
        let processes = ProcessBars::new(page);
        metric_guide(page);
        Self {
            root,
            overview,
            categories,
            processes,
            swap,
            swap_expander: null_mut(),
            devices,
        }
    }

    pub unsafe fn back(&self) -> bool {
        self.categories.back()
    }

    pub unsafe fn update(&mut self, sample: SystemSample) {
        self.overview.update(&sample);
        self.processes.update(&sample.processes, false);
        let expanded = if self.swap_expander.is_null() {
            0
        } else {
            gtk_expander_get_expanded(self.swap_expander)
        };
        let (page, expander) = swap_page(&sample, expanded);
        gtk_viewport_set_child(self.swap, page);
        self.swap_expander = expander;
        gtk_viewport_set_child(self.devices, devices_page(&sample));
        self.categories.update(sample);
    }
}
