in vec2 c; in vec2 auv; flat in float med, a, dot_, id_, px, lod, beat; flat in vec3 col; in vec3 w; flat in vec4 sl; out vec4 o; uniform sampler2D covers, slips, rhythm; uniform float forms, glow, nrows;
float ring(float r, float R, float t, float s){ return smoothstep(t+s, t*.3, abs(r-R)); }
void main(){
  vec3 k = lin(col), e; float al = 0., s = 2./max(px, 1.);
#if LOOK == 1
  vec3 base = INK();
#elif LOOK == 2
  vec3 base = oil(id_*.35+.30+time*.01)*1.5+.10;
#else
  vec3 base = mix(k*1.3+.06, vec3(dot(k, vec3(.3,.5,.2)))+.10, .35);
#endif
  float day = smoothstep(.55, 1., dawn);
  if(dot_ > .5){ float g = exp(-dot(c,c)*4.5); 
#if LOOK == 1
    al = g*.95; e = base*al;
#else
    al = g*mix(.25,.80,day); e = base*g*mix(1.0,.85,day)*(1.+.7*beat*snd.x);
#endif
    o = vec4(e, al)*a*mix(1., dot_, step(px, 12.)); vec3 f = fog(o.rgb/max(o.a,1e-3), w); float l = exp(-lod*fogk()); o = vec4(o.rgb*l, o.a*l); return; }
  if(med < .5){            // writing: a matte strip, the letters hold the light
    vec2 u = c*.5+.5; float edge = smoothstep(0., .06+s, u.x)*smoothstep(1., .94-s, u.x)*smoothstep(0., .02, u.y)*smoothstep(1., .98, u.y); float t = texture(slips, sl.xy+vec2(u.x, 1.-u.y)*sl.zw).r;
    float paper = .82+.18*vnoise(w.xy*60.);
#if LOOK == 1
    al = edge*(.10+.85*t); e = INK()*al;
#elif LOOK == 2
    al = edge*(.18+.6*t); e = (oil(.40+id_*.2)*.18*paper+vec3(1.,.93,.78)*t*.85)*edge;
#else
    al = edge*mix(.30+.5*t, .82, day); e = edge*mix(lin(vec3(.36,.38,.40))*.35*paper+lin(vec3(1.,.92,.80))*t*.95, lin(vec3(.95,.92,.87))*paper*(1.-.75*t)*mix(.30, .92, smoothstep(.0, .9, u.y))*mix(.75, 1.05, fract(id_*7.)), day);
#endif
  } else if(med < 1.5){    // music: a membrane whose outline is the work's own registered 16-step loudness
    float r = length(c), th = atan(c.y, c.x)/(2.*PI)+.5; float v = texture(rhythm, vec2(abs(fract(th+time*.012+id_)*2.-1.)*.9375+.03125, sl.x)).r; float l = 0., thin = mix(.10, 1., smoothstep(16., 150., px))*mix(1., .55, smoothstep(200., 420., px));
    for(int i=0;i<4;i++){ float R = .40+.135*float(i)+(v-.5)*(.05+.05*float(i))*(1.+.6*snd.y); l += ring(r, R, .007, s*1.1)*(1.-.20*float(i))*thin; }
    vec3 cv = auv.x < 0. ? k : lin(texture(covers, auv).rgb); float disc = smoothstep(.36, .30, r)*smoothstep(4., 16., px);
#if LOOK == 1
    float g = dot(cv,vec3(.3,.6,.1)), dk = disc*mix(.80, .75, turn()), im = mix(mix(.62, pow(g,.95)*.72, smoothstep(14., 70., px)), 1.-g, turn()); al = clamp(l*.85+dk*mix(1., im, turn()), 0., 1.); e = INK()*clamp(l*.85+dk*im, 0., 1.);
#else
    al = clamp(disc*.92+l*mix(.20,.55,day), 0., 1.); e = cv*disc*1.05+base*l*mix(.95,.55,day)*(1.+.8*beat*snd.x);
#endif
  } else {                 // moving image: a luminous upright frame, light runs down its surface
    vec3 cv = auv.x < 0. ? k : lin(texture(covers, auv).rgb); vec2 u = c*.5+.5; float edge = smoothstep(0.,.03+s,u.x)*smoothstep(1.,.97-s,u.x)*smoothstep(0.,.02+s,u.y)*smoothstep(1.,.98-s,u.y);
    float scan = exp(-abs(fract(u.y+time*.13+id_)-.5)*16.); float g = dot(cv, vec3(.3,.55,.15));
#if LOOK == 1
    al = edge*clamp(mix(pow(g,.9)*.85, 1.05-g*2.2, turn())+.2*scan, .06, .95); e = INK()*al; al = mix(edge*.92, al, turn());
#else
    cv = mix(cv, vec3(g), .35); al = edge*.95; e = edge*(cv*(.85+.8*scan)+base*.05);
#endif
  }
  o = vec4(e, al)*a; float l = exp(-lod*fogk()); o *= mix(1., l, .85);
}
