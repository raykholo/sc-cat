// The idle visit.  After five minutes with the pointer unmoved (and nothing held, running, or clicked) a cat that
// is out of sight walks in at the height of the view gizmo (an edge of kind 3), sits beside it, bats it, and
// then, while it sits and watches, asks the host to turn the view slowly (`idle_turn`).  The host stops and puts
// the view back on the first input of any kind; the cat sees the pointer move or a button press, flicks its
// tail once more if it has the time and trots off.  Study: v8-idle/studies.py.
//   ph 0 walk in, 1 sit, 2 look up, 3 tap, 4 side swipe, 5 watch the view turn, 6 satisfied flick, 7 trot off.
const IDLE_WATCH_MAX = 40.;   // the host's own turn ends by itself after two turns, about 36 s at 20 degrees
fn idle_start(g: vec4f, view: vec2f) -> Act {
    var ac = act_zero();
    let s = cat_size(); let rs = ride_scale();
    let from_left = g.x+g.z*.5 > view.x*.5;
    let face = select(-1.,1.,from_left);
    ac.a = vec4f(A_IDLE,0.,0.,face);
    ac = act_at(ac,select(view.x+s.x,-s.x,from_left),g.y+g.w+16.*rs);
    ac.e = g;
    return ac;
}
fn idle_stop_x(ac: Act) -> f32 { return ac.e.x+ac.e.z*.5-ac.a.w*52.*ride_scale(); }
fn idle_update(ac0: Act, dt: f32, view: vec2f, moved: bool) -> Act {
    var ac = ac0; let k = cat_k(); let s = cat_size();
    if (sc.reduced_motion > .5) { return act_end(ac,2.); }
    var ph = ac.a.y; var pos = act_pos(ac);
    let g = edge_gizmo();
    if (g.z > 0.) { ac.e = g; }
    if (ph < 7. && (moved || g.z <= 0.)) {
        if (ph == 0.) { return act_end(ac,2.); }
        ac = act_ph(ac,7.); ph = 7.;
    }
    ac.a.z += dt;
    let t = ac.a.z;
    let face = ac.a.w;
    if (ph == 0.) {
        let xs = idle_stop_x(ac);
        pos.x += face*WALK_SPEED*k*dt;
        if ((pos.x-xs)*face >= 0.) { pos.x = xs; ac = act_ph(ac,1.); }
        ac = act_at(ac,pos.x,g.y+g.w+16.*ride_scale());
    } else if (ph == 1. && t >= .5) { ac = act_ph(ac,2.); }
    else if (ph == 2. && t >= .4) { ac = act_ph(ac,3.); }
    else if (ph == 3. && t >= .5625) { ac = act_ph(ac,4.); }
    else if (ph == 4. && t >= .375) { ac = act_ph(ac,5.); }
    else if (ph == 5. && t >= IDLE_WATCH_MAX) { ac = act_ph(ac,6.); }
    else if (ph == 6. && t >= 2.5) { ac = act_ph(ac,7.); }
    else if (ph == 7.) {
        pos.x -= face*RUN_SPEED*k*dt;
        ac = act_at(ac,pos.x,pos.y);
        if (pos.x < -s.x || pos.x > view.x+s.x) { return act_end(ac,2.); }
    }
    return ac;
}
// How fast the host should turn the view, degrees per second: only while the cat watches.
fn idle_turn() -> f32 {
    let a = textureLoad(sc_state,vec2<i32>(4,0),0);
    if (sc.reduced_motion > .5 || a.x != A_IDLE || a.y != 5.) { return tree_turn(); }
    return IDLE_SPIN;
}
fn idle_draw(ac: Act) -> Draw {
    let t = ac.a.z; let ph = ac.a.y; let face = ac.a.w; let pos = act_pos(ac);
    let gy = pos.y;
    if (ph == 0.) { return draw_stand(gait(pos.x,face,WALK,WALK_STRIDE),snap(pos.x,face,WALK,WALK_STRIDE),gy,face); }
    if (ph == 7.) {
        let out = -face;
        return draw_stand(gait(pos.x,out,RUN,RUN_STRIDE),snap(pos.x,out,RUN,RUN_STRIDE),gy,out);
    }
    var c = SIT.x+floor(t*SIT.z)%4.;
    if (ph == 2.) { c = WATCH.x+1.; }
    else if (ph == 3.) { c = BAT.x+select(0.,1.,t >= .25 && t < .4375); }
    else if (ph == 4.) { c = BAT.x+select(3.,2.,t < .25); }
    else if (ph == 5.) {
        var look = array<f32,4>(0.,1.,2.,1.);
        c = WATCH.x+look[u32(floor(t/1.2))%4u];
    } else if (ph == 6.) {
        var fl = array<f32,4>(0.,1.,2.,1.);
        c = FLICK.x+fl[u32(floor(t*FLICK.z))%4u];
    }
    return draw_stand(c,pos.x,gy,face);
}

