use crate::art::{area, Art, FUR};
use crate::dashboard::{AppPage, Dashboard};
use crate::ffi::*;
use crate::inspect::{self, AppSample, History};
use crate::{connect, cross_button, describe, label, text, Process};
use std::ffi::CString;
use std::io;
use std::ptr::{null, null_mut};
use std::thread::{self, JoinHandle};

pub enum View {
    System,
    App(String, Vec<Process>),
}

enum ResultData {
    System(inspect::SystemSample),
    App(AppSample, Option<inspect::Task>),
}

pub struct Inspector {
    window: Ptr,
    title: Ptr,
    refresh: Ptr,
    status: Ptr,
    layout: Ptr,
    dashboard: Option<Dashboard>,
    scroll: Ptr,
    app_page: Option<AppPage>,
    selector: Ptr,
    selector_signal: usize,
    view: Option<View>,
    generation: u64,
    job: Option<(u64, JoinHandle<io::Result<ResultData>>)>,
    sample: Option<AppSample>,
    history: History,
    timer: u32,
}

impl Inspector {
    pub unsafe fn new(parent: Ptr) -> Box<Self> {
        let window = gtk_window_new();
        g_object_ref(window);
        gtk_window_set_transient_for(window, parent);
        gtk_window_set_modal(window, 1);
        gtk_window_set_default_size(window, 664, 612);
        gtk_widget_add_css_class(window, c"ramtop".as_ptr());
        gtk_widget_add_css_class(window, c"inspector".as_ptr());
        let layout = gtk_box_new(1, 12);
        gtk_widget_set_margin_top(layout, 4);
        gtk_widget_set_margin_bottom(layout, 16);
        gtk_widget_set_margin_start(layout, 24);
        gtk_widget_set_margin_end(layout, 24);
        gtk_window_set_child(window, layout);
        let header = gtk_box_new(0, 10);
        gtk_widget_add_css_class(header, c"inspect-header".as_ptr());
        let title = label(c"", c"inspect-title", true);
        gtk_label_set_ellipsize(title, 3);
        gtk_widget_set_hexpand(title, 1);
        let refresh = gtk_button_new_from_icon_name(c"view-refresh-symbolic".as_ptr());
        gtk_widget_add_css_class(refresh, c"tool".as_ptr());
        describe(refresh, c"Perbarui (F5)");
        let dismiss = cross_button(false);
        gtk_widget_add_css_class(dismiss, c"tool".as_ptr());
        describe(dismiss, c"Tutup");
        for child in [area(39, 30, Art::Kitten(FUR)), title, refresh, dismiss] {
            gtk_box_append(header, child);
        }
        let handle = gtk_window_handle_new();
        gtk_window_handle_set_child(handle, header);
        gtk_window_set_titlebar(window, handle);

        let selector = gtk_drop_down_new(null_mut(), null_mut());
        gtk_drop_down_set_enable_search(selector, 1);
        describe(selector, c"Pilih proses dalam pohon aplikasi");
        gtk_box_append(layout, selector);
        let status = label(c"", c"notice", true);
        gtk_box_append(layout, status);
        let scroll = gtk_scrolled_window_new();
        gtk_widget_set_vexpand(scroll, 1);
        gtk_scrolled_window_set_policy(scroll, 2, 1); // never horizontal, automatic vertical
        gtk_box_append(layout, scroll);

        let keyboard = gtk_event_controller_key_new();
        gtk_widget_add_controller(window, keyboard);
        let mut state = Box::new(Self {
            window,
            title,
            refresh,
            status,
            layout,
            dashboard: None,
            scroll,
            app_page: None,
            selector,
            selector_signal: 0,
            view: None,
            generation: 0,
            job: None,
            sample: None,
            history: History::default(),
            timer: 0,
        });
        let data = std::ptr::from_mut(&mut *state).cast();
        connect(window, c"close-request", close as *const (), data);
        connect(dismiss, c"clicked", dismiss_clicked as *const (), data);
        connect(refresh, c"clicked", refresh_clicked as *const (), data);
        connect(keyboard, c"key-pressed", key as *const (), data);
        state.selector_signal = g_signal_connect_data(
            selector,
            c"notify::selected".as_ptr(),
            (selection_changed as *const ()).cast(),
            data,
            null_mut(),
            0,
        );
        state
    }

