use super::*;
use crate::describe;
use std::cell::{Cell, RefCell};
use std::ptr::null;
use std::rc::Weak;

const PAGE_SIZE: usize = 10;
const SOURCES: [(&str, &CStr, &str); 4] = [
    (
        "PSS anonim",
        c"anon",
        "PSS membagi halaman anonim sesuai porsi tiap proses.",
    ),
    (
        "PSS file",
        c"file",
        "Hanya cache file yang dipetakan ke proses yang bisa ditelusuri.",
    ),
    (
        "PSS shmem",
        c"shared",
        "Sebagian tmpfs dan memfd bisa ada di RAM tanpa dipetakan ke proses.",
    ),
    (
        "Tabel halaman (VmPTE)",
        c"kernel",
        "VmPTE hanya mengukur tabel halaman. Slab dan stack kernel di luar angka ini.",
    ),
];

// Only the current snapshot lives here. Neither navigation nor hovering reads /proc.
pub(super) struct Categories {
    physical: Physical,
    arcs: Cell<[f64; 7]>,
    hover: Cell<Option<usize>>,
    pressed: Cell<Option<usize>>,
    sample: RefCell<SystemSample>,
    stack: Ptr,
    main: Ptr,
    detail: Ptr,
    back: Ptr,
    chip: Ptr,
    chip_class: Cell<usize>,
    title: Ptr,
    amount: Ptr,
    scroll: Ptr,
    viewport: Ptr,
    pager: Ptr,
    previous: Ptr,
    next: Ptr,
    range: Ptr,
    selected: Cell<Option<usize>>,
    page: Cell<usize>,
}

unsafe fn button(title: &CStr, class: &CStr, hint: &CStr) -> Ptr {
    let b = gtk_button_new_with_label(title.as_ptr());
    gtk_widget_add_css_class(b, class.as_ptr());
    gtk_widget_set_cursor_from_name(b, c"pointer".as_ptr());
    describe(b, hint);
    b
}

impl Categories {
    pub(super) unsafe fn new(stack: Ptr, main: Ptr, physical: Physical) -> Rc<Self> {
        let detail = gtk_box_new(1, 10);
        gtk_stack_add_child(stack, detail);
        let back = button(c"‹  RAM fisik", c"back", c"Kembali ke RAM fisik (Esc)");
        let header = row(detail, 12, 36);
        let chip = swatch(c"part0");
        let title = label(c"", c"inspect-title", true);
        let amount = label(c"", c"inspect-title", false);
        gtk_widget_set_hexpand(title, 1);
        for widget in [back, chip, title, amount] {
            gtk_box_append(header, widget);
        }
        let scroll = gtk_scrolled_window_new();
        gtk_widget_set_vexpand(scroll, 1);
        gtk_scrolled_window_set_policy(scroll, 2, 1);
        let viewport = gtk_viewport_new(null_mut(), null_mut());
        gtk_widget_set_margin_end(viewport, 10);
        gtk_scrolled_window_set_child(scroll, viewport);
        gtk_box_append(detail, scroll);
        let pager = row(detail, 12, 32);
        let previous = button(c"‹  Sebelumnya", c"pager", c"Halaman sebelumnya");
        let next = button(c"Berikutnya  ›", c"pager", c"Halaman berikutnya");
        let range = label(c"", c"muted", false);
        gtk_widget_set_hexpand(range, 1);
        for widget in [previous, range, next] {
            gtk_box_append(pager, widget);
        }
        let state = Rc::new(Self {
            physical,
            stack,
            main,
            detail,
            back,
            chip,
            chip_class: Cell::new(0),
            title,
            amount,
            scroll,
            viewport,
            pager,
            previous,
            next,
            range,
            arcs: Cell::default(),
            hover: Cell::default(),
            pressed: Cell::default(),
            sample: RefCell::default(),
            selected: Cell::default(),
            page: Cell::default(),
        });
        for (widget, ..) in state.physical.legend {
            state.bind(widget, c"clicked", clicked as *const ());
        }
        for widget in [previous, next, back] {
            state.bind(widget, c"clicked", clicked as *const ());
        }
        let click = gtk_gesture_click_new();
        gtk_gesture_single_set_button(click, 1);
        state.bind(click, c"pressed", pressed as *const ());
        state.bind(click, c"released", released as *const ());
        gtk_widget_add_controller(state.physical.ring, click);
        let motion = gtk_event_controller_motion_new();
        state.bind(motion, c"motion", moved as *const ());
        state.bind(motion, c"leave", left as *const ());
        gtk_widget_add_controller(state.physical.ring, motion);
        state
    }

    // GTK may retain a controller through a transition after the inspector closes.
    unsafe fn bind(self: &Rc<Self>, widget: Ptr, name: &CStr, callback: *const ()) {
        let data = Box::into_raw(Box::new(Rc::downgrade(self)));
        g_signal_connect_data(
            widget,
            name.as_ptr(),
            callback.cast(),
            data.cast(),
            release as *const () as Ptr,
            0,
        );
    }

