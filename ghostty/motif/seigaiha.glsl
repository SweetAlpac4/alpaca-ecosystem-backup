// 青海波 / Seigaiha • Rosé Pine Moon, Ghostty 1.4
// Apply once to the entire terminal. Leave glyphs and explicit fills intact.
// Overlapping circles are staggered by half a repeat on alternate rows.
float pattern(vec2 p) {
    const float halfWidth = 70.0;
    vec2 q = p / halfWidth;
    float row = floor(q.y * 2.);
    float x = abs(mod(q.x - row + 1.0, 2.0) - 1.0);
    float y = q.y - 0.5 * row;
    float d = length(vec2(x, y));
    float nearWave = length(vec2(1.0 - x, y + 0.5));
    if (nearWave < 1.118034) d = nearWave;
    float inset = (1.118034 - d) * halfWidth;
    float stroke = abs(mod(inset + 4.0, 8.0) - 4.0);
    return (1.0 - smoothstep(0.34, 1.37, stroke)) * (1.0 - smoothstep(32., 35., inset));
}

// The palette is sRGB. Ghostty's OpenGL framebuffer stores linear light.
vec3 linearRGB(vec3 rgb) {
    return mix(rgb/12.92, pow((rgb + .055) / 1.055, vec3(2.4)), step(.04045, rgb));
}

void mainImage(out vec4 color, in vec2 pixel) {
    vec2 uv = pixel / iResolution.xy;
    color = texture(iChannel0, uv);
    // Match Moon directly. On the first hot reload Ghostty 1.4 can leave
    // iBackgroundColor unset until a second reload.
    vec3 base = vec3(35., 33., 54.) / 255.;
    vec3 diff = abs(color.rgb - linearRGB(base));
    if (max(diff.r, max(diff.g, diff.b)) > 0.0006) return;
    float scale = clamp(iResolution.y / 1024.0, 0.72, 1.8);
    float ink = pattern(pixel / scale);
    float edge = smoothstep(0.12, 0.65, length((uv - vec2(0.49, 0.56)) * vec2(1.12, 1.0)));
    vec3 lavender = vec3(196., 167., 231.) / 255.;
    vec3 rose = vec3(235., 153., 185.) / 255.;
    vec3 tint = mix(lavender, rose, 0.38 * (1.0 - uv.x) * (1.0 - uv.y));
    if (ink > 0.) color.rgb = linearRGB(mix(base, tint, ink * mix(0.018, 0.067, edge)));
}