    pub unsafe fn show(&mut self, view: View) {
        let name = match &view {
            View::System => "Memory Inspector",
            View::App(name, _) => name,
        };
        gtk_window_set_title(self.window, CString::new(name).unwrap().as_ptr());
        text(self.title, name);
        gtk_widget_set_visible(self.scroll, matches!(view, View::App(..)) as i32);
        gtk_widget_set_visible(self.selector, 0);
        self.generation += 1;
        self.view = Some(view);
        self.refresh();
        gtk_window_present(self.window);
    }

    unsafe fn refresh(&mut self) {
        if self.view.is_none()
            || self
                .job
                .as_ref()
                .is_some_and(|(id, _)| *id == self.generation)
        {
            return;
        }
        self.clear_timer();
        if self.job.is_none() && !self.start() {
            return;
        }
        let loading = self.dashboard.is_none() && self.sample.is_none();
        gtk_widget_set_visible(self.status, loading as i32);
        text(self.status, "Membaca metrik Linux…");
        gtk_widget_set_sensitive(self.refresh, 0);
        self.schedule(100, poll);
    }

    unsafe fn start(&mut self) -> bool {
        let seeds = match self.view.as_ref() {
            Some(View::System) => None,
            Some(View::App(_, seeds)) => Some(seeds.clone()),
            None => return false,
        };
        let detail = self.selected_member().map(|member| member.key);
        self.job = Some((
            self.generation,
            thread::spawn(move || match seeds {
                Some(seeds) => inspect::app_sample(&seeds, detail)
                    .map(|sample| ResultData::App(sample, detail)),
                None => inspect::system_report().map(ResultData::System),
            }),
        ));
        true
    }

    unsafe fn schedule(&mut self, delay_ms: u32, callback: unsafe extern "C" fn(Ptr) -> i32) {
        self.timer = if delay_ms == 15_000 {
            g_timeout_add_seconds(15, callback, std::ptr::from_mut(self).cast())
        } else {
            g_timeout_add(delay_ms, callback, std::ptr::from_mut(self).cast())
        };
    }

    unsafe fn clear_timer(&mut self) {
        if self.timer != 0 {
            g_source_remove(std::mem::take(&mut self.timer));
        }
    }

    unsafe fn show_app(&mut self, sample: AppSample) {
        let labels_changed = self.sample.as_ref().is_none_or(|old| {
            old.members
                .iter()
                .map(|m| (m.key, &m.label))
                .ne(sample.members.iter().map(|m| (m.key, &m.label)))
        });
        if labels_changed {
            let selected = gtk_drop_down_get_selected(self.selector) as usize;
            let old_key = selected
                .checked_sub(1)
                .and_then(|i| self.sample.as_ref()?.members.get(i))
                .map(|m| m.key);
            let index = old_key
                .and_then(|key| sample.members.iter().position(|m| m.key == key))
                .map_or(0, |i| i + 1);
            let model = gtk_string_list_new(null());
            gtk_string_list_append(model, c"Ringkasan aplikasi dan riwayat".as_ptr());
            for member in &sample.members {
                gtk_string_list_append(
                    model,
                    CString::new(member.label.as_str()).unwrap().as_ptr(),
                );
            }
            g_signal_handler_block(self.selector, self.selector_signal);
            gtk_drop_down_set_model(self.selector, model);
            gtk_drop_down_set_selected(self.selector, index as u32);
            if old_key.is_some() && index == 0 {
                gtk_adjustment_set_value(gtk_scrolled_window_get_vadjustment(self.scroll), 0.);
            }
            gtk_widget_set_visible(self.selector, (!sample.members.is_empty()) as i32);
            g_signal_handler_unblock(self.selector, self.selector_signal);
            g_object_unref(model);
        }
        if self.app_page.is_none() {
            let page = AppPage::new();
            gtk_scrolled_window_set_child(self.scroll, page.root);
            self.app_page = Some(page);
        }
        self.history.record(&sample);
        self.sample = Some(sample);
        self.render_app();
    }

