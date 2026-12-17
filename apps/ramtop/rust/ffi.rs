// GTK 4 / Cairo stable C ABI on Ubuntu. Widget ownership stays with GTK.
use std::ffi::{c_char, c_void};
pub type Ptr = *mut c_void;
type Str = *const c_char;
pub type Draw = unsafe extern "C" fn(Ptr, Ptr, i32, i32, Ptr);
pub type Notify = unsafe extern "C" fn(Ptr);
#[repr(C)]
#[derive(Default)]
pub struct Rgba {
    pub r: f32,
    pub g: f32,
    pub b: f32,
    pub a: f32,
}
#[repr(C)]
pub struct Rectangle(pub i32, pub i32, pub i32, pub i32);

#[link(name = "libgtk-4.so.1", kind = "dylib", modifiers = "+verbatim")]
unsafe extern "C" {
    pub fn gtk_application_new(id: Str, flags: i32) -> Ptr;
    pub fn gtk_application_window_new(app: Ptr) -> Ptr;
    pub fn gtk_application_get_active_window(app: Ptr) -> Ptr;
    pub fn gtk_window_set_title(window: Ptr, title: Str);
    pub fn gtk_window_set_default_size(window: Ptr, w: i32, h: i32);
    pub fn gtk_window_set_resizable(window: Ptr, value: i32);
    pub fn gtk_window_set_decorated(window: Ptr, value: i32);
    pub fn gtk_window_set_child(window: Ptr, child: Ptr);
    pub fn gtk_window_present(window: Ptr);
    pub fn gtk_window_close(window: Ptr);
    pub fn gtk_window_handle_new() -> Ptr;
    pub fn gtk_window_handle_set_child(handle: Ptr, child: Ptr);
    pub fn gtk_widget_get_native(widget: Ptr) -> Ptr;
    pub fn gtk_native_get_surface(native: Ptr) -> Ptr;
    pub fn gdk_surface_set_input_region(surface: Ptr, region: Ptr);
    pub fn gtk_event_controller_key_new() -> Ptr;
    pub fn gtk_widget_add_controller(widget: Ptr, controller: Ptr);
    pub fn gtk_widget_add_css_class(widget: Ptr, style: Str);
    pub fn gtk_widget_set_size_request(widget: Ptr, w: i32, h: i32);
    pub fn gtk_widget_set_margin_start(widget: Ptr, value: i32);
    pub fn gtk_widget_set_margin_end(widget: Ptr, value: i32);
    pub fn gtk_widget_set_margin_top(widget: Ptr, value: i32);
    pub fn gtk_widget_set_margin_bottom(widget: Ptr, value: i32);
    pub fn gtk_widget_set_valign(widget: Ptr, value: i32);
    pub fn gtk_widget_set_halign(widget: Ptr, value: i32);
    pub fn gtk_widget_set_hexpand(widget: Ptr, value: i32);
    pub fn gtk_widget_set_can_target(widget: Ptr, value: i32);
    pub fn gtk_widget_set_sensitive(widget: Ptr, value: i32);
    pub fn gtk_widget_set_visible(widget: Ptr, value: i32);
    pub fn gtk_widget_get_visible(widget: Ptr) -> i32;
    pub fn gtk_widget_get_color(widget: Ptr, color: *mut Rgba);
    pub fn gtk_widget_grab_focus(widget: Ptr) -> i32;
    pub fn gtk_widget_set_tooltip_text(widget: Ptr, value: Str);
    pub fn gtk_accessible_update_property(widget: Ptr, property: i32, ...);
    pub fn gtk_overlay_new() -> Ptr;
    pub fn gtk_overlay_set_child(widget: Ptr, child: Ptr);
    pub fn gtk_overlay_add_overlay(widget: Ptr, child: Ptr);
    pub fn gtk_overlay_set_measure_overlay(widget: Ptr, child: Ptr, measure: i32);
    pub fn gtk_box_new(orientation: i32, spacing: i32) -> Ptr;
    pub fn gtk_box_append(parent: Ptr, child: Ptr);
    pub fn gtk_stack_new() -> Ptr;
    pub fn gtk_stack_add_child(stack: Ptr, child: Ptr) -> Ptr;
    pub fn gtk_stack_set_visible_child(stack: Ptr, child: Ptr);
    pub fn gtk_drawing_area_new() -> Ptr;
    pub fn gtk_drawing_area_set_content_width(widget: Ptr, n: i32);
    pub fn gtk_drawing_area_set_content_height(widget: Ptr, n: i32);
    pub fn gtk_drawing_area_set_draw_func(
        widget: Ptr,
        draw: Draw,
        data: Ptr,
        notify: Option<Notify>,
    );
    pub fn gtk_label_new(text: Str) -> Ptr;
    pub fn gtk_label_set_text(widget: Ptr, text: Str);
    pub fn gtk_label_set_xalign(widget: Ptr, alignment: f32);
    pub fn gtk_label_set_justify(widget: Ptr, value: i32);
    pub fn gtk_label_set_wrap(widget: Ptr, value: i32);
    pub fn gtk_label_set_wrap_mode(widget: Ptr, value: i32);
    pub fn gtk_label_set_max_width_chars(widget: Ptr, value: i32);
    pub fn gtk_label_set_ellipsize(widget: Ptr, value: i32);
    pub fn gtk_button_new() -> Ptr;
    pub fn gtk_button_new_with_label(text: Str) -> Ptr;
    pub fn gtk_button_set_child(widget: Ptr, child: Ptr);
    pub fn gtk_css_provider_new() -> Ptr;
    pub fn gtk_css_provider_load_from_string(provider: Ptr, css: Str);
    pub fn gdk_display_get_default() -> Ptr;
    pub fn gtk_style_context_add_provider_for_display(display: Ptr, provider: Ptr, priority: u32);
}
#[link(name = "gio-2.0")]
unsafe extern "C" {
    pub fn g_settings_new(id: Str) -> Ptr;
    pub fn g_settings_get_string(settings: Ptr, key: Str) -> *mut c_char;
    pub fn g_application_run(app: Ptr, argc: i32, argv: *mut *mut c_char) -> i32;
}
#[link(name = "gobject-2.0")]
unsafe extern "C" {
    pub fn g_signal_connect_data(
        obj: Ptr,
        name: Str,
        callback: *const c_void,
        data: Ptr,
        notify: Ptr,
        flags: i32,
    ) -> usize;
    pub fn g_object_ref(obj: Ptr) -> Ptr;
    pub fn g_object_unref(obj: Ptr);
}
#[link(name = "glib-2.0")]
unsafe extern "C" {
    pub fn g_free(obj: Ptr);
    pub fn g_timeout_add(ms: u32, callback: unsafe extern "C" fn(Ptr) -> i32, data: Ptr) -> u32;
    pub fn g_source_remove(id: u32) -> i32;
}
#[link(name = "cairo")]
unsafe extern "C" {
    pub fn cairo_create(surface: Ptr) -> Ptr;
    pub fn cairo_destroy(cr: Ptr);
    pub fn cairo_image_surface_create(format: i32, w: i32, h: i32) -> Ptr;
    pub fn cairo_surface_destroy(surface: Ptr);
    pub fn cairo_set_source_surface(cr: Ptr, surface: Ptr, x: f64, y: f64);
    pub fn cairo_paint(cr: Ptr);
    pub fn cairo_set_antialias(cr: Ptr, mode: i32);
    pub fn cairo_scale(cr: Ptr, x: f64, y: f64);
    pub fn cairo_translate(cr: Ptr, x: f64, y: f64);
    pub fn cairo_save(cr: Ptr);
    pub fn cairo_restore(cr: Ptr);
    pub fn cairo_set_source_rgb(cr: Ptr, r: f64, g: f64, b: f64);
    pub fn cairo_set_source_rgba(cr: Ptr, r: f64, g: f64, b: f64, a: f64);
    pub fn cairo_rectangle(cr: Ptr, x: f64, y: f64, w: f64, h: f64);
    pub fn cairo_fill(cr: Ptr);
    pub fn cairo_region_create() -> Ptr;
    pub fn cairo_region_union_rectangle(region: Ptr, rect: *const Rectangle) -> i32;
    pub fn cairo_region_destroy(region: Ptr);
}