    pub(super) unsafe fn update(&self, sample: SystemSample) {
        self.highlight(None);
        self.pressed.set(None);
        self.arcs.set(self.physical.update(&sample));
        self.sample.replace(sample);
        if let Some(part) = self.selected.get() {
            self.render(part);
        }
    }

    unsafe fn hit(&self, x: f64, y: f64) -> Option<usize> {
        let ring = self.physical.ring;
        art::ring_part(
            self.arcs.get(),
            gtk_widget_get_width(ring),
            gtk_widget_get_height(ring),
            x,
            y,
        )
    }

    unsafe fn highlight(&self, part: Option<usize>) {
        let old = self.hover.replace(part);
        if old == part {
            return;
        }
        let class = c"part-hover".as_ptr();
        if let Some(i) = old {
            gtk_widget_remove_css_class(self.physical.legend[i].0, class);
        }
        let cursor = if let Some(i) = part {
            gtk_widget_add_css_class(self.physical.legend[i].0, class);
            c"pointer".as_ptr()
        } else {
            null()
        };
        gtk_widget_set_cursor_from_name(self.physical.ring, cursor);
        art::set(self.physical.ring, Art::Ring(self.arcs.get(), part));
    }

    unsafe fn open(&self, part: usize) {
        self.highlight(None);
        let old = self.chip_class.replace(part);
        gtk_widget_remove_css_class(
            self.chip,
            CString::new(format!("part{old}")).unwrap().as_ptr(),
        );
        gtk_widget_add_css_class(
            self.chip,
            CString::new(format!("part{part}")).unwrap().as_ptr(),
        );
        text(self.title, PARTS[part].0);
        self.selected.set(Some(part));
        self.page.set(0);
        self.render(part);
        gtk_stack_set_visible_child(self.stack, self.detail);
        gtk_widget_grab_focus(self.back);
    }

    pub(super) unsafe fn back(&self) -> bool {
        let Some(i) = self.selected.take() else {
            return false;
        };
        gtk_stack_set_visible_child(self.stack, self.main);
        gtk_widget_grab_focus(self.physical.legend[i].0);
        true
    }

    unsafe fn render(&self, part: usize) {
        let sample = self.sample.borrow();
        let body = gtk_box_new(1, 10);
        gtk_widget_set_valign(body, START);
        text(self.amount, &part_amount(&sample, part));
        let summary = gtk_box_new(1, 3);
        gtk_widget_add_css_class(summary, c"history-panel".as_ptr());
        gtk_box_append(body, summary);
        gtk_widget_set_visible(self.pager, 0);
        if let Some(&(metric, class, hint)) = SOURCES.get(part) {
            let data = &sample.attribution;
            let total = data.total(part);
            let count = format!(
                "{} / {} PID terbaca",
                data.coverage(part),
                sample.processes.processes
            );
            pair(
                summary,
                &format!("{metric}   {}", compact_amount(total)),
                c"heading",
                caption(&count, c"muted"),
            );
            let mut explanation = hint.to_owned();
            if let Some(share) = fraction(total, sample.parts[part]) {
                let meter = comparison(class, share);
                gtk_widget_set_tooltip_text(
                    meter,
                    c"Bagian kategori yang terukur dari PID yang terbaca".as_ptr(),
                );
                gtk_box_append(summary, meter);
            }
            if let (Some(measured), Some(system)) = (total, sample.parts[part]) {
                if measured > system {
                    explanation.push_str(" Jumlah per PID melebihi angka sistem. Waktu pengukuran bisa berbeda. Tekan F5 untuk mengukur ulang.");
                } else if measured < system {
                    explanation.push_str(&format!(
                        " {} belum terwakili oleh PID yang terbaca.",
                        amount(Some(system - measured))
                    ));
                }
            }
            note(summary, &explanation);
            let rows = data.ranked(part);
            if total.is_none() {
                note(body, "Metrik per PID tidak tersedia. Izin akses /proc atau dukungan kernel bisa membatasi pembacaan.");
            } else if rows.is_empty() {
                note(
                    body,
                    "Semua PID yang terbaca melaporkan 0 KiB untuk metrik ini.",
                );
            } else {
                self.ranking(body, class, &rows);
            }
        } else {
            system_only(body, summary, part, &sample);
        }
        gtk_viewport_set_child(self.viewport, body);
        gtk_adjustment_set_value(gtk_scrolled_window_get_vadjustment(self.scroll), 0.);
    }

