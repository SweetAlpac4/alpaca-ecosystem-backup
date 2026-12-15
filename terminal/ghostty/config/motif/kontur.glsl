// Kontur • Rosé Pine Moon, Ghostty 1.4
// Apply once to the entire terminal. Leave glyphs and explicit fills intact.
// Draw every level set at the same optical weight, regardless of the slope.
float pattern(vec2 p) {
    vec2 q = p * 0.0064;
    q += vec2(.68*sin(.93*q.y+.71*q.x), .72*cos(.98*q.x-.4*q.y));
    float z = 3.90*sin(.73*q.x+.65*q.y) + 3.80*cos(1.06*q.y-.42*q.x)
            + 1.60*sin(1.55*q.x-1.25*q.y) + .43*cos(2.60*q.x+2.41*q.y);
    float slope = max(length(vec2(dFdx(z), dFdy(z))), .003);
    float stroke = abs(fract(z + .5) - .5) / slope;
    float indexWeight = mod(floor(z + .5), 5.) == 0. ? 1.0 : .68;
    return (1. - smoothstep(.15, 1.33, stroke)) * indexWeight;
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
    if (ink > 0.) color.rgb = linearRGB(mix(base, tint, ink * mix(.022, .089, edge)));
}
