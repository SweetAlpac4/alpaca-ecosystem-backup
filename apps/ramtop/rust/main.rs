mod art;
mod dashboard;
mod ffi;
mod inspect;
mod inspector;
mod monitor;

use art::{area, Art, FUR};
use ffi::*;
use monitor::{memory, App, Process};
use std::ffi::{CStr, CString};
use std::ptr::null_mut;

const START: i32 = 1;
const END: i32 = 2;
const CENTER: i32 = 3;

unsafe fn style() -> u32 {
    let settings = g_settings_new(c"org.gnome.desktop.interface".as_ptr());
    let value = g_settings_get_string(settings, c"color-scheme".as_ptr());
    let dark = CStr::from_ptr(value) == c"prefer-dark";
    g_free(value.cast());
    g_object_unref(settings);
    let palette = if dark {
        ["fff2df", "e1c4c5", "ffbf94", "584052", "ffb2ac", "533746"]
    } else {
        ["482939", "795358", "a84239", "efd6c5", "943b47", "ffe0cd"]
    };
    let mut css = String::new();
    for (name, color) in ["ink", "secondary", "accent", "line", "stop", "key"]
        .iter()
        .zip(palette)
    {
        css.push_str(&format!("@define-color ram_{name} #{color};\n"));
    }
    let panel = if dark { 0x352638 } else { 0xfff7e9 };
    css.push_str(&format!("@define-color ram_panel #{panel:06x};\n"));
    for (i, color) in art::PART_COLORS.iter().enumerate() {
        css.push_str(&format!("@define-color ram_part{i} #{color:06x};\n"));
    }
    css.push_str(include_str!("style.css"));
    let provider = gtk_css_provider_new();
    gtk_css_provider_load_from_string(provider, CString::new(css).unwrap().as_ptr());
    gtk_style_context_add_provider_for_display(gdk_display_get_default(), provider, 801);
    g_object_unref(provider);
    panel
}

unsafe fn label(value: &CStr, class: &CStr, left: bool) -> Ptr {
    let widget = gtk_label_new(value.as_ptr());
    if !class.is_empty() {
        gtk_widget_add_css_class(widget, class.as_ptr());
    }
    if left {
        gtk_label_set_xalign(widget, 0.);
    }
    widget
}
unsafe fn text(widget: Ptr, value: &str) {
    gtk_label_set_text(widget, CString::new(value).unwrap().as_ptr());
}
unsafe fn describe(button: Ptr, name: &CStr) {
    gtk_widget_set_tooltip_text(button, name.as_ptr());
    // GTK_ACCESSIBLE_PROPERTY_LABEL, followed by the list terminator.
    gtk_accessible_update_property(button, 4, name.as_ptr(), -1i32);
}
unsafe fn cross_button(dismiss: bool) -> Ptr {
    let button = gtk_button_new();
    let (icon, class) = if dismiss {
        (area(54, 34, Art::Dismiss), c"dismiss")
    } else {
        (area(16, 16, Art::Cross), c"stop")
    };
    gtk_button_set_child(button, icon);
    gtk_widget_add_css_class(button, class.as_ptr());
    button
}

struct Row {
    container: Ptr,
    detail: Ptr,
    name: Ptr,
    usage: Ptr,
    button: Ptr,
    spacer: Ptr,
}
impl Row {
    unsafe fn new(coat: u32) -> Self {
        let container = gtk_box_new(0, 10);
        gtk_widget_set_size_request(container, -1, 40);
        gtk_widget_add_css_class(container, c"app-row".as_ptr());
        gtk_box_append(container, area(26, 0, Art::Kitten(coat)));
        let name = label(c"", c"", true);
        gtk_widget_set_hexpand(name, 1);
        gtk_label_set_max_width_chars(name, 20);
        gtk_label_set_ellipsize(name, 3);
        let detail = gtk_button_new();
        gtk_widget_set_hexpand(detail, 1);
        gtk_widget_add_css_class(detail, c"detail-link".as_ptr());
        gtk_button_set_child(detail, name);
        let usage = label(c"", c"amount", false);
        gtk_label_set_xalign(usage, 1.);
        let button = cross_button(false);
        gtk_widget_set_valign(button, CENTER);
        let spacer = gtk_box_new(0, 0);
        gtk_widget_set_size_request(spacer, 28, -1);
        for child in [detail, usage, button, spacer] {
            gtk_box_append(container, child);
        }
        Self {
            container,
            detail,
            name,
            usage,
            button,
            spacer,
        }
    }
    unsafe fn update(&self, old: Option<&App>, new: Option<&App>) {
        gtk_widget_set_visible(self.container, new.is_some() as i32);
        let Some(app) = new else { return };
        if old.is_none_or(|a| a.name != app.name) {
            text(self.name, &app.name);
            describe(
                self.detail,
                &CString::new(format!("Periksa {}", app.name)).unwrap(),
            );
            describe(
                self.button,
                &CString::new(format!("Hentikan {}", app.name)).unwrap(),
            );
        }
        if old.is_none_or(|a| a.pss != app.pss) {
            text(self.usage, &memory(app.pss));
        }
        let enabled = app.processes.iter().any(|p| p.can_stop);
        gtk_widget_set_visible(self.button, enabled as i32);
        gtk_widget_set_visible(self.spacer, (!enabled) as i32);
    }
}

