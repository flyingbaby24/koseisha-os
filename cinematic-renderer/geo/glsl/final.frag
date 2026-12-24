in vec2 uv; out vec4 o; uniform sampler2D src, b0, b1, b2, title; uniform float exposure, bloom, fade, title_a, frame, wash; uniform vec4 title_box; uniform float vign;
vec3 tone(vec3 x){ return x*(1.+x*.18)/(1.+x*.62); }
float gone(){ return smoothstep(-.35, .35, wash*1.9-.45-fbm(uv*vec2(3.2,1.8)+9.)); }   // the landscape soaks away, the title stays
void main(){ vec3 c = texture(src, uv).rgb; vec3 g = texture(b0, uv).rgb*.45+texture(b1, uv).rgb*.35+texture(b2, uv).rgb*.20;
#if LOOK == 1
  c = mix(c, PAPER(), gone()); c = mix(c, c*(.93+.09*fbm(gl_FragCoord.xy*.012))*(.965+.05*vnoise(gl_FragCoord.xy*vec2(.9,.22))), .9); c = c*exposure;
#else
  c = (c+g*bloom)*exposure; c = tone(c); c = mix(c,
#if LOOK == 2
    lin(vec3(.050,.055,.120)), gone());
#else
    lin(vec3(.80,.79,.80)), gone());
#endif
#endif
  vec2 q = uv-.5; c *= 1.-vign*dot(q*vec2(1.05,1.25), q*vec2(1.05,1.25));
  vec2 t = (uv-title_box.xy)/title_box.zw; if(title_a > 0. && all(greaterThan(t, vec2(0.))) && all(lessThan(t, vec2(1.)))){ float k = texture(title, vec2(t.x, 1.-t.y)).r*title_a; vec3 ink = 
#if LOOK == 1
    INK();
#elif LOOK == 2
    vec3(.93,.89,.80);
#else
    mix(lin(vec3(.97,.94,.89)), lin(vec3(.12,.15,.19)), smoothstep(.72,.95,dawn));
#endif
    c = mix(c, ink, k); }
  c = pow(max(c, 0.), vec3(1./2.2)); c = mix(c, smoothstep(0., 1., c), .46)*fade; float n = hash(gl_FragCoord.xy+vec2(frame*1.37, frame*2.11))+hash(gl_FragCoord.yx+vec2(frame*3.7, frame*.91))-1.; o = vec4(c+n*.011, 1.); }
