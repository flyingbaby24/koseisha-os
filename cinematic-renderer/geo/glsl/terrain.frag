in vec3 w; in vec2 q; out vec4 o; uniform sampler2D height; uniform float half_, swell, clip_y; uniform float mirror;
float line(float v, float px){ float f = abs(fract(v-.5)-.5)/max(fwidth(v), 1e-5); return 1.-smoothstep(px-.5, px+.9, f); }
void main(){
  if(mirror > .5 && w.y < clip_y) discard;
  vec2 e = vec2(1./640., 0.); float hx = texture(height, q+e.xy).r-texture(height, q-e.xy).r, hz = texture(height, q+e.yx).r-texture(height, q-e.yx).r;
  vec3 n = normalize(vec3(-hx*swell, 2.*2.*half_/640., -hz*swell)); float lit = max(dot(n, normalize(sun+vec3(0,.16,0))), 0.), d = length(w-eye), up = n.y;
  float level = w.y; float grain = vnoise(w.xz*7.)*.5+vnoise(w.xz*23.)*.5, near = exp(-d*.035);
  float major = line(level*2., .7), minor = line(level*10., .35)*near*.6; float wet = exp(-max(level-water, 0.)*7.);
  vec3 c; 
#if LOOK == 0
  vec3 rock = mix(lin(vec3(.47,.56,.61)), lin(vec3(.94,.925,.90)), smoothstep(.1, 3.4, level)); rock *= .78+.40*grain;
  c = rock*(sky(vec3(0,1,0))*1.25*(.40+.60*up) + pow(lit,1.4)*lin(vec3(1.,.86,.74))*1.75*smoothstep(.25,.9,dawn) + .012);
  c *= 1.-.42*wet; c += vec3(.9,.95,1.)*.16*exp(-pow((level-water-.012)*42., 2.))*smoothstep(.4,.9,dawn); c = mix(c, c*vec3(.22,.30,.36), clamp(major*.75+minor*.5, 0., .8)*smoothstep(.2,.7,dawn));
#elif LOOK == 1
  float slope = 1.-up, ang = atan(hz, hx); float hatch = line((w.x*cos(ang+1.57)+w.z*sin(ang+1.57))*3.2, .3)*smoothstep(.10,.42,slope)*near;
  float wash = smoothstep(.0,.55,slope)*.42*fbm(w.xz*1.3) + .10*(1.-lit)*fbm(w.xz*.6+3.);
  float ink = clamp(major*(.55+.45*vnoise(w.xz*3.)) + minor*.55 + hatch*.30 + wash + wet*.22, 0., .92); c = mix(PAPER(), INK(), ink);
#else
  float band = level*.42 - time*.022*look_c_flow + .10*fbm(w.xz*.22+time*.03) + .06*snd.x; float fine = .5+.5*sin(level*46.-time*1.1);
  c = oil(band)*(.42+.85*lit+.25*up)*mix(.10, .95, dawn); c *= mix(1., .50+.5*smoothstep(.12,.5,fine), near); c = mix(c, oil(band+.5)*.06, major*.75);
#endif
  o = vec4(fog(c, w), 1.);
}