struct Pending {
    name: String,
    signalled: Vec<Process>,
    failed: bool,
}

struct Window {
    window: Ptr,
    percent: Ptr,
    meter: Ptr,
    usage: Ptr,
    available: Ptr,
    stack: Ptr,
    listing: Ptr,
    prompt: Ptr,
    question: Ptr,
    cancel: Ptr,
    empty: Ptr,
    notice: Ptr,
    rows: [Row; 5],
    apps: Vec<App>,
    totals: (u64, u64),
    selected: Option<usize>,
    pending: Option<Pending>,
    timer: u32,
    inspector: Option<Box<inspector::Inspector>>,
}

// Window and signal data live through g_application_run, on GTK's main thread.
unsafe fn connect(widget: Ptr, name: &CStr, callback: *const (), data: Ptr) {
    g_signal_connect_data(widget, name.as_ptr(), callback.cast(), data, null_mut(), 0);
}

impl Window {
    unsafe fn new(app: Ptr) -> Box<Self> {
        let window = gtk_application_window_new(app);
        // Keep the visibility check valid if the window closes during the
        // one-shot confirmation timeout.
        g_object_ref(window);
        gtk_window_set_title(window, c"Ramtop".as_ptr());
        gtk_window_set_default_size(window, 424, -1);
        gtk_window_set_resizable(window, 0);
        gtk_window_set_decorated(window, 0);
        gtk_widget_add_css_class(window, c"ramtop".as_ptr());
        let frame = gtk_overlay_new();
        gtk_window_set_child(window, frame);
        let background = area(0, 0, Art::Frame(style()));
        connect(background, c"resize", art::resize as *const (), null_mut());
        gtk_overlay_set_child(frame, background);
        let panel = gtk_box_new(1, 0);
        gtk_widget_set_margin_start(panel, 50);
        gtk_widget_set_margin_end(panel, 50);
        gtk_widget_set_margin_top(panel, 138);
        gtk_widget_set_margin_bottom(panel, 52);
        gtk_overlay_add_overlay(frame, panel);
        gtk_overlay_set_measure_overlay(frame, panel, 1);

        let title = gtk_window_handle_new();
        gtk_widget_set_valign(title, START);
        gtk_widget_set_size_request(title, -1, 134);
        let close = cross_button(true);
        describe(close, c"Tutup Ramtop");
        gtk_widget_set_halign(close, END);
        gtk_widget_set_valign(close, START);
        gtk_widget_set_margin_end(close, 41);
        gtk_widget_set_margin_top(close, 51);
        gtk_window_handle_set_child(title, close);
        gtk_overlay_add_overlay(frame, title);
        let keyboard = gtk_event_controller_key_new();
        gtk_widget_add_controller(window, keyboard);

        let header = gtk_box_new(0, 10);
        let heading = label(c"RAM terpakai", c"heading", true);
        gtk_widget_set_hexpand(heading, 1);
        let percent = label(c"", c"percent", false);
        gtk_box_append(header, heading);
        gtk_box_append(header, percent);
        gtk_box_append(panel, header);
        let meter = gtk_drawing_area_new();
        gtk_drawing_area_set_content_height(meter, 16);
        gtk_widget_set_margin_top(meter, 6);
        gtk_widget_set_margin_bottom(meter, 8);
        gtk_box_append(panel, meter);
        let totals = gtk_box_new(0, 10);
        let usage = label(c"", c"stat", true);
        gtk_widget_set_hexpand(usage, 1);
        let available = label(c"", c"stat", false);
        gtk_box_append(totals, usage);
        gtk_box_append(totals, available);
        gtk_box_append(panel, totals);

        let stack = gtk_stack_new();
        gtk_widget_set_margin_top(stack, 18);
        gtk_box_append(panel, stack);
        let listing = gtk_box_new(1, 0);
        gtk_stack_add_child(stack, listing);
        let prompt = gtk_box_new(1, 10);
        gtk_widget_set_valign(prompt, CENTER);
        gtk_box_append(prompt, area(0, 50, Art::Kitten(FUR)));
        let question = label(c"", c"heading", false);
        gtk_label_set_wrap_mode(question, 2);
        let caution = label(c"Pekerjaan yang belum disimpan bisa hilang.", c"", false);
        for child in [question, caution] {
            gtk_label_set_wrap(child, 1);
            gtk_label_set_justify(child, 2);
            gtk_box_append(prompt, child);
        }
        let choices = gtk_box_new(0, 12);
        gtk_widget_set_margin_top(choices, 6);
        gtk_widget_set_halign(choices, CENTER);
        let cancel = gtk_button_new_with_label(c"Batal".as_ptr());
        let confirm = gtk_button_new_with_label(c"Hentikan".as_ptr());
        for button in [cancel, confirm] {
            gtk_widget_add_css_class(button, c"choice".as_ptr());
            gtk_box_append(choices, button);
        }
        gtk_widget_add_css_class(confirm, c"danger".as_ptr());
        gtk_box_append(prompt, choices);
        gtk_stack_add_child(stack, prompt);
        let heaviest = label(c"Aplikasi terberat", c"heading", true);
        gtk_widget_set_margin_bottom(heaviest, 6);
        gtk_box_append(listing, heaviest);
        let empty = label(c"Data proses tidak tersedia.", c"", true);
        gtk_box_append(listing, empty);
        let rows = [FUR, 0xc6b4e8, 0x9ecbc6, 0xffabab, 0xe7d6bc].map(|coat| Row::new(coat));
        for row in &rows {
            gtk_box_append(listing, row.container);
        }
        let notice = label(c"", c"notice", true);
        gtk_label_set_wrap(notice, 1);
        gtk_widget_set_margin_top(notice, 6);
        gtk_box_append(listing, notice);
        let inspect = gtk_button_new_with_label(c"Memory Inspector".as_ptr());
        gtk_widget_add_css_class(inspect, c"inspect-link".as_ptr());
        gtk_widget_set_halign(inspect, START);
        gtk_widget_set_margin_top(inspect, 8);
        gtk_box_append(listing, inspect);

        let mut state = Box::new(Self {
            window,
            percent,
            meter,
            usage,
            available,
            stack,
            listing,
            prompt,
            question,
            cancel,
            empty,
            notice,
            rows,
            apps: vec![],
            totals: (0, 0),
            selected: None,
            pending: None,
            timer: 0,
            inspector: None,
        });
        let data = std::ptr::from_mut(&mut *state).cast();
        connect(keyboard, c"key-pressed", key as *const (), data);
        connect(close, c"clicked", dismiss as *const (), window);
        connect(cancel, c"clicked", cancel_stop as *const (), data);
        connect(confirm, c"clicked", stop as *const (), data);
        connect(inspect, c"clicked", inspect_system as *const (), data);
        for row in &state.rows {
            connect(row.button, c"clicked", ask as *const (), data);
            connect(row.detail, c"clicked", inspect_app as *const (), data);
        }
        state.refresh("");
        state
    }
    unsafe fn refresh(&mut self, notice: &str) {
        let (total, available, apps) = monitor::snapshot().unwrap_or_default();
        if self.totals != (total, available) && total > 0 {
            let used = total.saturating_sub(available);
            let fraction = used as f64 / total as f64;
            text(self.percent, &format!("{:.0}%", fraction * 100.));
            art::set(self.meter, Art::Meter(fraction));
            text(self.usage, &format!("{} / {}", memory(used), memory(total)));
            text(self.available, &format!("{} tersedia", memory(available)));
            self.totals = (total, available);
        }
        gtk_widget_set_sensitive(self.listing, 1);
        gtk_widget_set_visible(self.empty, apps.is_empty() as i32);
        for (i, row) in self.rows.iter().enumerate() {
            row.update(self.apps.get(i), apps.get(i));
        }
        self.apps = apps;
        gtk_widget_set_visible(self.notice, (!notice.is_empty()) as i32);
        text(self.notice, notice);
    }

