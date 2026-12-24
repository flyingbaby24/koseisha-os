#version 330 core
// LOOK 0 "Tide" still water at the end of night | LOOK 1 "Suminagashi" ink and paper | LOOK 2 "Liquid Light" interference
uniform float time, dawn, water, look_c_flow;
uniform vec3 eye; uniform vec2 res;
uniform vec4 snd;    // low, mid, high, strike
uniform vec2 snd2;   // loud, brightness
uniform vec3 sun;    // direction of the coming light, taken from where the far shore lies
const float PI = 3.14159265;
float hash(vec2 p){ p = fract(p*vec2(123.34, 345.45)); p += dot(p, p+34.345); return fract(p.x*p.y); }
float vnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
  return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p){ float a = .5, s = 0.; for(int i=0;i<4;i++){ s += a*vnoise(p); p = mat2(1.6,1.2,-1.2,1.6)*p; a *= .5; } return s; }
vec3 lin(vec3 c){ return pow(c, vec3(2.2)); }
vec3 oil(float x){   // liquid light: a closed loop of five pigments, dark - light - dark
  vec3 q[5] = vec3[5](vec3(.055,.065,.165), vec3(.075,.330,.370), vec3(.780,.835,.710), vec3(.925,.590,.400), vec3(.420,.125,.300));
  x = fract(x)*5.; int i = int(x); return lin(mix(q[i], q[(i+1)%5], smoothstep(0., 1., fract(x)))); }
uniform vec2 vpr;    // size of the current target
#ifdef FRAG
float turn_ = -1.;
float turn(){ if(turn_ >= 0.) return turn_;       // ink turns to paper as a front that soaks through, not as a cross-fade
  vec2 q = gl_FragCoord.xy/vpr; float n = fbm(q*vec2(3.2,1.8)+4.)*.75+fbm(q*vec2(17.,9.6))*.25; turn_ = smoothstep(-.09, .09, smoothstep(.30,.62,dawn)*1.3-.15-n); return turn_; }
vec3 PAPER(){ return mix(lin(vec3(.040,.040,.044)), lin(vec3(.925,.900,.845)), turn()); }
vec3 INK(){ return mix(lin(vec3(.86,.83,.76)), lin(vec3(.085,.085,.10)), turn()); }
#else
vec3 PAPER(){ return vec3(0.); }
vec3 INK(){ return vec3(0.); }
#endif
vec3 sky(vec3 d){
#if LOOK == 1
  return PAPER();
#else
  float h = clamp(d.y, 0., 1.), e = pow(1.-h, 5.); float az = max(dot(normalize(vec2(d.x,d.z)+1e-5), normalize(sun.xz)), 0.);
#if LOOK == 0
  vec3 n = mix(lin(vec3(.030,.040,.058)), lin(vec3(.105,.140,.175)), e);
  vec3 p = mix(lin(vec3(.150,.200,.290)), lin(vec3(.520,.500,.550)), e) + lin(vec3(.62,.42,.33))*pow(az,3.)*pow(1.-h,14.)*.75;
  vec3 m = mix(lin(vec3(.270,.390,.510)), lin(vec3(.750,.760,.785)), pow(1.-h,4.6)) + lin(vec3(1.,.74,.54))*pow(az,4.)*pow(1.-h,9.)*.72;
  return dawn < .5 ? mix(n, p, smoothstep(0.,1.,dawn*2.)) : mix(p, m, smoothstep(0.,1.,dawn*2.-1.));
#else
  vec3 a = lin(vec3(.050,.055,.120)), b = mix(lin(vec3(.100,.135,.260)), lin(vec3(.300,.420,.470)), e);
  return mix(a*mix(.35,1.,e), b, smoothstep(0.,1.,dawn)) + lin(vec3(.95,.62,.44))*pow(az,5.)*pow(1.-h,12.)*.55*dawn;
#endif
#endif
}
float fogk(){ return
#if LOOK == 1
  .0065;
#else
  mix(.020, .0044, smoothstep(.45,1.,dawn));
#endif
}
vec3 fog(vec3 c, vec3 p){ vec3 d = p-eye; float l = length(d); return mix(sky(normalize(vec3(d.x, max(d.y,0.)*.4, d.z))), c, exp(-l*fogk())); }
