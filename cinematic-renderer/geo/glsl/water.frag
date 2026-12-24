in vec2 uv; out vec4 o; uniform sampler2D scene, depth, mirror_; uniform mat4 ivp; uniform int nrip; uniform vec4 rip[28]; uniform float calm;   // rip: x, z, age, amplitude
vec3 at(vec2 u, float z){ vec4 p = ivp*vec4(u*2.-1., z*2.-1., 1.); return p.xyz/p.w; }
void main(){
  float z = texture(depth, uv).r; vec3 far = at(uv, 1.), dir = normalize(far-eye); vec3 bg = z >= 1. ? sky(dir) : texture(scene, uv).rgb;
  if(dir.y > -1e-4){ o = vec4(bg, 1.); return; }
  float tw = (eye.y-water)/-dir.y, ts = z >= 1. ? 1e5 : length(at(uv, z)-eye); if(tw > ts || tw > 1800.){ o = vec4(bg, 1.); return; }
  vec3 p = eye+dir*tw; vec2 g = vec2(0.); float crest = 0., phase = 0., total = 0.;
  float lod = 1./(1.+tw*.10);
  for(int i=0;i<nrip;i++){ vec2 d = p.xz-rip[i].xy; float r = length(d)+1e-4, age = rip[i].z, a = rip[i].w, R = age*1.55, x = r-R, wd = .55+age*.20;
#if LOOK == 0
    if(abs(x) > 3.*wd) continue; float k = 7.2/(1.+age*.10), v = a*exp(-x*x/(wd*wd))*exp(-age*.30)/(1.+.16*r); g += d/r*v*cos(k*x)*.34; crest += v*max(cos(k*x),0.);
#else
    float v = a*exp(-age*.10)/(1.+.10*r)*smoothstep(.6, -.6, x); phase += v*sin(r*3.1-age*2.6); total += v; if(abs(x) < 3.*wd) crest += v*exp(-x*x/(wd*wd));
#endif
  }
  vec2 s = p.xz*.55; float e = .07; float n0 = fbm(s+time*vec2(.05,.03)), nx = fbm(s+vec2(e,0)+time*vec2(.05,.03)), nz = fbm(s+vec2(0,e)+time*vec2(.05,.03));
  g += vec2(nx-n0, nz-n0)/e*(.020+.030*snd.x)*calm; g *= lod; vec3 n = normalize(vec3(-g.x, 1., -g.y));
  float under = z >= 1. ? 30. : (ts-tw)*-dir.y + .15*(ts-tw);
#if LOOK == 0
  vec2 off = clamp(n.xz*vec2(1.,-1.)*.62/(1.+tw*.045), -.08, .08); vec4 m = texture(mirror_, uv+off)*.40+texture(mirror_, uv+off+vec2(0,.0035))*.35+texture(mirror_, uv+off-vec2(0,.007))*.25;
  vec3 rd = reflect(dir, n); rd.y = abs(rd.y); vec3 rf = sky(normalize(rd))*(1.-m.a)+m.rgb;
  vec3 body = mix(lin(vec3(.012,.020,.028)), lin(vec3(.12,.25,.31)), smoothstep(.25,1.,dawn)); vec3 trans = exp(-under*vec3(1.15,.60,.50));
  vec3 below = mix(body, texture(scene, clamp(uv+off*.35, 0., 1.)).rgb, trans); float c = clamp(dot(-dir, n), 0., 1.), F = .06+.94*pow(1.-c, 3.6);
  vec3 col = mix(below, rf, F) + crest*mix(lin(vec3(.30,.38,.44)), lin(vec3(.95,.86,.78)), dawn)*.055*lod;
#elif LOOK == 1
  vec2 warp = p.xz+vec2(fbm(p.xz*.35+time*.02), fbm(p.xz*.35+9.-time*.02))*2.6; float rings = 0.;
  for(int i=0;i<nrip;i++){ float r = length(warp-rip[i].xy-1.1), age = rip[i].z, R = age*1.05+.2, k = r*(5.2-min(age,16.)*.17)/(1.+max(length(rip[i].xy-eye.xz)-8., 0.)*.055); float in_ = smoothstep(R, R-.9, r)*min(rip[i].w, 1.)*exp(-age*.055);
    float f = abs(fract(k-.5)-.5)/max(fwidth(k), 1e-4); rings = max(rings, in_*(1.-smoothstep(.4, 1.5+.7*vnoise(warp*2.), f))*(.35+.65*vnoise(warp*.9+rip[i].xy))); }
  vec4 m = texture(mirror_, uv+n.xz*.12*lod); float bleed = smoothstep(.55,.0,under)*(.25+.35*fbm(p.xz*4.)); vec3 wash = mix(PAPER(), INK(), (.045+.05*fbm(warp*.4))*mix(.35, 1., turn()));
  vec3 col = mix(wash, INK(), clamp(rings*.85*mix(1.,.45,smoothstep(50.,140.,tw))+bleed*.5, 0., .92)); col = col*(1.-m.a*.32)+m.rgb*.32; col = mix(col, texture(scene, uv).rgb, exp(-under*3.2)*.75);
#else
  float f = phase*.50+.12*n0; vec4 m = texture(mirror_, uv+clamp(g*.18,-.05,.05)); float ener = clamp(total*.75, 0., 1.);
  float moire = .5+.5*sin(phase*13.+n0*3.); vec3 liquid = oil(.04+f*.55+time*.011+length(p.xz)*.006)*(.16+.95*ener)*(.72+.28*moire*lod*3.); vec3 deep = oil(.02+n0*.10)*.10;
  vec3 col = mix(deep, liquid, smoothstep(.02,.55,ener)*mix(.55,.92,dawn)); vec3 rd = reflect(dir, n); rd.y = abs(rd.y); float c = clamp(-dir.y, 0., 1.), F = .08+.75*pow(1.-c, 4.);
  col = mix(col, sky(normalize(rd))+col*.35, F)*(1.-m.a*.8)+m.rgb*.8; col += texture(scene, uv).rgb*exp(-under*1.4)*.55;
#endif
  o = vec4(fog(col, p), 1.);
}
