// kind 0 far shore (registered research documents) | 1 waiting works | 2 dust (decoration only)
in vec3 p; in vec3 attr; uniform mat4 vp; uniform float kind, mirror, amount, px_scale; out float v; flat out vec3 A; out float dist; flat out float sz;
void main(){ vec3 q = p; float s = 1.; v = amount; A = attr;
  if(kind < .5){ q.y = water+max(0., 2.2+p.y*.085)*1.0+attr.x*13.*amount; v *= (.16+.84*attr.x)*smoothstep(45., 85., length(q-eye)); s = .34; }
  else if(kind < 1.5){ float t = time-attr.x; float f = clamp(t/attr.y, 0., 1.); q.y = mix(p.y, water+.12, 1.-pow(1.-f, 2.2)); q.xz += (1.-f)*vec2(sin(t*.6+attr.z*50.), cos(t*.5+attr.z*70.))*.8; v *= smoothstep(0., 1.6, t)*mix(1., .75, step(1., f)); s = .17; }
  else { vec3 c = floor(eye/12.)*12.; q = p*12.+vec3(sin(time*.05+attr.x*40.), sin(time*.07+attr.y*30.)*.5+snd.z*.12*attr.z, cos(time*.04+attr.z*20.))*.5; q = eye+mod(q-eye+6., 12.)-6.; v *= .5+.5*attr.x; s = .010+.008*attr.y; }
  if(mirror > .5) q.y = 2.*water-q.y; vec4 c = vp*vec4(q, 1.); dist = c.w; gl_Position = c.w < .2 ? vec4(2,2,2,1) : c; float px = s*px_scale/max(c.w,.05); sz = clamp(px, 1.6, kind > .5 && kind < 1.5 ? 7. : 16.); gl_PointSize = sz*2.2; v *= min(1., px*px/(1.6*1.6)*1.6+.18); }