    unsafe fn selected_member(&self) -> Option<&inspect::Member> {
        let index = (gtk_drop_down_get_selected(self.selector) as usize).checked_sub(1)?;
        self.sample.as_ref()?.members.get(index)
    }

    unsafe fn render_app(&self) {
        if let (Some(page), Some(sample)) = (&self.app_page, &self.sample) {
            page.update(sample, &self.history, self.selected_member());
        }
    }
}

unsafe extern "C" fn refresh_clicked(_: Ptr, data: Ptr) {
    (&mut *data.cast::<Inspector>()).refresh();
}

unsafe extern "C" fn dismiss_clicked(_: Ptr, data: Ptr) {
    close(null_mut(), data);
}

unsafe extern "C" fn key(_: Ptr, keyval: u32, _: u32, _: u32, data: Ptr) -> i32 {
    let state = &mut *data.cast::<Inspector>();
    match keyval {
        0xffc2 => state.refresh(),
        0xff1b if state.dashboard.as_ref().is_some_and(|d| d.back()) => (),
        0xff1b => return close(null_mut(), data),
        _ => return 0,
    }
    1
}

unsafe extern "C" fn close(_: Ptr, data: Ptr) -> i32 {
    let state = &mut *data.cast::<Inspector>();
    state.clear_timer();
    state.view = None;
    if let Some(dashboard) = state.dashboard.take() {
        gtk_box_remove(state.layout, dashboard.root);
    }
    state.sample = None;
    state.history = History::default();
    state.generation += 1;
    g_signal_handler_block(state.selector, state.selector_signal);
    gtk_drop_down_set_model(state.selector, null_mut());
    g_signal_handler_unblock(state.selector, state.selector_signal);
    if state.app_page.take().is_some() {
        gtk_scrolled_window_set_child(state.scroll, null_mut());
    }
    gtk_widget_set_visible(state.window, 0);
    if state.job.is_some() {
        state.schedule(100, poll);
    }
    1
}

unsafe extern "C" fn selection_changed(_: Ptr, _: Ptr, data: Ptr) {
    let state = &mut *data.cast::<Inspector>();
    gtk_adjustment_set_value(gtk_scrolled_window_get_vadjustment(state.scroll), 0.);
    state.render_app();
    if state.selected_member().is_some() {
        state.refresh();
    }
}

unsafe extern "C" fn periodic(data: Ptr) -> i32 {
    let state = &mut *data.cast::<Inspector>();
    state.timer = 0;
    state.refresh();
    0
}

unsafe extern "C" fn poll(data: Ptr) -> i32 {
    let state = &mut *data.cast::<Inspector>();
    if state
        .job
        .as_ref()
        .is_some_and(|(_, job)| !job.is_finished())
    {
        return 1;
    }
    let (id, job) = state.job.take().unwrap();
    let result = job.join();
    if id != state.generation {
        if state.start() {
            return 1;
        }
        state.timer = 0;
        return 0;
    }
    state.timer = 0;
    gtk_widget_set_sensitive(state.refresh, 1);
    gtk_widget_set_visible(state.status, 0);
    match result {
        Ok(Ok(ResultData::System(sample))) => {
            let dashboard = state.dashboard.get_or_insert_with(|| {
                let dashboard = Dashboard::new();
                gtk_box_append(state.layout, dashboard.root);
                dashboard
            });
            dashboard.update(sample);
        }
        Ok(Ok(ResultData::App(sample, detail))) => {
            state.show_app(sample);
            if state
                .selected_member()
                .is_some_and(|m| Some(m.key) != detail)
            {
                state.refresh();
                return 0;
            }
        }
        _ => {
            gtk_widget_set_visible(state.status, 1);
            text(
                state.status,
                "Data Linux tidak dapat dibaca. Coba perbarui.",
            );
        }
    }
    if matches!(state.view, Some(View::App(_, _))) {
        state.schedule(15_000, periodic);
    }
    0
}

impl Drop for Inspector {
    fn drop(&mut self) {
        unsafe {
            self.clear_timer();
            gtk_window_destroy(self.window);
            g_object_unref(self.window);
        }
    }
}
