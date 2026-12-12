// Mask bytes: part, region, local u, local v. See docs/coat-mask.md.
fn coat(c: vec4<f32>, cell_rect: vec4<f32>, uv: vec2<f32>) -> vec4<f32> {
    if sc_palette(14u).y == 1.0 { return c; }
    let raw = sc_mask_load(cell_rect, uv);
    let m = vec4<u32>(raw.x, raw.y & 3u, raw.zw);
    if m.x == 0u || m.x > 8u { return c; }
    var index = m.x - 1u;
    var base = vec3<f32>(0.9529412,0.627451,0.3215686);
    if m.x == 2u { base = vec3<f32>(0.7607843,0.372549,0.1333333); }
    if m.x == 3u || m.x == 4u { base = vec3<f32>(1.0,0.9647059,0.9176471); }
    if m.x == 6u { base = vec3<f32>(0.5607843,0.8156863,0.4156863); }
    if m.x == 8u { base = vec3<f32>(0.9490196,0.6392157,0.6392157); }
    var paint = sc_palette(index);
    if m.x == 5u { base = vec3<f32>(0.9529412,0.627451,0.3215686); }
    if paint.a == 0.0 { paint = sc_palette(0u); }
    let local = vec2<f32>(m.zw) / 255.0;
    if m.y == 3u && local.x > 0.85 && sc_palette(6u).a > 0.0 { paint = sc_palette(6u); }
    if m.x <= 5u || m.x == 7u {
        for (var i = 0u; i < 3u; i++) {
            let ink = sc_palette(8u+i); let g = sc_palette(11u+i);
            if ink.a > 0.0 && u32(g.w)%4u == m.y {
                var distance = length(local-g.xy);
                if g.w >= 4.0 { distance = abs(local.x-g.x); }
                let weight = 1.0-smoothstep(g.z*0.4,g.z*0.5,distance);
                paint = vec4<f32>(mix(paint.rgb,ink.rgb,weight),1.0);
            }
        }
    }
    let weights = vec3<f32>(0.2126,0.7152,0.0722);
    let shade = dot(c.rgb,weights)/max(dot(base,weights),0.001);
    // A bounded highlight range keeps both black and white fur modelled.
    let rgb = clamp((paint.rgb*0.88+vec3<f32>(0.025))*shade,vec3<f32>(0.008),vec3<f32>(0.98));
    if sc_palette(1u).a == 0.0 && (m.x <= 5u || m.x == 7u) {
        return vec4<f32>(paint.rgb * (f32(raw.y >> 2u)/63.0), c.a);
    }
    return vec4<f32>(rgb,c.a);
}
// Slot 15.y/z are reserved for breed and size; z also distinguishes old hosts.
fn chonk_uv(cell_rect: vec4<f32>, uv: vec2<f32>) -> vec2<f32> {
    let settings = sc_palette(15u);
    var amount = clamp(settings.x, 0.0, 1.0);
    if settings.x == 0.0 && settings.z == 0.0 { amount = 0.3; }
    if amount == 0.3 { return uv; }
    let delta = amount - 0.3;
    let original = sc_mask_load(cell_rect, uv);
    // Head, legs, tail, and props always keep their original samples.
    if original.x != 0u && (original.y & 3u) != 1u { return uv; }
    var source = uv;
    // Find the nearest body texel, including just outside its outlined silhouette.
    var best = 100.0;
    var body = vec4<u32>(0u);
    for (var j = -1; j <= 1; j++) {
        for (var i = -1; i <= 1; i++) {
            let offset = vec2<f32>(f32(i)*0.035, f32(j)*0.035);
            let m = sc_mask_load(cell_rect, clamp(uv+offset,vec2<f32>(0.0),vec2<f32>(1.0)));
            if m.x >= 1u && m.x <= 3u && (m.y & 3u) == 1u && dot(offset,offset) < best {
                best = dot(offset,offset); body = m;
            }
        }
    }
    if best == 100.0 { return uv; }
    let local = vec2<f32>(body.zw)/255.0;
    // Inverse horizontal girth and lower-belly sag; the back never rises.
    source = uv - delta*vec2<f32>((0.5-local.x)*0.10, local.y*local.y*0.055);
    let sampled = sc_mask_load(cell_rect, source);
    if sampled.x != 0u && (sampled.y & 3u) != 1u { return uv; }
    return source;
}
fn coat_sample(cell_rect: vec4<f32>, uv: vec2<f32>) -> vec4<f32> {
    let source = chonk_uv(cell_rect,uv);
    return coat(sc_atlas_sample(cell_rect,source),cell_rect,source);
}
