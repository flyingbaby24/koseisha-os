// One instance per registered work. Medium decides form, movement and surface.
in vec2 corner; in vec2 xz; in float ground, lift, birth, sim, medium, seed, tile; in vec3 tint; in vec4 slip; in float focus;
uniform mat4 vp, view_right; uniform float settle, swell, mirror, forms, px_scale; uniform float atlas_n; uniform sampler2D rhythm, height; uniform float hold, half_, veil;
out vec2 c; out vec2 auv; flat out float med, a, dot_, id_, px, lod, beat; flat out vec3 col; out vec3 w; flat out vec4 sl;
void main(){
  float age = time-birth; a = smoothstep(0., 2.4, age)*(1.-focus*hold); med = medium; id_ = seed; col = tint; sl = slip;
  vec2 size = medium < .5 ? vec2(.13,.52) : medium < 1.5 ? vec2(.33) : vec2(.29,.51); size *= mix(1., medium > .5 && medium < 1.5 ? 1.05 : .74, settle); beat = texture(rhythm, vec2(fract(time*.22+seed*7.)*.9375+.03125, slip.x)).r;
  float bob = medium < .5 ? .05*sin(time*.55+seed*40.) : medium < 1.5 ? .035*sin(time*1.3+seed*50.) : 0.;
  float free = water+.42+lift*1.75+.55*(1.+sin(seed*91.))*.5+bob, down = max(ground*swell, water)+size.y*.5+.05; float y = mix(free, down, settle);
  y = mix(y-.8, y, smoothstep(0.,3.2,age)); if(medium > 1.5) y = max(mix(water+.9, ground*swell+.8, settle), water+.8);
  vec3 p = vec3(xz.x, y, xz.y); if(mirror > .5) p.y = 2.*water-p.y; vec4 cp = vp*vec4(p, 1.); px = size.y*px_scale/max(cp.w, .01);
  float grow = max(1., 3.4/max(px, .01)); dot_ = smoothstep(8., 3.5, px); lod = cp.w; float tw = medium < .5 ? .22*sin(time*.33+seed*60.) : medium < 1.5 ? .09*sin(time*.5+seed*30.) : 0.;
  vec3 R = normalize(vec3(view_right[0][0], 0., view_right[0][2])), F = normalize(cross(R, vec3(0,1,0))); R = normalize(R+F*tw*2.);
  float pulse = medium > .5 && medium < 1.5 ? 1.+.16*(beat-.4)*(.4+snd.x) : 1.; vec2 s = size*mix(1., 1.9, dot_*step(medium,.5)*0.)*grow*pulse*mix(.55, 1., forms); if(dot_ > .5) s = vec2(max(s.x, s.y)*.8);
  c = corner; vec3 off = R*corner.x*s.x+vec3(0, corner.y*s.y*(mirror > .5 ? -1. : 1.), 0); w = p+off;
  if(medium > .5 && medium < 1.5 && settle > 0. && dot_ < .5){   // when the tide is out the membranes lie down and follow the ground, like contour lines
    vec3 g = vec3(p.x, 0., p.z)+vec3(corner.x*s.x, 0., corner.y*s.y); g.y = max(texture(height, g.xz/(2.*half_)+.5).r*swell, water)+.05+.03*seed; if(mirror > .5) g.y = 2.*water-g.y; w = mix(w, g, smoothstep(.45, 1., settle)); } gl_Position = vp*vec4(w, 1.);
  if(a < .004 || cp.w < .25) gl_Position = vec4(2,2,2,1); a *= smoothstep(.6, 2.4, cp.w)*exp(-max(cp.w-3., 0.)*veil);
  vec2 cell = vec2(mod(tile, atlas_n), floor(tile/atlas_n)); auv = tile < 0. ? vec2(-1.) : (cell+vec2(corner.x*.5+.5, .5-corner.y*.5)*.98+.01)/atlas_n;
}
