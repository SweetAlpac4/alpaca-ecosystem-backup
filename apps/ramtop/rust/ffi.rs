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
    pub fn gtk_window_new() -> Ptr;
    pub fn gtk_window_set_transient_for(window: Ptr, parent: Ptr);
    pub fn gtk_window_set_modal(window: Ptr, modal: i32);
    pub fn gtk_window_destroy(window: Ptr);
    pub fn gtk_window_set_title(window: Ptr, title: Str);
    pub fn gtk_window_set_titlebar(window: Ptr, titlebar: Ptr);
    pub fn gtk_window_set_default_size(window: Ptr, w: i32, h: i32);
    pub fn gtk_window_set_resizable(window: Ptr, value: i32);
    pub fn gtk_window_set_decorated(window: Ptr, value: i32);
    pub fn gtk_window_set_child(window: Ptr, child: Ptr);
    pub fn gtk_window_present(window: Ptr);
    pub fn gtk_window_close(window: Ptr);
    pub fn gtk_window_handle_new() -> Ptr;
    pub fn gtk_window_handle_set_child(handle: Ptr, child: Ptr);
    pub fn gtk_widget_get_native(widget: Ptr) -> Ptr;
    pub fn gtk_widget_get_ancestor(widget: Ptr, widget_type: usize) -> Ptr;
    pub fn gtk_native_get_surface(native: Ptr) -> Ptr;
    pub fn gdk_surface_set_input_region(surface: Ptr, region: Ptr);
    pub fn gtk_event_controller_key_new() -> Ptr;
    pub fn gtk_event_controller_motion_new() -> Ptr;
    pub fn gtk_gesture_click_new() -> Ptr;
    pub fn gtk_gesture_single_set_button(gesture: Ptr, button: u32);
    pub fn gtk_widget_add_controller(widget: Ptr, controller: Ptr);
    pub fn gtk_widget_add_css_class(widget: Ptr, style: Str);
    pub fn gtk_widget_remove_css_class(widget: Ptr, style: Str);
    pub fn gtk_widget_set_cursor_from_name(widget: Ptr, name: Str);
    pub fn gtk_widget_get_width(widget: Ptr) -> i32;
    pub fn gtk_widget_get_height(widget: Ptr) -> i32;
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
    pub fn gtk_box_remove(parent: Ptr, child: Ptr);
    pub fn gtk_box_set_homogeneous(widget: Ptr, homogeneous: i32);
    pub fn gtk_expander_new(title: Str) -> Ptr;
    pub fn gtk_expander_set_child(expander: Ptr, child: Ptr);
    pub fn gtk_expander_get_child(expander: Ptr) -> Ptr;
    pub fn gtk_expander_set_label(expander: Ptr, label: Str);
    pub fn gtk_expander_get_expanded(expander: Ptr) -> i32;
    pub fn gtk_expander_set_expanded(expander: Ptr, expanded: i32);
    pub fn gtk_progress_bar_new() -> Ptr;
    pub fn gtk_progress_bar_set_fraction(bar: Ptr, fraction: f64);
    pub fn gtk_stack_new() -> Ptr;
    pub fn gtk_stack_add_child(stack: Ptr, child: Ptr) -> Ptr;
    pub fn gtk_stack_add_titled(stack: Ptr, child: Ptr, name: Str, title: Str) -> Ptr;
    pub fn gtk_stack_set_transition_type(stack: Ptr, transition: i32);
    pub fn gtk_stack_set_transition_duration(stack: Ptr, duration: u32);
    pub fn gtk_stack_switcher_new() -> Ptr;
    pub fn gtk_stack_switcher_set_stack(switcher: Ptr, stack: Ptr);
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
    pub fn gtk_label_set_selectable(widget: Ptr, value: i32);
    pub fn gtk_scrolled_window_new() -> Ptr;
    pub fn gtk_scrolled_window_set_child(widget: Ptr, child: Ptr);
    pub fn gtk_scrolled_window_set_policy(widget: Ptr, horizontal: i32, vertical: i32);
    pub fn gtk_viewport_new(horizontal: Ptr, vertical: Ptr) -> Ptr;
    pub fn gtk_viewport_get_type() -> usize;
    pub fn gtk_viewport_scroll_to(viewport: Ptr, child: Ptr, info: Ptr);
    pub fn gtk_viewport_set_child(viewport: Ptr, child: Ptr);
    pub fn gtk_scrolled_window_get_vadjustment(widget: Ptr) -> Ptr;
    pub fn gtk_adjustment_set_value(adjustment: Ptr, value: f64);
    pub fn gtk_widget_set_vexpand(widget: Ptr, value: i32);
    pub fn gtk_drop_down_new(model: Ptr, expression: Ptr) -> Ptr;
    pub fn gtk_drop_down_set_model(widget: Ptr, model: Ptr);
    pub fn gtk_drop_down_get_selected(widget: Ptr) -> u32;
    pub fn gtk_drop_down_set_selected(widget: Ptr, position: u32);
    pub fn gtk_drop_down_set_enable_search(widget: Ptr, search: i32);
    pub fn gtk_string_list_new(strings: *const Str) -> Ptr;
    pub fn gtk_string_list_append(list: Ptr, string: Str);
    pub fn gtk_button_new() -> Ptr;
    pub fn gtk_button_new_from_icon_name(name: Str) -> Ptr;
    pub fn gtk_button_new_with_label(text: Str) -> Ptr;
    pub fn gtk_button_set_child(widget: Ptr, child: Ptr);
    pub fn gtk_css_provider_new() -> Ptr;
    pub fn gtk_css_provider_load_from_string(provider: Ptr, css: Str);
    pub fn gdk_display_get_default() -> Ptr;
    pub fn gtk_style_context_add_provider_for_display(display: Ptr, provider: Ptr, priority: u32);
}
#[link(name = "gio-2.0")]
unsafe extern "C" {
    pub fn g_file_new_for_path(path: Str) -> Ptr;
    pub fn g_file_query_filesystem_info(file: Ptr, attributes: Str, cancel: Ptr, error: Ptr)
        -> Ptr;
    pub fn g_file_info_has_attribute(info: Ptr, attribute: Str) -> i32;
    pub fn g_file_info_get_attribute_uint64(info: Ptr, attribute: Str) -> u64;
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
    pub fn g_signal_handler_block(obj: Ptr, id: usize);
    pub fn g_signal_handler_unblock(obj: Ptr, id: usize);
}
#[link(name = "glib-2.0")]
unsafe extern "C" {
    pub fn g_free(obj: Ptr);
    pub fn g_timeout_add(ms: u32, callback: unsafe extern "C" fn(Ptr) -> i32, data: Ptr) -> u32;
    pub fn g_timeout_add_seconds(
        seconds: u32,
        callback: unsafe extern "C" fn(Ptr) -> i32,
        data: Ptr,
    ) -> u32;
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
    pub fn cairo_arc(cr: Ptr, cx: f64, cy: f64, radius: f64, start: f64, end: f64);
    pub fn cairo_set_line_width(cr: Ptr, width: f64);
    pub fn cairo_move_to(cr: Ptr, x: f64, y: f64);
    pub fn cairo_line_to(cr: Ptr, x: f64, y: f64);
    pub fn cairo_stroke_preserve(cr: Ptr);
    pub fn cairo_stroke(cr: Ptr);
    pub fn cairo_fill(cr: Ptr);
    pub fn cairo_region_create() -> Ptr;
    pub fn cairo_region_union_rectangle(region: Ptr, rect: *const Rectangle) -> i32;
    pub fn cairo_region_destroy(region: Ptr);
}
