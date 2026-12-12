// Mask bytes: part, region, fl u, fl v. See docs/coat-mask.md.
fn coat(c: vec4<f32>, cell_rect: vec4<f32>, fuv: vec2<f32>) -> vec4<f32> {
    if sc_palette(14u).y == 1. { return c; }
    let raw = sc_mask_load(cell_rect, fuv);
    let m = vec4<u32>(raw.x, raw.y & 3u, raw.zw);
    if m.x == 0u || m.x > 8u { return c; }
    var fi = m.x - 1u;
    var fb = vec3<f32>(.9529412,.627451,.3215686);
    if m.x == 2u { fb = vec3<f32>(.7607843,.372549,.1333333); }
    if m.x == 3u || m.x == 4u { fb = vec3<f32>(1.,.9647059,.9176471); }
    if m.x == 6u { fb = vec3<f32>(.5607843,.8156863,.4156863); }
    if m.x == 8u { fb = vec3<f32>(.9490196,.6392157,.6392157); }
    var paint = sc_palette(fi);
    if paint.a == 0. { paint = sc_palette(0u); }
    let fl = vec2<f32>(m.zw) / 255.;
    if m.y == 3u && fl.x > .85 && sc_palette(6u).a > 0. { paint = sc_palette(6u); }
    if m.x <= 5u || m.x == 7u {
        for (var i = 0u; i < 3u; i++) {
            let ink = sc_palette(8u+i); let g = sc_palette(11u+i);
            if ink.a > 0. && u32(g.w)%4u == m.y {
                var distance = length(fl-g.xy);
                if g.w >= 4. { distance = abs(fl.x-g.x); }
                let weight = 1.-smoothstep(g.z*.4,g.z*.5,distance);
                paint = vec4<f32>(mix(paint.rgb,ink.rgb,weight),1.);
            }
        }
    }
    let breed_settings = sc_palette(15u);
    if breed_settings.z > 0. && breed_settings.y == 4. && (m.x == 1u || m.x == 2u || m.x == 7u) {
        // Taper towards the belly; narrower bands on the face and legs.
        let phase = fl.x*6. + sin(fl.y*3.14159)*.32;
        let width = select(.045,.085,m.y == 1u) * (1.-.65*fl.y);
        let stripe = 1.-smoothstep(width,width+.018,abs(fract(phase)-.5));
        paint = vec4<f32>(mix(sc_palette(0u).rgb,sc_palette(1u).rgb,stripe),1.);
    }
    let weights = vec3<f32>(.2126,.7152,.0722);
    let shade = dot(c.rgb,weights)/max(dot(fb,weights),.001);
    // A bounded highlight range keeps both black and white fur modelled.
    let rgb = clamp((paint.rgb*.88+vec3<f32>(.025))*shade,vec3<f32>(.008),vec3<f32>(.98));
    if sc_palette(1u).a == 0. && (m.x <= 5u || m.x == 7u) {
        return vec4<f32>(paint.rgb * (f32(raw.y >> 2u)/63.), c.a);
    }
    return vec4<f32>(rgb,c.a);
}
// Slot 15.z distinguishes old hosts.
fn chonk_uv(cell_rect: vec4<f32>, fuv: vec2<f32>) -> vec2<f32> {
    let fs = sc_palette(15u);
    var amount = clamp(fs.x, 0., 1.);
    if fs.x == 0. && fs.z == 0. { amount = .3; }
    if amount == .3 { return fuv; }
    let n = u32(cell_rect.y/CELL.y)*COLS+u32(cell_rect.x/CELL.x);
    let packed = CHONK_BOUNDS[min(n,u32(CHONK_BOUNDS_COUNT-1))];
    let box = vec4<f32>(f32(packed & 255u),f32((packed>>8u)&255u),f32((packed>>16u)&255u),f32(packed>>24u));
    if box.z <= box.x { return fuv; }
    let original = sc_mask_load(cell_rect, fuv);
    if original.x != 0u && (original.y & 3u) != 1u { return fuv; }
    let strength = select((amount-.3)/.3,(amount-.3)/.7,amount > .3);
    let center = (box.x+box.z)*.5;
    let girth = 1.+strength*.20;
    let x = (fuv.x*CELL.x-center)/girth+center;
    let u = clamp((x-box.x)/(box.z-box.x),0.,1.);
    // Zero displacement at the back; a smooth belly arc joins chest and hips.
    let arc = sin(u*3.14159265);
    let sag = strength*min(19.,max(0.,GROUND*1.5-4.-box.w));
    let lean = min(strength,0.)*14.;
    let bottom = box.w+(sag+lean)*arc*arc;
    let y = box.y+(fuv.y*CELL.y-box.y)*(box.w-box.y)/max(1.,bottom-box.y);
    let source = vec2<f32>(x,y)/CELL;
    let sampled = sc_mask_load(cell_rect, source);
    if sampled.x != 0u && (sampled.y & 3u) != 1u { return fuv; }
    return source;
}
// Breed warps run before chonk; breed zero takes the exact original path.
fn breed_uv(cell_rect: vec4<f32>, fuv: vec2<f32>) -> vec2<f32> {
    let fs = sc_palette(15u);
    if fs.x == 0. && fs.z == 0. { return fuv; }
    let breed = fs.y;
    if breed != 1. && breed != 2. && breed != 3. { return fuv; }
    let original = sc_mask_load(cell_rect,fuv);
    var near = original;
    var offset = vec2<f32>(0.);
    var best = 100.;
    // Include the outline and a narrow fringe outside it.
    for (var j = -1; j <= 1; j++) {
        for (var i = -1; i <= 1; i++) {
            let d = vec2<f32>(f32(i)*.024,f32(j)*.036);
            let m = sc_mask_load(cell_rect,fuv+d);
            if m.x > 0u && m.x <= 8u && dot(d,d) < best {
                near = m; offset = d; best = dot(d,d);
            }
        }
    }
    if best == 100. { return fuv; }
    let region = near.y & 3u;
    let fl = vec2<f32>(near.zw)/255. + vec2<f32>(offset.x/.24,-offset.y/.32);
    if breed == 2. {
        // Compress the upper head into a forward, downward ear fold.
        if region == 0u && fl.y < .46 {
            return fuv + vec2<f32>(0., -.11*(1.-smoothstep(0.,.46,fl.y)));
        }
        return fuv;
    }
    if region == 2u { return fuv; }
    let growth = array<vec2<f32>,4>(vec2<f32>(.020,.040),vec2<f32>(.018,.024),vec2<f32>(0.),vec2<f32>(0.,select(.18,.10,breed == 3.)));
    let taper = select(1.,1.-smoothstep(.2,.8,fur_outline(fl,vec2<f32>(1.,.5),vec2<f32>(.3,.8))),region == 3u);
    var source = fuv-vec2<f32>(.5-fl.x,fl.y-.5)*growth[region]*taper;
    if breed == 3. && region != 3u { return fuv; }
    if region == 0u {
        // Move the projecting nose back towards the cheeks.
        source.x += max(0.,.5-fl.x)*.16*smoothstep(.35,.60,fl.y);
    }
    return source;
}
fn coat_sample(cell_rect: vec4<f32>, fuv: vec2<f32>) -> vec4<f32> {
    let source = chonk_uv(cell_rect,breed_uv(cell_rect,fuv));
    let c = coat(sc_atlas_sample(cell_rect,source),cell_rect,source);
    let b = sc_palette(15u);
    if b.z == 0. || (b.y != 1. && b.y != 3.) { return c; }
    let n = u32(cell_rect.y/CELL.y)*COLS+u32(cell_rect.x/CELL.x);
    let p = HEAD_BOUNDS[min(n,u32(CHONK_BOUNDS_COUNT-1))];
    let box = vec4<f32>(f32(p&255u),f32((p>>8u)&255u),f32((p>>16u)&255u),f32(p>>24u));
    if box.z <= box.x { return c; }
    let lion = b.y == 3.;
    let center = (box.xy+box.zw)*.5+vec2<f32>(-3.,7.);
    let frad = (box.zw-box.xy)*select(vec2<f32>(.58,.80),vec2<f32>(.72,.73),lion);
    let d = fur_outline(fuv*CELL,center,frad);
    let a = 1.-smoothstep(.96,1.02,d);
    let fur = sc_palette(0u).rgb;
    let brown = mix(fur,sc_palette(6u).rgb,.65);
    let color = select(fur*.94,mix(fur*.88,brown,smoothstep(.55,.94,d)),lion);
    return vec4<f32>(mix(color,c.rgb,c.a),c.a+a*(1.-c.a));
}

// One smooth, parametric silhouette for breed fur volumes.
fn fur_outline(p: vec2<f32>, center: vec2<f32>, frad: vec2<f32>) -> f32 {
    return length((p-center)/max(frad,vec2<f32>(1.)));
}