// ---- three habits: after a save, while the app works, and a pat beside a resting pointer ----
// They start only from a cat that sits or loafs on the floor, so never during a climb, a dive, a ride, or a tree
// visit.  State texel (4, 17): seconds the pointer has rested on the host's controls, seconds the app has worked,
// and what is left of the wait before the next save stretch and the next pat, in turns of the 8 second clock (a
// half can't count down minutes by a frame at a time).  Act slots: h the pointer at the start and the fewest
// edges since; for the pat also e the bar and g.x the way to it.
//   A_SAVED  ph 0 stretch, sit, slow blink toward the pointer, 1 cut short: rise from the stretch.
//   A_WORK   ph 0 lie and watch with a flicking tail, 1 rise.
//   A_PAT    ph 0 walk up to the bar, 1 two pats at its edge, 2 look at the pointer, 3 walk back to free floor.
const A_SAVED = 8.;
const A_WORK = 9.;
const A_PAT = 10.;
const SAVED_TURNS = 24.;      // at least 184 s between two save stretches
const PAT_TURNS = 39.;        // at least 304 s between two pats
const PAT_REACH = 80.;        // points from the pointer to the end of its bar: about two buttons
const PAT_LEN = 2.2;
const RISE_LEN = .5;

fn habit_start(act: f32, x: f32, face: f32, pt: vec2f) -> Act {
    var ac = act_zero();
    ac.a = vec4f(act,0.,0.,face);
    ac.h = vec4f(pt,f32(sc.edge_count),0.);
    return act_at(ac,x,floor_y());
}
// A bar lower than a raised paw gets a low swat from a crouch, any other the side swipe of a sitting cat.
fn pat_low(ac: Act) -> bool { return ac.e.y > floor_y()-56.*cat_k(); }
// Where the cat's middle is when it is `off` cell points from the end of the bar.
fn pat_x(ac: Act, off: f32) -> f32 {
    return select(ac.e.x+ac.e.z,ac.e.x,ac.g.x > 0.)-ac.g.x*off*cat_k();
}
// The paw reaches 71 cell points (the low swat 77): 2 of them on the bar's frame, none over what is in it.
fn pat_sit(ac: Act) -> f32 { return pat_x(ac,select(69.,75.,pat_low(ac))); }
// The floor from x to the bar is in the view and off every other panel, bar, menu, and gizmo.
fn pat_clear(ac: Act, x: f32) -> bool {
    let to = pat_sit(ac); let half = 85.*cat_k(); let gy = floor_y();
    return box_clear(vec4f(min(x,to)-half,gy-GROUND*cat_k(),max(x,to)+half,gy-1.),ac.e);
}
// The host lists its bars and menus, not the buttons in them: the cat pats the end of the bar next to the pointer.
fn pat_start(x: f32, pt: vec2f) -> Act {
    let k = cat_k(); let gy = floor_y();
    for (var i = 0u; i < min(sc.edge_count,16u); i++) {
        let e = sc_edge(i); let r = e.rect;
        if (e.kind < 1u || e.kind > 2u || any(pt < r.xy) || any(pt > r.xy+r.zw) || r.y > gy-8.*k || r.y+r.w < gy-60.*k) { continue; }
        let face = select(-1.,1.,r.x+r.z*.5 > x);
        var ac = habit_start(A_PAT,x,face,pt);
        ac.e = r; ac.g.x = face;
        if (abs(pt.x-pat_x(ac,0.)) < PAT_REACH && pat_clear(ac,x)) { return ac; }
    }
    return act_zero();
}
fn habit_update(ac0: Act, dt: f32, pt: vec2f) -> Act {
    var ac = ac0; let ph = ac.a.y; var x = act_pos(ac).x;
    ac.a.z = min(ac.a.z+dt,15.);
    let t = ac.a.z;
    // A press, a tool, a panel that opens, or a turning part ends each of them (work: not the tool).  One that goes
    // away doesn't: the Save button's edge leaves with the save the cat answers.
    let stop = (sc.activity&select(3u,1u,ac.a.x == A_WORK)) != 0u || f32(sc.edge_count) > ac.h.z || abs(sc_value(12u)) > .15;
    ac.h.z = min(ac.h.z,f32(sc.edge_count));
    if (ac.a.x == A_PAT) {
        ac.e = edge_find(ac.e);
        if (ac.e.z <= 0. || !pat_clear(ac,x)) { return act_end(ac,1.); }
        let stp = WALK_SPEED*cat_k()*dt;
        if (ph < 3. && (stop || length(pt-ac.h.xy) > 24.)) { ac = act_ph(ac,3.); }
        else if (ph == 0.) {
            // The walk's whiskers are longer than the paw: it stops a little short, and sits down that much closer.
            let d = pat_x(ac,78.)-x;
            x += clamp(d,-stp,stp);
            if (abs(d) <= stp) { x = pat_sit(ac); ac = act_ph(ac,1.); }
        } else if (ph == 1. && t >= PAT_LEN) { ac = act_ph(ac,2.); }
        else if (ph == 2. && t >= 2.5) { ac = act_ph(ac,3.); }
        else if (ph == 3.) { x -= ac.g.x*stp; }
        ac = act_at(ac,x,floor_y());
        if (ac.a.y == 3.) {
            let there = free_at(x);
            ac.a.w = select(-ac.g.x,ac.g.x,there);   // away from the bar, and round to it again at the end
            if (there) { return act_end(ac,1.); }
        }
        return ac;
    }
    if (!free_at(x) || (ph == 1. && t >= RISE_LEN)) { return act_end(ac,1.); }
    ac = act_at(ac,x,floor_y());
    if (ph == 1.) { return ac; }
    if (ac.a.x == A_WORK) {
        if (stop || (sc.activity&2u) == 0u) { ac = act_ph(ac,1.); }
        return ac;
    }
    let after = t-stretch_len();
    if (stop || (ac.h.x >= 0. && pt.x < 0.)) {
        if (after < 0.) { return act_ph(ac,1.); }
        return act_end(ac,1.);
    }
    if (after >= 0. && pt.x >= 0. && abs(pt.x-x) > 20.) { ac.a.w = sign(pt.x-x); }
    if (after >= 2.8) { return act_end(ac,1.); }
    return ac;
}
fn habit_draw(ac: Act) -> Draw {
    let t = ac.a.z; let ph = ac.a.y; let face = ac.a.w; let x = act_pos(ac).x; let gy = floor_y();
    var c = SIT.x+7.;
    if (ac.a.x == A_PAT) {
        if (ph == 0. || ph == 3.) { return draw_stand(gait(x,face,WALK,WALK_STRIDE),snap(x,face,WALK,WALK_STRIDE),gy,face); }
        if (ph == 2.) { c = LOOKUP.x+select(0.,2.,ac.h.y < gy-70.*cat_k()); }
        else if (t >= .4 && t < 2.) {
            let swat = fract((t-.4)/.8) >= .6;
            c = select(BAT.x+select(0.,3.,swat),TBAT.x+select(0.,1.,swat),pat_low(ac));
        }
    }
    else if (ph == 1.) { c = STRETCH.x+select(4.,7.,t >= .25); }
    else if (ac.a.x == A_WORK) { c = rest(LOAF.x,0.,3.,6.,8.,1.,true,0.); }
    else {
        let blink = t-stretch_len()-.8;
        if (blink < -.8) { c = pose(12.,x,t,face,0.); }
        else if (blink >= 0. && blink < 1.4) { c = HAPPY.x+select(0.,1.,blink >= .35 && blink < 1.05); }
    }
    return draw_stand(c,x,gy,face);
}
