in float s, side; flat in vec4 P, P2; in float dist; in vec3 w; out vec4 o; uniform vec2 weight; uniform float travel;   // weight: cross-media, draped
void main(){
  float soft = exp(-side*side*4.); float al = 0.; vec3 e = vec3(0.); float day = smoothstep(.55, 1., dawn); float age = (time-P.z)/travel;
  if(P2.x > .5){ float v = weight.y*(.35+.65*P2.y)*smoothstep(0.,1.,weight.y*3.-P2.y*1.6); al = soft*v*.55*exp(-dist*.012);
#if LOOK == 1
    e = INK()*al;
#elif LOOK == 2
    e = oil(.4+P2.y*.4+s*.2)*al*1.4; al *= .5;
#else
    e = mix(lin(vec3(.70,.74,.78)), lin(vec3(.99,.93,.86)), day)*al; al *= mix(.2,.75,day);
#endif
  } else { float head = age, tail = (head-s)*2.6; float on = step(0., head-s)*step(0., age); float pulse = on*exp(-max(tail,0.)*3.4)*smoothstep(1.55, 1., age); float line = on*.26*exp(-max(age-1.,0.)*.42);
    float v = weight.x*(pulse*1.25+line)*(.55+.45*P.w); al = soft*v*exp(-dist*.010);
#if LOOK == 1
    vec3 q = mix(INK(), mix(lin(vec3(.96,.24,.12)), lin(vec3(.66,.15,.08)), turn()), clamp(pulse*2.2, 0., 1.)); e = q*al;
#elif LOOK == 2
    e = oil(P2.z+s*.45+time*.03)*al*2.1; al *= .35;
#else
    e = mix(lin(vec3(.86,.88,.86)), lin(vec3(1.,.80,.62)), s)*al*1.15; al *= .30;
#endif
  }
  o = vec4(e, al);
}
