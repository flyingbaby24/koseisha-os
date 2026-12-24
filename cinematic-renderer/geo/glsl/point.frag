in float v; flat in vec3 A; in float dist; flat in float sz; out vec4 o; uniform float kind;
void main(){ vec2 d = gl_PointCoord*2.-1.; float g = exp(-dot(d,d)*4.2)*v, al; vec3 e; float day = smoothstep(.55,1.,dawn);
#if LOOK == 1
  vec3 c = INK(); al = g*(kind < .5 ? .55 : kind < 1.5 ? .95 : .25); e = c*al;
#elif LOOK == 2
  vec3 c = kind < .5 ? oil(.35+A.x*.5+time*.01) : kind < 1.5 ? oil(.6+A.z*.3)+.2 : vec3(.35); al = g*.2; e = c*g*(kind < 1.5 ? 1.1 : .25);
#else
  vec3 c = kind < .5 ? mix(lin(vec3(.80,.72,.66)), lin(vec3(1.,.93,.84)), day) : kind < 1.5 ? lin(vec3(1.,.90,.78)) : lin(vec3(.55,.60,.66)); al = g*(kind < .5 ? mix(.15,.45,day) : kind < 1.5 ? .5 : .1); e = c*g*(kind < .5 ? .62 : kind < 1.5 ? 1.25 : .16);
#endif
  float l = kind < .5 ? exp(-dist*.0011) : exp(-dist*fogk()*.6); o = vec4(e, al)*l; }