    unsafe fn ranking(&self, parent: Ptr, class: &CStr, rows: &[(&str, i32, u64)]) {
        let page = self.page.get().min((rows.len() - 1) / PAGE_SIZE);
        self.page.set(page);
        let start = page * PAGE_SIZE;
        let end = (start + PAGE_SIZE).min(rows.len());
        let list = gtk_box_new(1, 0);
        gtk_box_append(parent, list);
        let header = row(list, 12, 26);
        let name = caption(&format!("Proses ({})", rows.len()), c"muted");
        gtk_widget_set_size_request(name, 166, -1);
        gtk_box_append(header, name);
        gtk_box_append(header, right("PID", c"muted", 74));
        let scale = right("Pemakaian", c"muted", -1);
        gtk_widget_set_hexpand(scale, 1);
        gtk_box_append(header, scale);
        for &(name, pid, kib) in &rows[start..end] {
            let line = row(list, 12, 28);
            let process = caption(name, c"");
            gtk_label_set_ellipsize(process, 3);
            gtk_widget_set_size_request(process, 166, -1);
            gtk_widget_set_tooltip_text(process, CString::new(name).unwrap().as_ptr());
            let bar = comparison(class, kib as f64 / rows[0].2 as f64);
            gtk_widget_set_tooltip_text(
                bar,
                c"Dibandingkan dengan proses terbesar di kategori ini".as_ptr(),
            );
            let size = right(&amount(Some(kib)), c"number", 100);
            let pid = right(&pid.to_string(), c"share", 74);
            gtk_label_set_selectable(pid, 1);
            gtk_label_set_selectable(size, 1);
            for child in [process, pid, bar, size] {
                gtk_box_append(line, child);
            }
        }
        text(
            self.range,
            &format!("{}–{end} dari {} proses", start + 1, rows.len()),
        );
        gtk_widget_set_sensitive(self.previous, (start > 0) as i32);
        gtk_widget_set_sensitive(self.next, (end < rows.len()) as i32);
        gtk_widget_set_visible(self.pager, (rows.len() > PAGE_SIZE) as i32);
    }
}

unsafe fn comparison(class: &CStr, share: f64) -> Ptr {
    let bar = gtk_progress_bar_new();
    gtk_widget_add_css_class(bar, c"comparison".as_ptr());
    gtk_widget_add_css_class(bar, class.as_ptr());
    gtk_widget_set_hexpand(bar, 1);
    gtk_widget_set_valign(bar, CENTER);
    gtk_progress_bar_set_fraction(bar, share);
    bar
}

unsafe fn system_only(body: Ptr, summary: Ptr, part: usize, sample: &SystemSample) {
    let (reason, context) = match part {
        4 => ("Linux mencatat buffer blok penyimpanan untuk seluruh sistem. Angka Buffers tidak memiliki rincian per PID.",
              [("Cache file ≈", sample.parts[1]), ("RAM terisi", sample.occupied)]),
        5 => ("Selisih antara RAM terisi dan kategori terukur bisa berasal dari driver, alokasi kernel lain, atau perubahan saat pembacaan. Tidak ada PID yang bisa dipastikan.",
              [("RAM terisi", sample.occupied), ("Jumlah kategori terukur", sample.parts[..5].iter().copied().sum())]),
        _ => ("RAM bebas belum dipakai oleh proses mana pun. RAM tersedia juga mencakup memori yang diperkirakan bisa dilepas Linux.",
              [("RAM tersedia ≈", sample.available), ("Total RAM", sample.total)]),
    };
    if let Some(share) = fraction(sample.parts[part], sample.total) {
        let pct = format!("{:.1}% dari RAM fisik", share * 100.).replace('.', ",");
        pair(
            summary,
            "Tanpa rincian per PID",
            c"heading",
            caption(&pct, c"muted"),
        );
        gtk_box_append(
            summary,
            comparison([c"buffers", c"residual", c"free"][part - 4], share),
        );
    } else {
        gtk_box_append(summary, caption("Tanpa rincian per PID", c"heading"));
    }
    note(summary, reason);
    for (label, value) in context {
        pair(body, label, c"", caption(&compact_amount(value), c"number"));
    }
}

unsafe extern "C" fn release(data: Ptr, _: Ptr) {
    drop(Box::from_raw(data.cast::<Weak<Categories>>()));
}

unsafe extern "C" fn clicked(widget: Ptr, data: Ptr) {
    let Some(state) = (*data.cast::<Weak<Categories>>()).upgrade() else {
        return;
    };
    if widget == state.back {
        state.back();
    } else if let Some(i) = state.physical.legend.iter().position(|row| row.0 == widget) {
        state.open(i);
    } else if let Some(part) = state.selected.get() {
        let page = state.page.get();
        state.page.set(if widget == state.previous {
            page.saturating_sub(1)
        } else {
            page + 1
        });
        state.render(part);
    }
}

unsafe extern "C" fn pressed(_: Ptr, _: i32, x: f64, y: f64, data: Ptr) {
    if let Some(state) = (*data.cast::<Weak<Categories>>()).upgrade() {
        state.pressed.set(state.hit(x, y));
    }
}

unsafe extern "C" fn released(_: Ptr, presses: i32, x: f64, y: f64, data: Ptr) {
    if let Some(state) = (*data.cast::<Weak<Categories>>()).upgrade() {
        if let (1, Some(i)) = (presses, state.pressed.take()) {
            if Some(i) == state.hit(x, y) {
                state.open(i);
            }
        }
    }
}

unsafe extern "C" fn moved(_: Ptr, x: f64, y: f64, data: Ptr) {
    if let Some(state) = (*data.cast::<Weak<Categories>>()).upgrade() {
        state.highlight(state.hit(x, y));
    }
}

unsafe extern "C" fn left(_: Ptr, data: Ptr) {
    if let Some(state) = (*data.cast::<Weak<Categories>>()).upgrade() {
        state.highlight(None);
    }
}
