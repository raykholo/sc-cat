const INK = vec3f(.29,.15,.08);
fn mask_at(r: vec4f, uv: vec2f) -> vec4<u32> {
    return sc_mask_load(r,uv);
}
// Mask bytes: part, region, fl u, fl v. See docs/coat-mask.md.
fn coat(c: vec4f, cell_rect: vec4f, fuv: vec2f) -> vec4f {
    if sc_palette(14u).y == 1. { return c; }
    let raw = mask_at(cell_rect, fuv);
    let m = vec4<u32>(raw.x & 15u, raw.y & 3u, raw.zw);
    if m.x == 0u || m.x > 8u { return c; }
    var fb = vec3f(.9529,.6275,.3216);
    if m.x == 2u { fb = vec3f(.7608,.3725,.1333); }
    if m.x == 3u || m.x == 4u { fb = vec3f(1.,.9647,.9176); }
    if m.x == 6u { fb = vec3f(.5608,.8157,.4157); }
    if m.x == 8u { fb = vec3f(.949,.6392,.6392); }
    var paint = sc_palette(m.x-1u);
    if paint.a == 0. { paint = sc_palette(0u); }
    let fl = vec2f(m.zw) / 255.;
    if m.y == 3u && fl.x > .85 && sc_palette(6u).a > 0. { paint = sc_palette(6u); }
    if m.x <= 5u || m.x == 7u {
        for (var i = 0u; i < 3u; i++) {
            let ink = sc_palette(8u+i); let g = sc_palette(11u+i);
            if ink.a > 0. && u32(g.w)%4u == m.y {
                let distance = select(length(fl-g.xy),abs(fl.x-g.x),g.w >= 4.);
                paint = vec4f(mix(paint.rgb,ink.rgb,1.-smoothstep(g.z*.4,g.z*.5,distance)),1.);
            }
        }
    }
    let weights = vec3f(.2126,.7152,.0722);
    let shade = dot(c.rgb,weights)/max(dot(fb,weights),.001);
    // A bounded highlight range keeps both black and white fur modelled.
    if sc_palette(1u).a == 0. && (m.x <= 5u || m.x == 7u) {
        var light = f32(raw.y >> 2u)/63.;
        // The Persian's long coat takes a softer shade.
        if sc_palette(15u).y == 1. { light = mix(1.,max(light,.75),.35); }
        return vec4f(paint.rgb * light, c.a);
    }
    return vec4f(clamp((paint.rgb*.88+vec3f(.025))*shade,vec3f(.008),vec3f(.98)),c.a);
}
// The cell's place in the packed per-cell tables.
fn cell_no(r: vec4f) -> u32 {
    return min(u32(r.y/CELL.y)*COLS+u32(r.x/CELL.x),u32(CHONK_BOUNDS_COUNT-1));
}
// Slot 15.z distinguishes old hosts.
fn chonk_uv(cell_rect: vec4f, fuv: vec2f) -> vec2f {
    let fs = sc_palette(15u);
    var amount = clamp(fs.x, 0., 1.);
    if fs.x == 0. && fs.z == 0. { amount = .3; }
    if amount == .3 { return fuv; }
    // The Persian's thick tail keeps its shape, but follows a lean body in.
    if fs.y == 1. && amount > .3 && (mask_at(cell_rect,fuv).y&3u) == 3u { return fuv; }
    let packed = CHONK_BOUNDS[cell_no(cell_rect)];
    let box = vec4f(f32(packed & 255u),f32((packed>>8u)&255u),f32((packed>>16u)&255u),f32(packed>>24u));
    if box.z <= box.x { return fuv; }
    let strength = (amount-.3)/select(.3,.7,amount > .3);
    let center = (box.x+box.z)*.5;
    let girth = 1.+strength*.20*sin(fuv.x*3.14159);
    let x = (fuv.x*CELL.x-center)/girth+center;
    let floor_y = GROUND*1.5;
    // Zero displacement at the back; a smooth belly arc joins chest and hips.
    let arc = sin(clamp((x-box.x)/(box.z-box.x),0.,1.)*3.14159);
    // The belly warp takes the Persian's fur along.
    let base = min(box.w+8.*f32(fs.y == 1.),floor_y-1.);
    let sag = max(strength,0.)*min(19.,max(0.,floor_y-4.-base));
    let bottom = base+sag*arc*arc;
    let py = fuv.y*CELL.y;
    let y = select(base+(py-bottom)*(floor_y-base)/max(1.,floor_y-bottom),box.y+(py-box.y)*(base-box.y)/max(1.,bottom-box.y),py < bottom);
    return vec2f(x,y)/CELL;
}
// Breed warps run before chonk; breed zero takes the exact original path.
fn breed_uv(cell_rect: vec4f, fuv: vec2f) -> vec2f {
    let fs = sc_palette(15u);
    if fs.x == 0. && fs.z == 0. { return fuv; }
    let breed = fs.y;
    if breed != 2. { return fuv; }
    var near = mask_at(cell_rect,fuv);
    var offset = vec2f(0.);
    var best = 100.;
    // Include the outline and a narrow fringe outside it.
    for (var j = -1; j <= 1; j++) {
        for (var i = -1; i <= 1; i++) {
            let d = vec2f(f32(i)*.024,f32(j)*.036);
            let m = mask_at(cell_rect,fuv+d);
            if m.x > 0u && dot(d,d) < best {
                near = m; offset = d; best = dot(d,d);
            }
        }
    }
    if best == 100. { return fuv; }
    let fl = vec2f(near.zw)/255. + vec2f(offset.x/.24,-offset.y/.32);
    // Compress the upper head into a forward, downward ear fold.
    if (near.y&3u) == 0u && fl.y < .46 {
        return fuv + vec2f(0., -.11*(1.-smoothstep(0.,.46,fl.y)));
    }
    return fuv;
}
// Assign the entire atlas stroke, including its filtered fringe, to the
// nearest painted region. Never warp unlabelled head or tail ink as torso ink.
fn art_region(r: vec4f, uv: vec2f) -> u32 {
    let m = mask_at(r,uv);
    if m.x > 0u { return m.y&3u; }
    var region = 4u; var best = 17.;
    for (var j = -4; j <= 4; j++) {
        for (var i = -4; i <= 4; i++) {
            let d = vec2f(vec2(i,j));
            let near = mask_at(r,uv+d/CELL);
            if near.x > 0u && dot(d,d) < best {
                best = dot(d,d); region = near.y&3u;
            }
        }
    }
    return region;
}
fn body_source(r: vec4f, uv: vec2f) -> vec2f {
    let grown = chonk_uv(r,uv);
    let region = art_region(r,grown);
    // A lean body draws in, and its tail with it.
    let lean = sc_palette(15u).x < .3;
    if region == 1u || (lean && region == 3u) { return grown; }
    // Keep the head, a full tail, and atlas legs at their original coordinates.
    if region == 2u {
        // The mask says where the body goes on beneath the legs.
        let g = mask_at(r,grown);
        if g.x > 15u || (g.x == 0u && g.y > 127u) {
            for (var k = 1.; k < 48.; k += 1.) {
                let q = grown-vec2f(0.,k)/CELL;
                let a = mask_at(r,q);
                if a.x > 0u && (a.y&3u) == 1u { return q-vec2f(0.,3./CELL.y); }
            }
        }
        return vec2f(-1.);
    }
    let o = art_region(r,uv);
    return select(uv,vec2f(-1.),region != 0u && (o == 1u || (lean && o == 3u)));
}
fn coat_sample(cell_rect: vec4f, fuv: vec2f) -> vec4f {
    let original = breed_uv(cell_rect,fuv);
    let settings = sc_palette(15u);
    let warp = settings.z != 0. && settings.x != .3;
    var source = original;
    if warp {
        source = body_source(cell_rect,original);
    }
    var c = vec4f(0.);
    if source.x >= 0. { c = coat(sc_atlas_sample(cell_rect,source),cell_rect,source); }
    if warp {
        if (mask_at(cell_rect,source).y&3u) == 1u {
            for (var j = -1; j <= 1; j++) {
                for (var i = -1; i <= 1; i++) {
                    let d = original+vec2f(vec2(i,j))*2./CELL;
                    // Where the Persian's fur goes on, it closes the outline itself.
                    let m = fur(cell_rect,d);
                    if sc_atlas_sample(cell_rect,body_source(cell_rect,d)).a < .5 && !(settings.y == 1. && m.x == 0u && m.z > 80u) {
                        c = vec4f(INK,c.a);
                    }
                }
            }
        }
        // Near legs lie over the body; far legs and the baked leg outline lie behind it.
        let o = mask_at(cell_rect,original);
        var leg = vec4f(INK,f32(o.w)/255.);
        var near = false;
        if o.x > 0u {
            leg.a = 0.;
            if (o.y&3u) == 2u {
                let a = sc_atlas_sample(cell_rect,original);
                leg = coat(a,cell_rect,original);
                near = a.r > .79;
            }
        }
        if near { c = over(leg,c); } else { c = over(c,leg); }
    }
    if settings.z == 0. || settings.y != 1. { return c; }
    return persian(c,cell_rect,fuv);
}
fn fur(r: vec4f, uv: vec2f) -> vec4<u32> {
    let m = mask_at(r,chonk_uv(r,uv));
    // A full tail keeps its shape, and a leg hides what was stored there: read both in place.
    if ((m.y&3u) == 3u && sc_palette(15u).x > .3) || (m.x > 0u && (m.y&3u) == 2u) { return mask_at(r,uv); }
    return m;
}
// The Persian: fur standing off the body and tail (baked into the mask's blue byte), then the
// frontal head and ruff from their own cells in place of the house head.
fn persian(c: vec4f, cell_rect: vec4f, fuv: vec2f) -> vec4f {
    let leg = art_region(cell_rect,fuv) == 2u;
    let m = fur(cell_rect,fuv);
    var out = c;
    let h = PERSIAN_HEADS[cell_no(cell_rect)];
    let d = fuv*CELL-vec2f(f32(h&255u),f32((h>>8u)&255u));
    let turn = f32((h>>16u)&63u)*.0981748;
    let k = vec2f(cos(turn),sin(turn));
    let p = vec2f(dot(d,k),d.y*k.x-d.x*k.y)*128./f32(max((h>>22u)&255u,1u));
    // Clear the house head, its ears and whiskers; the fur edge then closes the outline.
    if !leg && h != 0u && (m.x == 0u || (m.y&3u) == 0u) && length(p-vec2f(1.,-9.)) < 40. { out = vec4f(0.); }
    if m.x == 0u && m.z > 0u {
        let e = 3.-f32(m.z)/32.;
        let f = vec4f(mix(sc_palette(0u).rgb*.95,INK,clamp(e+1.5,0.,1.)),clamp(1.5-e,0.,1.));
        // Behind a leg, over everything else.
        if leg { out = over(out,f); } else { out = over(f,out); }
    }
    if h == 0u { return out; }
    let q = (p+vec2f(127.5,55.2))/CELL;
    if any(q < vec2f(0.)) || any(q > vec2f(1.)) { return out; }
    let head = cell(u32(PERSIAN_HEAD.x)+(h>>30u));
    let t = coat(sc_atlas_sample(head,q),head,q);
    return over(t,out);
}
fn over(top: vec4f, under: vec4f) -> vec4f {
    let rest = under.a*(1.-top.a);
    let alpha = top.a+rest;
    return vec4f((top.rgb*top.a+under.rgb*rest)/max(alpha,.001),alpha);
}
