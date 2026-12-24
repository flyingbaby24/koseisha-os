in vec2 u; in vec3 w; in float dist; out vec4 o; uniform sampler2D img; uniform float kind, alpha, blur, drift;   // kind 0 letters, 1 still image, 2 moving image
void main(){ vec2 q = vec2(u.x, 1.-u.y); float day = smoothstep(.55,1.,dawn), n = fbm(u*vec2(5.,7.)+drift), al; vec3 e;
  float dev = smoothstep(n*.85, n*.85+.22, alpha*1.12);
  if(kind < .5){ float t = textureLod(img, q, blur).r; t = smoothstep(.02, .9, t);
#if LOOK == 1
    al = t*dev; e = INK()*al;
#elif LOOK == 2
    al = t*dev; e = (vec3(.95,.90,.80)+oil(u.y*.5+time*.03)*.5)*al*.95;
#else
    al = t*dev; e = mix(lin(vec3(.96,.93,.87))*1.1, lin(vec3(.13,.16,.20)), day)*al;
#endif
  } else { vec3 c = lin(textureLod(img, q, blur).rgb); float g = dot(c, vec3(.3,.55,.15)); vec2 m = min(u, 1.-u); float f = kind < 1.5 ? .10 : .05; float edge = smoothstep(0., f, m.x+(n-.5)*.05)*smoothstep(0., f, m.y+(n-.5)*.05);
#if LOOK == 1
    float ink = clamp(mix(pow(g, .55)*1.12, 1.02-pow(g, .55)*1.12, turn()), 0., 1.); ink = clamp(ink+(vnoise(gl_FragCoord.xy*.55)-.5)*.20*smoothstep(.0,.3,ink), 0., 1.); e = INK()*ink*edge*dev; al = edge*dev*mix(.94, max(ink, .05), turn());
    float life = smoothstep(1.3, .15, blur)*smoothstep(.55, 1., alpha); e = mix(e, c*edge*dev*.97, life); al = mix(al, edge*dev*.97, life);   // colour returns only to the work being visited 
#elif LOOK == 2
    vec3 p = oil(.08+g*1.1+time*.015)*(.25+1.2*pow(g,.6)); c = mix(c, p, .62); al = edge*dev*.96; e = c*al;
#else
    c = mix(vec3(g)*vec3(.93,.99,1.04), c, kind < 1.5 ? .80 : .52); c = c*.92+.006; al = edge*dev*.97; e = c*al*mix(1.,1.25,day);
#endif
  }
  o = vec4(e, al)*smoothstep(.4, 1.4, dist); }