    unsafe fn inspect(&mut self, view: inspector::View) {
        let window = self.window;
        self.inspector
            .get_or_insert_with(|| inspector::Inspector::new(window))
            .show(view);
    }
}

unsafe extern "C" fn inspect_system(_: Ptr, data: Ptr) {
    (&mut *data.cast::<Window>()).inspect(inspector::View::System);
}

unsafe extern "C" fn inspect_app(button: Ptr, data: Ptr) {
    let state = &mut *data.cast::<Window>();
    if let Some(index) = state.rows.iter().position(|row| row.detail == button) {
        if let Some(app) = state.apps.get(index) {
            state.inspect(inspector::View::App(
                app.name.clone(),
                app.processes.clone(),
            ));
        }
    }
}

unsafe extern "C" fn dismiss(_: Ptr, window: Ptr) {
    gtk_window_close(window);
}

unsafe extern "C" fn key(_: Ptr, keyval: u32, _code: u32, _mods: u32, data: Ptr) -> i32 {
    if keyval == 0xffc2 {
        // F5
        let state = &mut *data.cast::<Window>();
        if state.selected.is_none() && state.pending.is_none() {
            state.refresh("");
        }
        return 1;
    }
    if keyval != 0xff1b {
        return 0;
    }
    let state = &*data.cast::<Window>();
    if state.selected.is_some() {
        cancel_stop(null_mut(), data);
    } else {
        gtk_window_close(state.window);
    }
    1
}

unsafe extern "C" fn ask(button: Ptr, data: Ptr) {
    let state = &mut *data.cast::<Window>();
    if let Some(i) = state.rows.iter().position(|row| row.button == button) {
        state.selected = Some(i);
        text(state.question, &format!("Hentikan {}?", state.apps[i].name));
        gtk_stack_set_visible_child(state.stack, state.prompt);
        gtk_widget_grab_focus(state.cancel);
    }
}

unsafe extern "C" fn cancel_stop(_: Ptr, data: Ptr) {
    let state = &mut *data.cast::<Window>();
    if let Some(i) = state.selected.take() {
        gtk_stack_set_visible_child(state.stack, state.listing);
        gtk_widget_grab_focus(state.rows[i].button);
    }
}

unsafe extern "C" fn stop(_: Ptr, data: Ptr) {
    let state = &mut *data.cast::<Window>();
    let Some(i) = state.selected.take() else {
        return;
    };
    gtk_stack_set_visible_child(state.stack, state.listing);
    gtk_widget_set_sensitive(state.listing, 0);
    let app = &mut state.apps[i];
    let mut signalled = std::mem::take(&mut app.processes);
    let failed = monitor::stop(&mut signalled);
    state.pending = Some(Pending {
        name: app.name.clone(),
        signalled,
        failed,
    });
    state.timer = g_timeout_add(900, after_stop, data);
}

unsafe extern "C" fn after_stop(data: Ptr) -> i32 {
    let state = &mut *data.cast::<Window>();
    state.timer = 0;
    if gtk_widget_get_visible(state.window) != 0 {
        if let Some(Pending {
            name,
            signalled,
            failed,
        }) = state.pending.take()
        {
            let message = if failed || signalled.iter().any(Process::running) {
                format!("Sebagian proses {name} belum berhenti.")
            } else if signalled.is_empty() {
                format!("Proses {name} sudah tidak berjalan.")
            } else {
                format!("Proses {name} yang dipilih sudah berhenti.")
            };
            state.refresh(&message);
        }
    }
    0
}

impl Drop for Window {
    fn drop(&mut self) {
        drop(self.inspector.take());
        if self.timer != 0 {
            unsafe {
                g_source_remove(self.timer);
            }
        }
        unsafe {
            g_object_unref(self.window);
        }
    }
}

unsafe extern "C" fn activate(app: Ptr, data: Ptr) {
    let mut window = gtk_application_get_active_window(app);
    if window.is_null() {
        let state = Window::new(app);
        window = state.window;
        *data.cast::<Option<Box<Window>>>() = Some(state);
    } else if let Some(state) = (&mut *data.cast::<Option<Box<Window>>>()).as_mut() {
        if state.selected.is_none() && state.pending.is_none() {
            state.refresh("");
        }
    }
    gtk_window_present(window);
}

fn main() {
    let target = match std::env::args_os().nth(1).as_deref().and_then(|arg| arg.to_str()) {
        Some("--ladybird") => Some("Ladybird"),
        Some("--alpacagpt") => Some("AlpacaGPT"),
        _ => None,
    };
    if let Some(target) = target {
        match monitor::browser_usage(target) {
            Ok((pss, count)) => println!("{} · {} proses", memory(pss), count),
            Err(_) => std::process::exit(1),
        }
        return;
    }
    // Respect GTK's renderer choice. In explicit Cairo mode GTK can skip
    // initializing unused GPU drivers, including the software GL stack.
    if std::env::var("GSK_RENDERER").as_deref() == Ok("cairo")
        && std::env::var_os("GDK_DISABLE").is_none()
    {
        std::env::set_var("GDK_DISABLE", "gl,vulkan");
    }
    unsafe {
        let app = gtk_application_new(c"local.alpaca.Ramtop".as_ptr(), 0);
        let mut state: Option<Box<Window>> = None;
        connect(
            app,
            c"activate",
            activate as *const (),
            std::ptr::from_mut(&mut state).cast(),
        );
        let code = g_application_run(app, 0, null_mut());
        g_object_unref(app);
        drop(state);
        std::process::exit(code);
    }
}
